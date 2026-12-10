import json
from pathlib import Path

from flask import Blueprint, current_app, jsonify, make_response, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from redis.exceptions import RedisError

from app.models.export_artifact import ExportArtifact
from app.models.ipo_analysis import IPOAnalysis

analysis_bp = Blueprint("analysis", __name__)

CACHE_TTL_SECONDS = 86400


def cache_key_for(user_id: int, analysis_id: int) -> str:
    return f"ipo_analysis_payload:u{user_id}:a{analysis_id}"


def invalidate_analysis_cache(user_id: int, analysis_id: int) -> None:
    redis_client = current_app.extensions.get("redis")
    if redis_client is None:
        return
    try:
        redis_client.delete(cache_key_for(user_id, analysis_id))
    except RedisError:
        current_app.logger.exception(
            "Could not invalidate cached analysis %s for user %s",
            analysis_id,
            user_id,
        )


@analysis_bp.get("/<int:analysis_id>")
@jwt_required()
def get_full_analysis(analysis_id: int):
    user_id = int(get_jwt_identity())
    key = cache_key_for(user_id, analysis_id)
    redis_client = current_app.extensions.get("redis")

    if redis_client is not None:
        try:
            cached = redis_client.get(key)
        except RedisError:
            current_app.logger.exception(
                "Could not read cached analysis %s for user %s",
                analysis_id,
                user_id,
            )
        else:
            if cached:
                try:
                    payload = json.loads(cached)
                except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
                    current_app.logger.warning(
                        "Discarding malformed cache for analysis %s and user %s",
                        analysis_id,
                        user_id,
                    )
                else:
                    response = make_response(jsonify(payload), 200)
                    response.headers["X-Cache"] = "HIT"
                    return response

    analysis = IPOAnalysis.query.filter_by(
        id=analysis_id, user_id=user_id
    ).first()
    if analysis is None:
        return jsonify(error="Analysis not found."), 404

    if analysis.status != "COMPLETED" or not analysis.result_payload:
        return jsonify(
            {
                "error": "Analysis is not completed yet.",
                "status": analysis.status,
            }
        ), 409

    payload = {
        "id": analysis.id,
        "summary": analysis.to_summary(),
        "report": analysis.result_payload,
        "artifacts": [
            {
                "id": artifact.id,
                "type": artifact.artifact_type,
                "created_at": artifact.created_at.isoformat(),
            }
            for artifact in analysis.exports
        ],
    }

    if redis_client is not None:
        try:
            redis_client.setex(key, CACHE_TTL_SECONDS, json.dumps(payload))
        except RedisError:
            current_app.logger.exception(
                "Could not cache analysis %s for user %s",
                analysis_id,
                user_id,
            )

    response = make_response(jsonify(payload), 200)
    response.headers["X-Cache"] = "MISS"
    return response


@analysis_bp.get("/<int:analysis_id>/audit-txt")
@jwt_required()
def download_txt_audit(analysis_id: int):
    user_id = int(get_jwt_identity())
    analysis = IPOAnalysis.query.filter_by(
        id=analysis_id, user_id=user_id
    ).first()
    if analysis is None:
        return jsonify(error="Analysis not found."), 404

    artifact = (
        ExportArtifact.query.filter_by(
            analysis_id=analysis.id, artifact_type="TXT_AUDIT"
        )
        .order_by(ExportArtifact.created_at.desc())
        .first()
    )
    if artifact is None:
        return jsonify(error="Structured .txt audit report not found."), 404

    export_root = Path(current_app.config["EXPORTS_FOLDER"]).resolve()
    audit_path = Path(artifact.file_path).resolve()
    if not audit_path.is_relative_to(export_root) or not audit_path.is_file():
        current_app.logger.error(
            "Audit artifact path is invalid or missing for analysis %s",
            analysis_id,
        )
        return jsonify(error="Structured .txt audit report not found."), 404

    return send_file(
        audit_path,
        mimetype="text/plain; charset=utf-8",
        as_attachment=True,
        download_name=audit_path.name,
    )
