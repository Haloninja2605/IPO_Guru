import uuid
from pathlib import Path

from celery.result import AsyncResult
from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from kombu.exceptions import OperationalError
from pydantic import ValidationError
from redis.exceptions import RedisError

from app.agent.schemas import FullIPOAnalysisReport
from app.extensions import limiter
from app.exporters.powerbi_client import (
    PowerBIError,
    is_powerbi_configured,
    push_analysis_to_powerbi,
)
from app.models.export_artifact import ExportArtifact
from app.models.ipo_analysis import IPOAnalysis
from app.tasks.celery_app import celery
from app.tasks.report_tasks import (
    generate_excel_report_task,
    generate_powerbi_kit_task,
    regenerate_txt_audit_task,
)

reports_bp = Blueprint("reports", __name__)

ARTIFACT_MIME_TYPES = {
    "TXT_AUDIT": "text/plain; charset=utf-8",
    "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "POWERBI_KIT": "application/zip",
}


def _owned_analysis(analysis_id: int, user_id: int):
    analysis = IPOAnalysis.query.filter_by(
        id=analysis_id, user_id=user_id
    ).first()
    if analysis is None:
        return None, (jsonify(error="Analysis not found."), 404)
    if analysis.status != "COMPLETED" or not analysis.result_payload:
        return None, (
            jsonify(
                error="Analysis is not completed yet.",
                status=analysis.status,
            ),
            409,
        )
    return analysis, None


def _validated_report(analysis: IPOAnalysis) -> FullIPOAnalysisReport:
    payload = analysis.result_payload
    if not isinstance(payload, dict):
        raise ValueError("Stored analysis report is not a JSON object.")
    fields = FullIPOAnalysisReport.model_fields
    return FullIPOAnalysisReport.model_validate(
        {field: payload[field] for field in fields if field in payload}
    )


def _queue_export(task, analysis_id: int, user_id: int, artifact_type: str):
    task_id = f"export-u{user_id}-a{analysis_id}-{uuid.uuid4().hex}"
    try:
        result = task.apply_async(args=(analysis_id, user_id), task_id=task_id)
    except (OperationalError, RedisError):
        current_app.logger.exception(
            "Could not queue %s export for analysis %s",
            artifact_type,
            analysis_id,
        )
        return jsonify(error="The export queue is unavailable. Try again shortly."), 503
    return jsonify(
        {
            "analysis_id": analysis_id,
            "task_id": result.id,
            "artifact_type": artifact_type,
            "status": "PENDING",
        }
    ), 202


@reports_bp.get("/<int:analysis_id>")
@jwt_required()
def list_report_artifacts(analysis_id: int):
    user_id = int(get_jwt_identity())
    analysis, error_response = _owned_analysis(analysis_id, user_id)
    if error_response:
        return error_response
    return jsonify(
        {
            "analysis_id": analysis.id,
            "artifacts": [
                {
                    "id": artifact.id,
                    "type": artifact.artifact_type,
                    "created_at": artifact.created_at.isoformat(),
                    "download_url": (
                        f"/api/reports/{analysis.id}/artifacts/{artifact.id}"
                    ),
                }
                for artifact in sorted(
                    analysis.exports,
                    key=lambda item: item.created_at,
                    reverse=True,
                )
                if artifact.artifact_type in ARTIFACT_MIME_TYPES
            ],
        }
    ), 200


@reports_bp.post("/<int:analysis_id>/excel")
@limiter.limit("15 per minute")
@jwt_required()
def queue_excel_export(analysis_id: int):
    user_id = int(get_jwt_identity())
    _, error_response = _owned_analysis(analysis_id, user_id)
    if error_response:
        return error_response
    return _queue_export(generate_excel_report_task, analysis_id, user_id, "XLSX")


@reports_bp.post("/<int:analysis_id>/powerbi-kit")
@limiter.limit("15 per minute")
@jwt_required()
def queue_powerbi_kit_export(analysis_id: int):
    user_id = int(get_jwt_identity())
    _, error_response = _owned_analysis(analysis_id, user_id)
    if error_response:
        return error_response
    return _queue_export(
        generate_powerbi_kit_task, analysis_id, user_id, "POWERBI_KIT"
    )


@reports_bp.post("/<int:analysis_id>/txt")
@limiter.limit("15 per minute")
@jwt_required()
def queue_txt_export(analysis_id: int):
    user_id = int(get_jwt_identity())
    _, error_response = _owned_analysis(analysis_id, user_id)
    if error_response:
        return error_response
    return _queue_export(regenerate_txt_audit_task, analysis_id, user_id, "TXT_AUDIT")


@reports_bp.get("/tasks/<string:task_id>")
@jwt_required()
def get_export_task(task_id: str):
    user_id = int(get_jwt_identity())
    raw_analysis_id = request.args.get("analysis_id", type=int)
    if raw_analysis_id is None:
        return jsonify(error="analysis_id query parameter is required."), 400
    analysis, error_response = _owned_analysis(raw_analysis_id, user_id)
    if error_response:
        return error_response
    if not task_id.startswith(f"export-u{user_id}-a{analysis.id}-"):
        return jsonify(error="Export task not found."), 404

    result = AsyncResult(task_id, app=celery)
    payload = {
        "analysis_id": analysis.id,
        "task_id": task_id,
        "state": result.state,
    }
    if result.state == "SUCCESS":
        task_result = result.result
        if (
            not isinstance(task_result, dict)
            or task_result.get("analysis_id") != analysis.id
        ):
            return jsonify(error="Export task not found."), 404
        artifact_id = task_result.get("artifact_id")
        artifact_type = task_result.get("artifact_type")
        if (
            not isinstance(artifact_id, int)
            or artifact_type not in ARTIFACT_MIME_TYPES
        ):
            return jsonify(error="Export task result is invalid."), 500
        payload.update(
            {
                "artifact_id": artifact_id,
                "artifact_type": artifact_type,
                "download_url": (
                    f"/api/reports/{analysis.id}/artifacts/{artifact_id}"
                ),
            }
        )
    elif result.state == "FAILURE":
        payload["error"] = "The export failed. Check the worker logs for details."
    return jsonify(payload), 200


@reports_bp.get("/<int:analysis_id>/artifacts/<int:artifact_id>")
@jwt_required()
def download_export(analysis_id: int, artifact_id: int):
    user_id = int(get_jwt_identity())
    analysis = IPOAnalysis.query.filter_by(
        id=analysis_id, user_id=user_id
    ).first()
    if analysis is None:
        return jsonify(error="Analysis not found."), 404

    artifact = ExportArtifact.query.filter_by(
        id=artifact_id, analysis_id=analysis.id
    ).first()
    if artifact is None or artifact.artifact_type not in ARTIFACT_MIME_TYPES:
        return jsonify(error="Export not found."), 404

    export_root = Path(current_app.config["EXPORTS_FOLDER"]).resolve()
    artifact_path = Path(artifact.file_path).resolve()
    if not artifact_path.is_relative_to(export_root) or not artifact_path.is_file():
        current_app.logger.error(
            "Export artifact path is invalid or missing for analysis %s",
            analysis_id,
        )
        return jsonify(error="Export not found."), 404

    return send_file(
        artifact_path,
        mimetype=ARTIFACT_MIME_TYPES[artifact.artifact_type],
        as_attachment=True,
        download_name=artifact_path.name,
    )


@reports_bp.get("/powerbi/status")
@jwt_required()
def get_powerbi_status():
    return jsonify(configured=is_powerbi_configured(current_app.config)), 200


@reports_bp.post("/<int:analysis_id>/powerbi-push")
@limiter.limit("15 per minute")
@jwt_required()
def push_report_to_powerbi(analysis_id: int):
    user_id = int(get_jwt_identity())
    analysis, error_response = _owned_analysis(analysis_id, user_id)
    if error_response:
        return error_response
    if not is_powerbi_configured(current_app.config):
        return jsonify(
            error="Power BI service-principal configuration is incomplete."
        ), 409
    try:
        report = _validated_report(analysis)
        embed = push_analysis_to_powerbi(report, analysis.id, current_app.config)
    except (ValidationError, ValueError):
        current_app.logger.exception(
            "Stored analysis report failed validation for analysis %s",
            analysis_id,
        )
        return jsonify(error="Stored analysis report is invalid."), 500
    except PowerBIError as exc:
        current_app.logger.warning(
            "Power BI operation failed for analysis %s: %s", analysis_id, exc
        )
        return jsonify(error=str(exc)), 502

    return jsonify({"status": "connected", **embed}), 200
