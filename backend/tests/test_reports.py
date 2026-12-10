import csv
import io
import zipfile
from pathlib import Path
from types import SimpleNamespace

from openpyxl import load_workbook

from app import db
from app.agent.schemas import (
    AuditTrace,
    CompanyAndSanctionsProfile,
    ExtractedRHPData,
    FinancialPeriod,
    FullIPOAnalysisReport,
    OfferMetadata,
    PeerCompany,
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
from app.exporters.excel_builder import build_excel_report
from app.exporters.powerbi_client import (
    build_powerbi_bundle,
    push_analysis_to_powerbi,
)
from app.models import ExportArtifact, IPOAnalysis
from app.tasks.report_tasks import generate_excel_report_task


def _headers(session):
    return {"Authorization": f"Bearer {session['access_token']}"}


def _report():
    extracted = ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Example Engineering Limited",
            cin="L12345MH2020PLC123456",
            segment="MAINBOARD",
            price_floor=95,
            price_cap=100,
            lot_size=150,
            pre_issue_shares=10_000_000,
            fresh_issue_shares=2_000_000,
            ofs_shares=500_000,
            objects_debt_repayment_cr=5,
            estimated_issue_expenses_cr=2,
            page_citations={"offer": 25},
        ),
        financials=[
            FinancialPeriod(
                period_label=period,
                months=12,
                revenue_cr=revenue,
                ebitda_cr=ebitda,
                pat_cr=pat,
                cfo_cr=cfo,
                net_worth_cr=net_worth,
                total_debt_cr=debt,
            )
            for period, revenue, ebitda, pat, cfo, net_worth, debt in [
                ("FY24", 100, 20, 10, 8, 40, 20),
                ("FY25", 120, 25, 12, 10, 45, 22),
                ("FY26", 150, 30, 15, 14, 50, 25),
            ]
        ],
        peers=[
            PeerCompany(
                name="Listed Comparable",
                revenue_cr=500,
                pe_ratio=20,
                pb_ratio=3,
                roe_pct=15,
            )
        ],
    )
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Industrial components manufacturer.",
        capacity_utilization_summary="Operating at 80% capacity.",
        sanctions_and_tariff_risks=["Unhedged foreign exchange exposure."],
        regulatory_and_governance_flags=["One pending litigation disclosed."],
    )
    book = run_skill_book_methods_calculator(extracted)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)
    return FullIPOAnalysisReport(
        extracted=extracted,
        company_scan=scan,
        book_methods=book,
        sebi_guardrails=run_skill_sebi_guardrails_auditor(extracted, book),
        verdict=verdict,
        audit_trace=AuditTrace(
            run_timestamp_utc="2026-12-10 00:00:00 UTC",
            formula_derivations={"normalized_pe": "Post-issue market cap / normalized PAT"},
            page_citations={"offer": 25},
            extraction_confidence={"offer": 0.95},
        ),
    )


def test_excel_report_contains_formula_driven_sheets_and_charts(tmp_path):
    report = _report()

    path = build_excel_report(report, tmp_path)
    workbook = load_workbook(path, data_only=False)

    assert workbook.sheetnames == [
        "Executive_Summary",
        "Pro_Forma_Balance_Sheet",
        "Restated_Financials_3Yr",
        "Peer_Valuation",
        "Risk_&_Governance_Log",
    ]
    assert workbook["Pro_Forma_Balance_Sheet"]["B7"].value == "=B5+B6"
    assert workbook["Pro_Forma_Balance_Sheet"]["C15"].value == "=B15+B9"
    assert workbook["Restated_Financials_3Yr"]["F12"].value.startswith("=IF(")
    assert workbook["Peer_Valuation"]["C4"].value == "='Pro_Forma_Balance_Sheet'!B23"
    assert len(workbook["Pro_Forma_Balance_Sheet"]._charts) == 1
    assert len(workbook["Peer_Valuation"]._charts) == 1


def test_powerbi_kit_contains_star_schema_csvs_and_loader(tmp_path):
    report = _report()

    path = build_powerbi_bundle(report, 42, tmp_path)

    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        assert {
            "Fact_Analysis.csv",
            "Dim_Company.csv",
            "Dim_Offer.csv",
            "Fact_FinancialPeriod.csv",
            "Fact_Peer.csv",
            "Fact_Risk.csv",
            "PowerQuery_LoadAll.m",
            "README.txt",
        }.issubset(names)
        rows = list(
            csv.DictReader(
                io.StringIO(
                    archive.read("Fact_Analysis.csv").decode("utf-8")
                )
            )
        )
        assert rows[0]["analysis_id"] == "42"
        assert "Fact_FinancialPeriod" in archive.read(
            "PowerQuery_LoadAll.m"
        ).decode("utf-8")
        loader = archive.read("PowerQuery_LoadAll.m").decode("utf-8")
        assert loader.startswith("let\n")
        assert "File.Contents(ExportFolder & \"\\\" & FileName)" in loader
        assert archive.read("Example_Engineering_Limited.pbip")


def test_powerbi_push_uses_configured_api_and_returns_view_embed(monkeypatch):
    report = _report()
    config = {
        "POWERBI_TENANT_ID": "tenant-id",
        "POWERBI_CLIENT_ID": "client-id",
        "POWERBI_CLIENT_SECRET": "client-secret",
        "POWERBI_WORKSPACE_ID": "workspace-id",
        "POWERBI_DATASET_ID": "dataset-id",
        "POWERBI_REPORT_ID": "report-id",
    }
    responses = iter(
        [
            {"access_token": "service-access-token"},
            {},
            {"embedUrl": "https://app.powerbi.com/reportEmbed?reportId=report-id"},
            {"token": "short-lived-embed-token", "expiration": "2026-12-10T01:00:00Z"},
        ]
    )
    calls = []

    class FakeResponse:
        content = b"{}"

        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse(next(responses))

    monkeypatch.setattr("app.exporters.powerbi_client.requests.request", fake_request)

    result = push_analysis_to_powerbi(report, 42, config)

    assert result == {
        "report_id": "report-id",
        "embed_url": "https://app.powerbi.com/reportEmbed?reportId=report-id",
        "embed_token": "short-lived-embed-token",
        "expiration": "2026-12-10T01:00:00Z",
    }
    pushed = calls[1][2]["json"]["rows"][0]
    assert set(pushed) == {
        "analysis_id",
        "company_id",
        "offer_id",
        "short_term_verdict",
        "long_term_verdict",
        "headline",
        "fresh_issue_cr",
        "ofs_cr",
        "total_issue_size_cr",
        "post_issue_market_cap_cr",
        "normalized_post_issue_pe",
        "post_issue_pb",
        "peer_avg_pe",
        "implied_pe_discount_pct",
        "cash_conversion_pct",
        "rubric_version",
    }
    assert all(call[2]["timeout"] == (5, 15) for call in calls)


def test_excel_export_task_persists_user_scoped_artifact_and_downloads(
    app, client, registered_user
):
    user_id = registered_user["user"]["id"]
    report = _report()
    with app.app_context():
        analysis = IPOAnalysis(
            user_id=user_id,
            company_name=report.extracted.offer.company_name,
            rhp_filename="example.pdf",
            status="COMPLETED",
            result_payload={
                **report.model_dump(mode="json"),
                "ingestion_summary": {"total_pages": 2},
            },
        )
        db.session.add(analysis)
        db.session.commit()
        analysis_id = analysis.id

    response = generate_excel_report_task.apply(
        args=(analysis_id, user_id), throw=True
    )
    assert response.result["artifact_type"] == "XLSX"

    with app.app_context():
        artifact = db.session.get(ExportArtifact, response.result["artifact_id"])
        assert artifact is not None
        assert artifact.file_path.startswith(
            str(Path(app.config["EXPORTS_FOLDER"]) / str(user_id) / str(analysis_id))
        )
        assert Path(artifact.file_path).is_file()
        artifact_id = artifact.id

    download = client.get(
        f"/api/reports/{analysis_id}/artifacts/{artifact_id}",
        headers=_headers(registered_user),
    )
    assert download.status_code == 200
    assert download.headers["Content-Type"].startswith(
        "application/vnd.openxmlformats-officedocument"
    )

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
    assert (
        client.get(
            f"/api/reports/{analysis_id}/artifacts/{artifact_id}",
            headers=_headers(foreign_session),
        ).status_code
        == 404
    )

    with app.app_context():
        artifact = db.session.get(ExportArtifact, artifact_id)
        artifact.file_path = str(Path(app.instance_path) / "outside.xlsx")
        db.session.commit()
    assert (
        client.get(
            f"/api/reports/{analysis_id}/artifacts/{artifact_id}",
            headers=_headers(registered_user),
        ).status_code
        == 404
    )


def test_reports_api_requires_completed_owned_analysis_and_optional_powerbi_config(
    app, client, registered_user, monkeypatch
):
    with app.app_context():
        analysis = IPOAnalysis(
            user_id=registered_user["user"]["id"],
            rhp_filename="pending.pdf",
            status="PROCESSING",
        )
        db.session.add(analysis)
        db.session.commit()
        analysis_id = analysis.id

    headers = _headers(registered_user)
    assert client.get("/api/reports/powerbi/status", headers=headers).get_json() == {
        "configured": False
    }
    assert (
        client.post(
            f"/api/reports/{analysis_id}/excel", headers=headers
        ).status_code
        == 409
    )
    assert (
        client.get(
            "/api/reports/powerbi/status"
        ).status_code
        == 401
    )

    report = _report()
    with app.app_context():
        completed = IPOAnalysis(
            user_id=registered_user["user"]["id"],
            rhp_filename="completed.pdf",
            status="COMPLETED",
            result_payload=report.model_dump(mode="json"),
        )
        db.session.add(completed)
        db.session.commit()
        completed_id = completed.id

    queued = {}

    def fake_apply_async(*, args, task_id):
        queued.update(args=args, task_id=task_id)
        return SimpleNamespace(id=task_id)

    monkeypatch.setattr(generate_excel_report_task, "apply_async", fake_apply_async)
    owner_headers = _headers(registered_user)
    queued_response = client.post(
        f"/api/reports/{completed_id}/excel", headers=owner_headers
    )
    assert queued_response.status_code == 202
    task_id = queued_response.get_json()["task_id"]
    assert task_id.startswith(
        f"export-u{registered_user['user']['id']}-a{completed_id}-"
    )
    assert queued["args"] == (
        completed_id,
        registered_user["user"]["id"],
    )
    assert (
        client.get(
            f"/api/reports/tasks/{task_id}?analysis_id={completed_id}",
            headers=owner_headers,
        ).get_json()["state"]
        == "PENDING"
    )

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
    foreign_headers = _headers(foreign_session)
    assert (
        client.get(
            f"/api/reports/{completed_id}", headers=foreign_headers
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/reports/{completed_id}/excel", headers=foreign_headers
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/reports/tasks/{task_id}?analysis_id={completed_id}",
            headers=foreign_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/reports/{completed_id}/powerbi-push",
            headers=_headers(registered_user),
        ).status_code
        == 409
    )
