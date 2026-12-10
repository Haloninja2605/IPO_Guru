import io
from pathlib import Path
from types import SimpleNamespace

import fitz

from app import db
from app.api.analysis import cache_key_for
from app.agent.schemas import (
    AuditTrace,
    CompanyAndSanctionsProfile,
    ExtractedRHPData,
    FinancialPeriod,
    FullIPOAnalysisReport,
    OfferMetadata,
)
from app.agent.skills.book_methods_calculator import (
    run_skill_book_methods_calculator,
)
from app.agent.skills.sebi_guardrails_auditor import (
    run_skill_sebi_guardrails_auditor,
)
from app.agent.skills.verdict_and_audit_writer import (
    run_skill_verdict_and_audit_writer,
)
from app.models import ExportArtifact, IPOAnalysis
from app.tasks.rhp_tasks import analyze_rhp_task


def _headers(session):
    return {"Authorization": f"Bearer {session['access_token']}"}


def _minimal_pdf():
    document = fitz.open()
    document.new_page()
    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def test_upload_requires_authentication(client):
    response = client.post("/api/rhp/upload")

    assert response.status_code == 401


def test_upload_rejects_non_pdf_and_invalid_numeric_fields(client, registered_user):
    headers = _headers(registered_user)
    invalid_file = client.post(
        "/api/rhp/upload",
        headers=headers,
        data={"file": (io.BytesIO(b"not a pdf"), "prospectus.pdf")},
        content_type="multipart/form-data",
    )
    assert invalid_file.status_code == 400

    invalid_fields = client.post(
        "/api/rhp/upload",
        headers=headers,
        data={
            "file": (io.BytesIO(_minimal_pdf()), "prospectus.pdf"),
            "price_band_floor": "200",
            "price_band_cap": "100",
        },
        content_type="multipart/form-data",
    )
    assert invalid_fields.status_code == 400


def test_upload_rejects_pdf_above_configured_file_limit(
    app, client, registered_user
):
    app.config["MAX_UPLOAD_SIZE"] = 5
    response = client.post(
        "/api/rhp/upload",
        headers=_headers(registered_user),
        data={"file": (io.BytesIO(_minimal_pdf()), "large.pdf")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 413
    assert response.get_json()["error"] == "RHP PDF exceeds the 60 MB upload limit."


def test_upload_creates_user_owned_analysis_and_queues_task(
    app, client, registered_user, monkeypatch
):
    queued = {}

    def fake_apply_async(*, args, task_id):
        queued.update(args=args, task_id=task_id)
        return SimpleNamespace(id=task_id)

    monkeypatch.setattr(analyze_rhp_task, "apply_async", fake_apply_async)
    response = client.post(
        "/api/rhp/upload",
        headers=_headers(registered_user),
        data={
            "file": (io.BytesIO(_minimal_pdf()), "sample.pdf"),
            "company_name": "Example IPO",
            "segment": "SME",
            "price_band_floor": "100",
            "price_band_cap": "110",
            "lot_size": "10",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 202
    result = response.get_json()
    assert result["status"] == "PENDING"
    assert result["task_id"] == queued["task_id"]
    assert queued["args"][0] == result["analysis_id"]

    with app.app_context():
        analysis = db.session.get(IPOAnalysis, result["analysis_id"])
        assert analysis.user_id == registered_user["user"]["id"]
        assert analysis.company_name == "Example IPO"
        assert analysis.status == "PENDING"
        assert analysis.celery_task_id == result["task_id"]
        assert analysis.to_summary()["price_band"] == "₹100 - ₹110"
        assert queued["args"][1].endswith("_sample.pdf")


def test_worker_completes_analysis_and_persists_report_and_audit(
    app, registered_user, monkeypatch
):
    with app.app_context():
        analysis = IPOAnalysis(
            user_id=registered_user["user"]["id"],
            rhp_filename="sample.pdf",
            status="PENDING",
        )
        db.session.add(analysis)
        db.session.commit()
        analysis_id = analysis.id
        cache_key = cache_key_for(registered_user["user"]["id"], analysis_id)
        app.extensions["redis"].setex(cache_key, 86400, '{"stale":true}')

    parsed_data = {
        "total_pages": 2,
        "section_index": {"risk_factors": 2},
        "financial_tables_count": 1,
    }
    monkeypatch.setattr(
        "app.tasks.rhp_tasks.parse_rhp_pdf", lambda _path: parsed_data
    )

    extracted = ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Test IPO",
            segment="MAINBOARD",
            price_floor=10,
            price_cap=12,
            lot_size=10,
            pre_issue_shares=1_000,
            fresh_issue_shares=100,
        ),
        financials=[
            FinancialPeriod(
                period_label="FY26",
                revenue_cr=100,
                ebitda_cr=20,
                pat_cr=10,
                cfo_cr=9,
                net_worth_cr=50,
                total_debt_cr=20,
            )
        ],
    )
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Test business",
        capacity_utilization_summary="Not disclosed",
    )
    book = run_skill_book_methods_calculator(extracted)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)
    report = FullIPOAnalysisReport(
        extracted=extracted,
        company_scan=scan,
        book_methods=book,
        sebi_guardrails=run_skill_sebi_guardrails_auditor(extracted, book),
        verdict=verdict,
        audit_trace=AuditTrace(
            run_timestamp_utc="2026-12-10 00:00:00 UTC",
            formula_derivations={},
            page_citations={},
            extraction_confidence={},
        ),
    )

    def fake_pipeline(_parsed_data, _user_meta, on_step):
        for index in range(5):
            on_step(index)
        return report

    monkeypatch.setattr(
        "app.tasks.rhp_tasks.run_ipo_agent_pipeline", fake_pipeline
    )

    result = analyze_rhp_task.apply(
        args=(analysis_id, "unused.pdf"),
        throw=True,
    )

    assert result.result["status"] == "COMPLETED"
    with app.app_context():
        saved = db.session.get(IPOAnalysis, analysis_id)
        assert saved.status == "COMPLETED"
        assert saved.result_payload["ingestion_summary"] == {
            "total_pages": 2,
            "sections_found": {"risk_factors": 2},
            "financial_tables_extracted": 1,
        }
        assert saved.short_term_verdict == verdict.short_term_verdict
        assert saved.long_term_verdict == verdict.long_term_verdict
        assert len(saved.exports) == 1
        assert saved.exports[0].artifact_type == "TXT_AUDIT"
        assert saved.exports[0].file_path.endswith(".txt")
        assert Path(saved.exports[0].file_path).is_file()
        assert cache_key not in app.extensions["redis"].values


def test_full_analysis_endpoint_caches_completed_report_for_its_owner(
    app, client, registered_user
):
    with app.app_context():
        analysis = IPOAnalysis(
            user_id=registered_user["user"]["id"],
            company_name="Test IPO",
            rhp_filename="sample.pdf",
            status="COMPLETED",
            result_payload={"verdict": {"short_term_verdict": "SELECTIVE APPLY"}},
        )
        db.session.add(analysis)
        db.session.commit()
        analysis_id = analysis.id

    url = f"/api/analysis/{analysis_id}"
    assert client.get(url).status_code == 401
    first_response = client.get(url, headers=_headers(registered_user))
    second_response = client.get(url, headers=_headers(registered_user))

    assert first_response.status_code == 200
    assert first_response.headers["X-Cache"] == "MISS"
    assert first_response.get_json()["report"]["verdict"]["short_term_verdict"] == (
        "SELECTIVE APPLY"
    )
    assert second_response.status_code == 200
    assert second_response.headers["X-Cache"] == "HIT"

    with app.app_context():
        pending_analysis = IPOAnalysis(
            user_id=registered_user["user"]["id"],
            rhp_filename="pending.pdf",
            status="PROCESSING",
        )
        db.session.add(pending_analysis)
        db.session.commit()
        pending_id = pending_analysis.id

    pending_response = client.get(
        f"/api/analysis/{pending_id}", headers=_headers(registered_user)
    )
    assert pending_response.status_code == 409
    assert pending_response.get_json()["status"] == "PROCESSING"

    foreign_registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "Another Investor",
            "email": "other@example.com",
            "password": "secure-password",
            "terms_accepted": True,
        },
    )
    assert foreign_registration.status_code == 201
    foreign_session = client.post(
        "/api/auth/login",
        json={"email": "other@example.com", "password": "secure-password"},
    ).get_json()
    foreign_response = client.get(url, headers=_headers(foreign_session))
    assert foreign_response.status_code == 404
    foreign_audit_response = client.get(
        f"/api/analysis/{analysis_id}/audit-txt",
        headers=_headers(foreign_session),
    )
    assert foreign_audit_response.status_code == 404


def test_audit_download_is_owned_and_confined_to_export_folder(
    app, client, registered_user
):
    with app.app_context():
        analysis = IPOAnalysis(
            user_id=registered_user["user"]["id"],
            rhp_filename="sample.pdf",
            status="COMPLETED",
        )
        db.session.add(analysis)
        db.session.flush()
        Path(app.config["EXPORTS_FOLDER"]).mkdir(parents=True, exist_ok=True)
        audit_path = str(Path(app.config["EXPORTS_FOLDER"]) / "sample_audit.txt")
        with open(audit_path, "w", encoding="utf-8") as audit_file:
            audit_file.write("audit body")
        db.session.add(
            ExportArtifact(
                analysis_id=analysis.id,
                artifact_type="TXT_AUDIT",
                file_path=audit_path,
            )
        )
        db.session.commit()
        analysis_id = analysis.id

    owned_response = client.get(
        f"/api/rhp/{analysis_id}/audit", headers=_headers(registered_user)
    )
    assert owned_response.status_code == 200
    assert owned_response.data == b"audit body"
    assert "attachment" in owned_response.headers["Content-Disposition"]
    dashboard_audit_response = client.get(
        f"/api/analysis/{analysis_id}/audit-txt",
        headers=_headers(registered_user),
    )
    assert dashboard_audit_response.status_code == 200
    assert dashboard_audit_response.data == b"audit body"

    foreign_registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "Another Investor",
            "email": "other@example.com",
            "password": "secure-password",
            "terms_accepted": True,
        },
    )
    assert foreign_registration.status_code == 201
    foreign_session = client.post(
        "/api/auth/login",
        json={"email": "other@example.com", "password": "secure-password"},
    ).get_json()
    foreign_response = client.get(
        f"/api/rhp/{analysis_id}/audit", headers=_headers(foreign_session)
    )
    assert foreign_response.status_code == 404

    with app.app_context():
        artifact = db.session.query(ExportArtifact).first()
        artifact.file_path = str(app.instance_path) + "/outside.txt"
        db.session.commit()
    escaped_response = client.get(
        f"/api/rhp/{analysis_id}/audit", headers=_headers(registered_user)
    )
    assert escaped_response.status_code == 404
    escaped_dashboard_response = client.get(
        f"/api/analysis/{analysis_id}/audit-txt",
        headers=_headers(registered_user),
    )
    assert escaped_dashboard_response.status_code == 404


def test_task_status_and_analysis_detail_are_limited_to_owner(
    app, client, registered_user, monkeypatch
):
    with app.app_context():
        owner_id = registered_user["user"]["id"]
        analysis = IPOAnalysis(
            user_id=owner_id,
            rhp_filename="sample.pdf",
            celery_task_id="task-for-owner",
            status="PROCESSING",
        )
        db.session.add(analysis)
        db.session.commit()
        analysis_id = analysis.id

    foreign_registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "Another Investor",
            "email": "other@example.com",
            "password": "secure-password",
            "terms_accepted": True,
        },
    )
    assert foreign_registration.status_code == 201
    foreign_session = client.post(
        "/api/auth/login",
        json={"email": "other@example.com", "password": "secure-password"},
    ).get_json()

    status = client.get(
        "/api/tasks/task-for-owner", headers=_headers(foreign_session)
    )
    detail = client.get(
        f"/api/rhp/{analysis_id}", headers=_headers(foreign_session)
    )

    assert status.status_code == 404
    assert detail.status_code == 404

    monkeypatch.setattr(
        "app.api.rhp.AsyncResult",
        lambda task_id, app: SimpleNamespace(
            state="PROGRESS",
            info={
                "analysis_id": analysis_id,
                "step_number": 2,
                "step_code": "STEP_2_SCAN",
                "message": "Company scan",
                "progress": 45,
            },
        ),
    )
    owner_status = client.get(
        "/api/tasks/task-for-owner", headers=_headers(registered_user)
    )
    assert owner_status.status_code == 200
    assert owner_status.get_json()["step_number"] == 2
