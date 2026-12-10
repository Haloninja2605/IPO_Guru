import os

from flask import current_app

from app import db
from app.agent.orchestrator import run_ipo_agent_pipeline
from app.exporters.txt_audit_builder import build_txt_audit_report
from app.models.export_artifact import ExportArtifact
from app.models.ipo_analysis import IPOAnalysis
from app.services.pdf_parser import parse_rhp_pdf
from app.tasks.celery_app import celery

PIPELINE_STEPS = [
    (1, "STEP_1_EXTRACT", "RHP extractor: offer, financials, and peers", 20),
    (2, "STEP_2_SCAN", "Company profile and disclosed risk scan", 45),
    (3, "STEP_3_BOOK_METHODS", "Deterministic book methods calculations", 70),
    (4, "STEP_4_SEBI", "SEBI disclosure guardrails review", 88),
    (5, "STEP_5_VERDICT", "Dual-lens verdict and audit report", 96),
]


@celery.task(bind=True, name="app.tasks.analyze_rhp_task")
def analyze_rhp_task(self, analysis_id: int, file_path: str):
    analysis = db.session.get(IPOAnalysis, analysis_id)
    if analysis is None:
        raise LookupError(f"IPOAnalysis {analysis_id} was not found.")

    def report_progress(step_index: int) -> None:
        step_number, step_code, message, progress = PIPELINE_STEPS[step_index]
        self.update_state(
            state="PROGRESS",
            meta={
                "analysis_id": analysis_id,
                "step_number": step_number,
                "step_code": step_code,
                "message": message,
                "progress": progress,
            },
        )

    audit_path = None
    try:
        analysis.status = "PROCESSING"
        db.session.commit()

        parsed_data = parse_rhp_pdf(file_path)
        user_meta = {
            "company_name": analysis.company_name,
            "segment": analysis.segment,
            "price_floor": analysis.price_band_floor,
            "price_cap": analysis.price_band_cap,
            "lot_size": analysis.lot_size,
        }
        report = run_ipo_agent_pipeline(
            parsed_data,
            user_meta,
            on_step=report_progress,
        )
        audit_path = build_txt_audit_report(
            report, current_app.config["EXPORTS_FOLDER"]
        )
        artifact = ExportArtifact(
            analysis_id=analysis.id,
            artifact_type="TXT_AUDIT",
            file_path=audit_path,
        )
        db.session.add(artifact)

        analysis.company_name = report.extracted.offer.company_name
        analysis.status = "COMPLETED"
        analysis.short_term_verdict = report.verdict.short_term_verdict
        analysis.long_term_verdict = report.verdict.long_term_verdict
        analysis.result_payload = {
            **report.model_dump(mode="json"),
            "ingestion_summary": {
                "total_pages": parsed_data["total_pages"],
                "sections_found": parsed_data["section_index"],
                "financial_tables_extracted": parsed_data["financial_tables_count"],
            },
            "milestone_note": "Analysis is based on uploaded RHP excerpts and the stated rubric.",
        }
        db.session.commit()
        from app.api.analysis import invalidate_analysis_cache

        invalidate_analysis_cache(analysis.user_id, analysis.id)

        return {
            "analysis_id": analysis_id,
            "status": "COMPLETED",
            "progress": 100,
            "short_term_verdict": analysis.short_term_verdict,
            "long_term_verdict": analysis.long_term_verdict,
        }
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("RHP analysis task failed for analysis %s", analysis_id)
        if audit_path:
            try:
                os.remove(audit_path)
            except FileNotFoundError:
                pass
            except OSError:
                current_app.logger.exception(
                    "Could not remove incomplete audit report for analysis %s",
                    analysis_id,
                )
        analysis = db.session.get(IPOAnalysis, analysis_id)
        if analysis is not None:
            analysis.status = "FAILED"
            analysis.result_payload = {"error": str(exc)}
            db.session.commit()
        raise
