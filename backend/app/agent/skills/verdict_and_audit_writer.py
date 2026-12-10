from app.agent.schemas import (
    BookMethodsResult,
    CompanyAndSanctionsProfile,
    DualLensVerdict,
    ExtractedRHPData,
)


def run_skill_verdict_and_audit_writer(
    extracted: ExtractedRHPData,
    scan: CompanyAndSanctionsProfile,
    book: BookMethodsResult,
) -> DualLensVerdict:
    """Apply the documented rubric to disclosed facts and calculated metrics."""
    discount = book.implied_pe_discount_pct or 0.0
    severe_governance = scan.has_sebi_or_severe_compliance_flag
    high_concentration = (
        scan.single_supplier_dependency_pct >= 75.0
        or scan.single_state_revenue_pct >= 85.0
    )

    if (
        book.fresh_issue_pct >= 95.0
        and book.cfo_to_pat_3yr_pct >= 75.0
        and discount >= 35.0
        and book.capex_stress_test_status != "FAIL"
    ):
        short_term = "SELECTIVE APPLY"
        short_term_rationale = (
            f"Strong listing setup on the supplied data: {book.fresh_issue_pct}% "
            f"fresh issue, {book.cfo_to_pat_3yr_pct}% three-year cash conversion, "
            f"and a {discount:.1f}% peer P/E discount. Reassess after checking "
            "institutional demand and current offer disclosures."
        )
    elif (
        book.ofs_pct <= 35.0
        and book.capex_stress_test_status != "FAIL"
        and book.cfo_to_pat_3yr_pct >= 50.0
        and (
            discount >= -5.0
            or (
                book.pre_ipo_de_ratio > 0
                and book.post_ipo_de_ratio <= book.pre_ipo_de_ratio * 0.3
            )
        )
    ):
        short_term = "SELECTIVE APPLY"
        short_term_rationale = (
            f"Balanced indicators at {book.normalized_post_issue_pe}x normalized "
            f"P/E, with post-issue D/E of {book.post_ipo_de_ratio}x. Any valuation "
            "premium to peers remains a material risk. Verify institutional "
            "participation and demand before drawing a conclusion."
        )
    else:
        short_term = "SKIP"
        short_term_rationale = (
            "The supplied financial indicators show limited margin of safety, "
            "significant OFS, or balance-sheet strain. This is a rubric result, "
            "not a prediction of listing performance."
        )

    if (
        book.cfo_to_pat_3yr_pct >= 75.0
        and book.capex_stress_test_status == "PASS"
        and not severe_governance
        and not high_concentration
        and not scan.has_competing_promoter_entity
        and not book.seasonality_warning
    ):
        long_term = "INVEST"
        long_term_rationale = (
            f"Supplied data shows {book.cfo_to_pat_3yr_pct}% three-year CFO/PAT "
            f"and post-issue D/E of {book.post_ipo_de_ratio}x, without the "
            "specified concentration or governance flags. Confirm source data "
            "and execution risks independently."
        )
    elif (
        book.capex_stress_test_status == "FAIL"
        or book.cfo_to_pat_3yr_pct < 25.0
        or (severe_governance and book.ofs_pct > 50.0)
    ):
        long_term = "AVOID"
        long_term_rationale = (
            "The rubric identifies weak operating cash conversion, capex debt "
            "strain, or a severe governance/OFS overhang in the supplied data."
        )
    else:
        long_term = "WATCHLIST (Post-Execution)"
        long_term_rationale = (
            "Monitor subsequent financial periods for margin durability, "
            "supplier/geographic diversification, and resolution of disclosed "
            "governance concerns before reassessing."
        )

    catalysts: list[str] = []
    if book.fresh_issue_pct >= 80.0:
        catalysts.append(
            f"{book.fresh_issue_pct}% fresh issue "
            f"(₹{book.fresh_issue_cr} Cr) is directed to the company."
        )
    if book.post_ipo_de_ratio < book.pre_ipo_de_ratio:
        catalysts.append(
            f"Calculated D/E moves from {book.pre_ipo_de_ratio}x to "
            f"{book.post_ipo_de_ratio}x after the issue assumptions."
        )
    if book.cfo_to_pat_3yr_pct >= 75.0:
        catalysts.append(
            f"Three-year CFO/PAT cash conversion is "
            f"{book.cfo_to_pat_3yr_pct}%."
        )
    if scan.macro_tailwinds:
        catalysts.append(f"RHP-derived macro factor: {scan.macro_tailwinds[0]}")
    while len(catalysts) < 3:
        catalysts.append(
            f"Calculated normalized post-issue P/E is "
            f"{book.normalized_post_issue_pe}x."
        )

    risks: list[str] = []
    if book.cfo_to_pat_3yr_pct < 75.0:
        risks.append(
            f"Three-year CFO/PAT is {book.cfo_to_pat_3yr_pct}%, below the rubric's "
            "75% reference."
        )
    if book.seasonality_warning:
        risks.append(book.seasonality_warning)
    if book.capex_stress_test_status == "FAIL":
        risks.append(book.capex_stress_test_note)
    risks.extend(scan.sanctions_and_tariff_risks[:2])
    risks.extend(scan.regulatory_and_governance_flags[:2])
    while len(risks) < 3:
        risks.append(
            "The supplied data does not establish long-term binding customer or "
            "supplier contracts."
        )

    return DualLensVerdict(
        short_term_verdict=short_term,
        long_term_verdict=long_term,
        empowering_headline=(
            f"{extracted.offer.company_name}: {short_term} for listing | "
            f"{long_term} for long-term review"
        ),
        short_term_rationale=short_term_rationale,
        long_term_rationale=long_term_rationale,
        top_3_catalysts=catalysts[:3],
        top_3_risks=risks[:3],
        pre_open_triggers=[
            "Review the disclosed anchor/institutional allocation and offer terms.",
            "Reassess subscription and market conditions using verified live data.",
        ],
    )
