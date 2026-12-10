import os
from pathlib import Path

from flask import current_app
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.agent.schemas import FullIPOAnalysisReport
from app.api.analysis import invalidate_analysis_cache
from app.exporters.excel_builder import build_excel_report
from app.exporters.powerbi_client import build_powerbi_bundle
from app.exporters.txt_audit_builder import build_txt_audit_report
from app.models.export_artifact import ExportArtifact
from app.models.ipo_analysis import IPOAnalysis
from app.tasks.celery_app import celery


def _load_report(analysis: IPOAnalysis) -> FullIPOAnalysisReport:
    payload = analysis.result_payload
    if not isinstance(payload, dict):
        raise ValueError("Completed analysis has no structured report payload.")
    fields = FullIPOAnalysisReport.model_fields
    report_payload = {
        field: payload[field] for field in fields if field in payload
    }
    try:
        return FullIPOAnalysisReport.model_validate(report_payload)
    except ValidationError as exc:
        raise ValueError("Stored analysis report failed schema validation.") from exc


def _create_export(
    analysis_id: int,
    user_id: int,
    artifact_type: str,
    builder,
) -> dict:
    analysis = db.session.get(IPOAnalysis, analysis_id)
    if analysis is None or analysis.user_id != user_id:
        raise LookupError("Analysis not found for the requested user.")
    if analysis.status != "COMPLETED":
        raise ValueError("Only completed analyses can be exported.")

    report = _load_report(analysis)
    export_dir = (
        Path(current_app.config["EXPORTS_FOLDER"]) / str(user_id) / str(analysis_id)
    )
    file_path = builder(report, export_dir)
    artifact = ExportArtifact(
        analysis_id=analysis_id,
        artifact_type=artifact_type,
        file_path=file_path,
    )
    db.session.add(artifact)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        try:
            os.remove(file_path)
        except FileNotFoundError:
            pass
        except OSError:
            current_app.logger.exception(
                "Could not remove untracked export for analysis %s", analysis_id
            )
        current_app.logger.exception(
            "Could not persist %s export for analysis %s",
            artifact_type,
            analysis_id,
        )
        raise

    invalidate_analysis_cache(user_id, analysis_id)
    return {
        "analysis_id": analysis_id,
        "artifact_id": artifact.id,
        "artifact_type": artifact_type,
    }


@celery.task(name="app.tasks.generate_excel_report")
def generate_excel_report_task(analysis_id: int, user_id: int):
    return _create_export(
        analysis_id,
        user_id,
        "XLSX",
        lambda report, output_dir: build_excel_report(report, output_dir),
    )


@celery.task(name="app.tasks.generate_powerbi_kit")
def generate_powerbi_kit_task(analysis_id: int, user_id: int):
    return _create_export(
        analysis_id,
        user_id,
        "POWERBI_KIT",
        lambda report, output_dir: build_powerbi_bundle(
            report, analysis_id, output_dir
        ),
    )


@celery.task(name="app.tasks.regenerate_txt_audit")
def regenerate_txt_audit_task(analysis_id: int, user_id: int):
    return _create_export(
        analysis_id,
        user_id,
        "TXT_AUDIT",
        lambda report, output_dir: build_txt_audit_report(report, output_dir),
    )
