import math
import os
import uuid
from pathlib import Path

from celery.result import AsyncResult
from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename

from app import db
from app.extensions import limiter
from app.models.ipo_analysis import IPOAnalysis
from app.security.pdf_sanitizer import PDFValidationError, sanitize_pdf
from app.tasks.celery_app import celery
from app.tasks.rhp_tasks import analyze_rhp_task

rhp_bp = Blueprint("rhp", __name__)


def _is_valid_pdf(file_storage) -> bool:
    filename = (file_storage.filename or "").lower()
    if not filename.endswith(".pdf"):
        return False
    header = file_storage.stream.read(5)
    file_storage.stream.seek(0)
    return header == b"%PDF-"


def _exceeds_upload_limit(file_storage) -> bool:
    stream = file_storage.stream
    position = stream.tell()
    stream.seek(0, os.SEEK_END)
    file_size = stream.tell()
    stream.seek(position)
    return file_size > current_app.config["MAX_UPLOAD_SIZE"]


def _optional_positive_float(field_name: str) -> float | None:
    raw_value = request.form.get(field_name, "").strip()
    if not raw_value:
        return None
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ValueError from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError
    return value


def _remove_upload(file_path: str) -> bool:
    try:
        os.remove(file_path)
    except FileNotFoundError:
        return True
    except OSError:
        current_app.logger.exception("Could not remove failed RHP upload %s", file_path)
        return False
    return True


@rhp_bp.post("/rhp/upload")
@limiter.limit("5 per minute; 30 per day")
@jwt_required()
def upload_rhp():
    user_id = int(get_jwt_identity())

    if "file" not in request.files:
        return jsonify(error="No RHP PDF file provided."), 400

    pdf_file = request.files["file"]
    if not pdf_file or not _is_valid_pdf(pdf_file):
        return jsonify(error="Invalid file. Please upload a valid PDF document."), 400
    if _exceeds_upload_limit(pdf_file):
        return jsonify(error="RHP PDF exceeds the 60 MB upload limit."), 413

    safe_name = secure_filename(pdf_file.filename or "")
    if not safe_name:
        return jsonify(error="The uploaded PDF must have a valid filename."), 400

    company_name = (request.form.get("company_name") or "").strip() or None
    if company_name and len(company_name) > 200:
        return jsonify(error="Company name must be 200 characters or fewer."), 400

    segment = (request.form.get("segment") or "MAINBOARD").strip().upper()
    if segment not in {"MAINBOARD", "SME"}:
        return jsonify(error="Segment must be MAINBOARD or SME."), 400

    try:
        price_floor = _optional_positive_float("price_band_floor")
        price_cap = _optional_positive_float("price_band_cap")
        raw_lot_size = request.form.get("lot_size", "").strip()
        lot_size = int(raw_lot_size) if raw_lot_size else None
    except ValueError:
        return jsonify(error="Price band and lot size must be valid positive numbers."), 400

    if lot_size is not None and lot_size <= 0:
        return jsonify(error="Lot size must be a positive whole number."), 400
    if (
        price_floor is not None
        and price_cap is not None
        and price_floor > price_cap
    ):
        return jsonify(error="Floor price cannot exceed cap price."), 400

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, stored_name)
    try:
        pdf_file.save(file_path)
    except OSError:
        current_app.logger.exception("Could not store uploaded RHP PDF")
        return jsonify(error="The uploaded PDF could not be stored."), 500

    try:
        sanitize_pdf(
            file_path,
            max_pages=current_app.config["MAX_PDF_PAGES"],
        )
    except PDFValidationError as exc:
        if not _remove_upload(file_path):
            return jsonify(
                error="The PDF was rejected but its uploaded file could not be removed."
            ), 500
        return jsonify(error=str(exc)), 400

    analysis = IPOAnalysis(
        user_id=user_id,
        company_name=company_name or safe_name[:-4],
        segment=segment,
        rhp_filename=safe_name,
        price_band_floor=price_floor,
        price_band_cap=price_cap,
        lot_size=lot_size,
        status="PENDING",
    )
    db.session.add(analysis)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        _remove_upload(file_path)
        current_app.logger.exception("Could not create IPO analysis record")
        return jsonify(error="The analysis could not be created."), 500

    task_id = uuid.uuid4().hex
    analysis.celery_task_id = task_id
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        _remove_upload(file_path)
        current_app.logger.exception("Could not save Celery task identifier")
        return jsonify(error="The analysis could not be queued."), 500

    try:
        analyze_rhp_task.apply_async(
            args=(analysis.id, file_path),
            task_id=task_id,
        )
    except (OperationalError, RedisError):
        current_app.logger.exception("Could not queue RHP analysis task")
        analysis.status = "FAILED"
        analysis.result_payload = {"error": "The analysis queue is unavailable."}
        db.session.commit()
        _remove_upload(file_path)
        return jsonify(error="The analysis queue is unavailable. Try again shortly."), 503

    return jsonify(
        {
            "message": "RHP uploaded and queued for async analysis.",
            "analysis_id": analysis.id,
            "task_id": task_id,
            "status": analysis.status,
        }
    ), 202


@rhp_bp.get("/tasks/<task_id>")
@jwt_required()
def get_task_status(task_id: str):
    user_id = int(get_jwt_identity())
    analysis = IPOAnalysis.query.filter_by(
        user_id=user_id, celery_task_id=task_id
    ).first()
    if analysis is None:
        return jsonify(error="Analysis task not found."), 404

    result = AsyncResult(task_id, app=celery)
    state = result.state
    if state == "PENDING":
        payload = {
            "state": state,
            "step_number": 0,
            "progress": 5,
            "message": "Queued in Redis...",
            "analysis_id": analysis.id,
        }
    elif state == "PROGRESS":
        meta = result.info or {}
        payload = {
            "state": state,
            "step_number": meta.get("step_number", 1),
            "step_code": meta.get("step_code", ""),
            "progress": meta.get("progress", 15),
            "message": meta.get("message", "Processing..."),
            "analysis_id": analysis.id,
        }
    elif state == "SUCCESS":
        payload = {
            "state": state,
            "step_number": 5,
            "progress": 100,
            "message": "Analysis complete.",
            "analysis_id": analysis.id,
            "summary": result.result or {},
        }
    elif state in {"FAILURE", "REVOKED"}:
        payload = {
            "state": state,
            "step_number": 0,
            "progress": 0,
            "message": "Analysis failed. Check the worker logs for details.",
            "analysis_id": analysis.id,
        }
    else:
        payload = {
            "state": state,
            "step_number": 0,
            "progress": 10,
            "message": "Analysis is starting...",
            "analysis_id": analysis.id,
        }

    return jsonify(payload), 200


@rhp_bp.get("/rhp/history")
@jwt_required()
def list_history():
    user_id = int(get_jwt_identity())
    rows = (
        IPOAnalysis.query.filter_by(user_id=user_id)
        .order_by(IPOAnalysis.created_at.desc())
        .limit(50)
        .all()
    )
    return jsonify(items=[row.to_summary() for row in rows]), 200


@rhp_bp.get("/rhp/<int:analysis_id>")
@jwt_required()
def get_analysis_detail(analysis_id: int):
    user_id = int(get_jwt_identity())
    analysis = IPOAnalysis.query.filter_by(id=analysis_id, user_id=user_id).first()
    if analysis is None:
        return jsonify(error="Analysis not found."), 404

    payload = analysis.result_payload or {}
    return jsonify(
        {
            "summary": analysis.to_summary(),
            "ingestion_summary": payload.get("ingestion_summary"),
            "result_payload": payload,
            "audit_available": any(
                artifact.artifact_type == "TXT_AUDIT"
                for artifact in analysis.exports
            ),
        }
    ), 200


@rhp_bp.get("/rhp/<int:analysis_id>/audit")
@jwt_required()
def download_analysis_audit(analysis_id: int):
    user_id = int(get_jwt_identity())
    analysis = IPOAnalysis.query.filter_by(id=analysis_id, user_id=user_id).first()
    if analysis is None:
        return jsonify(error="Analysis not found."), 404

    artifact = next(
        (
            item
            for item in analysis.exports
            if item.artifact_type == "TXT_AUDIT"
        ),
        None,
    )
    if artifact is None:
        return jsonify(error="Audit report is not available."), 404

    export_root = Path(current_app.config["EXPORTS_FOLDER"]).resolve()
    audit_path = Path(artifact.file_path).resolve()
    if not audit_path.is_relative_to(export_root) or not audit_path.is_file():
        current_app.logger.error(
            "Audit artifact path is invalid or missing for analysis %s",
            analysis_id,
        )
        return jsonify(error="Audit report is not available."), 404

    return send_file(
        audit_path,
        mimetype="text/plain",
        as_attachment=True,
        download_name=audit_path.name,
    )
