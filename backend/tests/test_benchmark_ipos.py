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
from app.exporters.txt_audit_builder import build_txt_audit_report


def _financials(rows):
    return [
        FinancialPeriod(
            period_label=period,
            months=months,
            revenue_cr=revenue,
            ebitda_cr=ebitda,
            non_operating_other_income_cr=other_income,
            pat_cr=pat,
            cfo_cr=cfo,
            net_worth_cr=net_worth,
            total_debt_cr=debt,
            is_peak_season_stub=peak_season,
        )
        for (
            period,
            months,
            revenue,
            ebitda,
            other_income,
            pat,
            cfo,
            net_worth,
            debt,
            peak_season,
        ) in rows
    ]


def _maxwell():
    extracted = ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Maxwell Engineering Solutions Limited",
            segment="SME",
            price_floor=154,
            price_cap=158,
            lot_size=800,
            pre_issue_shares=10_050_275,
            fresh_issue_shares=3_648_000,
            objects_debt_repayment_cr=4.3,
            objects_capex_cr=24.5,
            objects_working_capital_cr=14,
            monitoring_agency="CARE Ratings Limited",
            page_citations={"offer": 54},
        ),
        financials=_financials(
            [
                ("FY24", 12, 10.54, 4.25, 0, 3.16, 3.58, 3.33, 3.19, False),
                ("FY25", 12, 22.10, 11.69, 0, 9.18, 7.37, 13.01, 8.60, False),
                ("FY26", 12, 29.45, 15.19, 0, 11.86, 7.48, 24.87, 16.73, False),
                ("4M_FY27", 4, 11.88, 4.29, 0, 3.05, 3.91, 27.92, 15.77, False),
            ]
        ),
        peers=[
            PeerCompany(name="Omnitech Engineering", revenue_cr=511.3, pe_ratio=85.8),
            PeerCompany(name="Sunita Tools", revenue_cr=47.31, pe_ratio=104.7),
        ],
    )
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Underwater pelletizing wear components exporter",
        capacity_utilization_summary="Recently relocated to Waghodia GIDC",
        export_revenue_pct=84.73,
        import_raw_material_pct=62.35,
        has_forex_hedging=False,
        has_competing_promoter_entity=True,
        macro_tailwinds=["4.7%-8.8% global pelletizer CAGR"],
        sanctions_and_tariff_risks=[
            "Unhedged export and imported carbide exposure"
        ],
        regulatory_and_governance_flags=[
            "Disclosed trademark opposition and late TDS filings"
        ],
    )
    return extracted, scan


def _gujarat_victory():
    extracted = ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Gujarat Victory Forgings Limited",
            segment="MAINBOARD",
            price_floor=142,
            price_cap=152,
            lot_size=98,
            pre_issue_shares=67_447_500,
            fresh_issue_shares=6_500_000,
            ofs_shares=12_000_000,
            objects_debt_repayment_cr=40,
            objects_capex_cr=32.92,
            monitoring_agency="CARE Ratings Limited",
        ),
        financials=_financials(
            [
                ("FY24", 12, 511.15, 15.34, 0, 9.31, 19.36, 64.32, 25.50, False),
                ("FY25", 12, 607.65, 28.38, 0, 20.38, 18.50, 87.01, 26.73, False),
                ("FY26", 12, 816.99, 55.30, 12.49, 49.92, -32.81, 136.82, 40.86, False),
            ]
        ),
        peers=[
            PeerCompany(
                name="Jain Resource Recycling",
                revenue_cr=9543.11,
                pe_ratio=27.5,
            )
        ],
    )
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Copper scrap recycler and cathode manufacturer",
        capacity_utilization_summary="90.9% cathode utilization",
        single_state_revenue_pct=80.67,
        has_sebi_or_severe_compliance_flag=True,
        regulatory_and_governance_flags=[
            "Disclosed promoter-group SEBI penalty and pending defaults"
        ],
    )
    return extracted, scan


def _bombay_coated():
    extracted = ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Bombay Coated and Special Steels Limited",
            segment="MAINBOARD",
            price_floor=78,
            price_cap=82,
            lot_size=182,
            pre_issue_shares=40_500_091,
            fresh_issue_shares=22_324_024,
            objects_debt_repayment_cr=125,
            monitoring_agency="CARE Ratings Limited",
        ),
        financials=_financials(
            [
                ("FY24", 12, 755.26, 59.32, 0, 21.14, 11.49, 54.36, 234.16, False),
                ("FY25", 12, 1055.71, 77.03, 0, 28.67, 32.09, 83.05, 276.96, False),
                ("FY26", 12, 1266.82, 89.10, 0, 30.54, 10.22, 121.58, 338.45, False),
                ("Q1_FY27", 3, 397.08, 32.64, 0, 15.08, 72.31, 136.62, 273.69, True),
            ]
        ),
        peers=[
            PeerCompany(name="BMW Industries", revenue_cr=600, pe_ratio=12.7)
        ],
    )
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Coated steel processing centre for appliance OEMs",
        capacity_utilization_summary="60%-64% slitting and CTL utilization",
        single_supplier_dependency_pct=86.65,
    )
    return extracted, scan


def _vishwas_refoils():
    extracted = ExtractedRHPData(
        offer=OfferMetadata(
            company_name="Vishwas Refoils & Consumer Limited",
            segment="SME",
            price_floor=85,
            price_cap=90,
            lot_size=1600,
            pre_issue_shares=6_685_060,
            fresh_issue_shares=2_864_000,
            objects_capex_cr=19.3,
            new_sanctioned_project_debt_cr=40.54,
        ),
        financials=_financials(
            [
                ("FY24", 12, 79.79, 1.30, 0, 0.73, -8.05, 3.88, 8.47, False),
                ("FY25", 12, 237.29, 4.56, 0, 2.74, -0.36, 6.96, 9.95, False),
                ("FY26", 12, 310.26, 7.75, 0, 5.06, 0.50, 15.06, 10.79, False),
            ]
        ),
        peers=[
            PeerCompany(name="Kriti Nutrients", revenue_cr=921.5, pe_ratio=11.2)
        ],
    )
    scan = CompanyAndSanctionsProfile(
        business_model_summary="Edible oil processor and mustard oil manufacturer",
        capacity_utilization_summary="29.9% mustard oil utilization",
        single_state_revenue_pct=93.69,
        has_competing_promoter_entity=True,
    )
    return extracted, scan


def test_benchmark_1_maxwell_engineering_and_audit_export(tmp_path):
    extracted, scan = _maxwell()
    book = run_skill_book_methods_calculator(extracted)
    sebi = run_skill_sebi_guardrails_auditor(extracted, book)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)

    assert book.headline_post_issue_pe == 18.25
    assert book.post_ipo_de_ratio == 0.14
    assert book.cfo_to_pat_3yr_pct == 76.2
    assert verdict.short_term_verdict == "SELECTIVE APPLY"
    assert verdict.long_term_verdict == "WATCHLIST (Post-Execution)"

    report = FullIPOAnalysisReport(
        extracted=extracted,
        company_scan=scan,
        book_methods=book,
        sebi_guardrails=sebi,
        verdict=verdict,
        audit_trace=AuditTrace(
            run_timestamp_utc="2026-12-10 00:00:00 UTC",
            formula_derivations={"Headline_PE": "18.25x"},
            page_citations={"offer": 54},
            extraction_confidence={"offer": 0.99},
        ),
    )
    audit_path = build_txt_audit_report(report, tmp_path)
    text = open(audit_path, encoding="utf-8").read()
    assert "[STAGE_2_BOOK_METHODS]" in text
    assert "18.25x" in text
    assert "You are in the driver's seat" in text


def test_benchmark_2_gujarat_victory_forgings():
    extracted, scan = _gujarat_victory()
    book = run_skill_book_methods_calculator(extracted)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)

    assert book.ofs_pct > 64.0
    assert book.cfo_to_pat_3yr_pct == 6.3
    assert book.normalized_post_issue_pe >= 27.0
    assert verdict.short_term_verdict == "SKIP"
    assert verdict.long_term_verdict == "AVOID"


def test_benchmark_3_bombay_coated_and_special_steels():
    extracted, scan = _bombay_coated()
    book = run_skill_book_methods_calculator(extracted)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)

    assert book.pre_ipo_de_ratio == 2.0
    assert book.post_ipo_de_ratio < 0.60
    assert book.seasonality_warning is not None
    assert verdict.short_term_verdict == "SELECTIVE APPLY"
    assert verdict.long_term_verdict == "WATCHLIST (Post-Execution)"


def test_benchmark_4_vishwas_refoils():
    extracted, scan = _vishwas_refoils()
    book = run_skill_book_methods_calculator(extracted)
    verdict = run_skill_verdict_and_audit_writer(extracted, scan, book)

    assert book.capex_stress_test_status == "FAIL"
    assert book.post_ipo_de_ratio > 1.0
    assert book.headline_post_issue_pe == 16.98
    assert verdict.short_term_verdict == "SKIP"
    assert verdict.long_term_verdict == "AVOID"
