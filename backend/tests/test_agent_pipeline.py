import json
from types import SimpleNamespace

from app.agent.orchestrator import run_ipo_agent_pipeline
from app.agent.schemas import (
    CompanyAndSanctionsProfile,
    ExtractedRHPData,
    FinancialPeriod,
    OfferMetadata,
)
from app.agent.skills.book_methods_calculator import (
    run_skill_book_methods_calculator,
)
from app.agent.skills.company_and_sanctions_scan import (
    run_skill_company_and_sanctions_scan,
)
from app.agent.skills.rhp_extractor import run_skill_rhp_extractor
from app.agent.skills.sebi_guardrails_auditor import (
    run_skill_sebi_guardrails_auditor,
)
from app.agent.skills.verdict_and_audit_writer import (
    run_skill_verdict_and_audit_writer,
)


class FakeModels:
    def __init__(self, response_text):
        self.response_text = response_text
        self.config = None

    def generate_content(self, *, model, contents, config):
        assert model == "test-model"
        assert contents
        self.config = config
        return SimpleNamespace(text=self.response_text)


def _extracted_data():
    return ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Model Company",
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


def test_extractor_uses_gemini_structured_schema_and_authoritative_user_metadata(
    monkeypatch,
):
    models = FakeModels(_extracted_data().model_dump_json())
    monkeypatch.setattr(
        "app.agent.skills.rhp_extractor.create_gemini_client",
        lambda: (SimpleNamespace(models=models), "test-model"),
    )

    extracted = run_skill_rhp_extractor(
        {"cover_excerpt": "public prospectus excerpt"},
        {
            "company_name": "User Company",
            "segment": "SME",
            "price_floor": 15,
            "price_cap": 18,
            "lot_size": 20,
        },
    )

    assert extracted.offer.company_name == "User Company"
    assert extracted.offer.segment == "SME"
    assert extracted.offer.price_floor == 15
    assert extracted.offer.price_cap == 18
    assert extracted.offer.lot_size == 20
    assert models.config.response_schema is ExtractedRHPData


def test_company_scan_uses_validated_profile_schema(monkeypatch):
    models = FakeModels(
        json.dumps(
            {
                "business_model_summary": "Manufactures components",
                "capacity_utilization_summary": "Not disclosed",
                "macro_tailwinds": ["Disclosed demand trend"],
            }
        )
    )
    monkeypatch.setattr(
        "app.agent.skills.company_and_sanctions_scan.create_gemini_client",
        lambda: (SimpleNamespace(models=models), "test-model"),
    )

    profile = run_skill_company_and_sanctions_scan(
        _extracted_data(), {"sections": {"risk_factors": {}}}
    )

    assert profile.macro_tailwinds == ["Disclosed demand trend"]
    assert models.config.response_schema is CompanyAndSanctionsProfile


def test_orchestrator_runs_all_skills_in_order_and_records_audit(monkeypatch):
    extracted = _extracted_data()
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Manufactures components",
        capacity_utilization_summary="Not disclosed",
    )
    book = run_skill_book_methods_calculator(extracted)
    guardrails = run_skill_sebi_guardrails_auditor(extracted, book)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)
    called = []

    monkeypatch.setattr(
        "app.agent.orchestrator.run_skill_rhp_extractor",
        lambda _parsed, _metadata: called.append("extract") or extracted,
    )
    monkeypatch.setattr(
        "app.agent.orchestrator.run_skill_company_and_sanctions_scan",
        lambda _extracted, _parsed: called.append("scan") or scan,
    )
    monkeypatch.setattr(
        "app.agent.orchestrator.run_skill_book_methods_calculator",
        lambda _extracted: called.append("book") or book,
    )
    monkeypatch.setattr(
        "app.agent.orchestrator.run_skill_sebi_guardrails_auditor",
        lambda _extracted, _book: called.append("sebi") or guardrails,
    )
    monkeypatch.setattr(
        "app.agent.orchestrator.run_skill_verdict_and_audit_writer",
        lambda _extracted, _scan, _book: called.append("verdict") or verdict,
    )
    steps = []

    report = run_ipo_agent_pipeline({}, {}, on_step=steps.append)

    assert called == ["extract", "scan", "book", "sebi", "verdict"]
    assert steps == [0, 1, 2, 3, 4]
    assert report.audit_trace.formula_derivations["Post_Issue_Shares"] == (
        "1,000 + 100 = 1,100"
    )
