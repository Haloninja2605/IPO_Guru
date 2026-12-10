from app.agent.schemas import (
    BookMethodsResult,
    ExtractedRHPData,
    SebiGuardrailItem,
)


def run_skill_sebi_guardrails_auditor(
    data: ExtractedRHPData, book: BookMethodsResult
) -> list[SebiGuardrailItem]:
    """Translate selected offer disclosures into plain-language guardrails."""
    offer = data.offer
    is_sme = offer.segment == "SME"
    items: list[SebiGuardrailItem] = []

    if is_sme:
        items.append(
            SebiGuardrailItem(
                rule_id="SEBI_VETTING",
                title="Who Vetted the Document?",
                sebi_provision="SEBI ICDR Reg 229 & 246(2) (SME Chapter IX)",
                status="WARN",
                plain_english_explanation=(
                    "SME offer documents follow the applicable exchange review "
                    "route; do not treat this summary as a confirmation of a "
                    "regulatory approval."
                ),
            )
        )
    else:
        route_ok = "6(1)" in offer.sebi_vetting_route
        items.append(
            SebiGuardrailItem(
                rule_id="SEBI_VETTING",
                title="Disclosed vetting route",
                sebi_provision=f"SEBI ICDR {offer.sebi_vetting_route} (Mainboard)",
                status="INFO" if route_ok else "WARN",
                plain_english_explanation=(
                    "The supplied data identifies the Regulation 6(1) route; "
                    "verify the filing and eligibility directly in the RHP."
                    if route_ok
                    else "The supplied route is not identified as Regulation 6(1); "
                    "verify the disclosed eligibility and applicable requirements."
                ),
            )
        )

    gcp_pct = (
        book.fresh_issue_cr and offer.objects_gcp_cr / book.fresh_issue_cr * 100
    ) or 0.0
    if is_sme:
        ofs_ok = book.ofs_pct <= 20.0
        gcp_ok = gcp_pct <= 15.0 and offer.objects_gcp_cr <= 10.0
        items.append(
            SebiGuardrailItem(
                rule_id="SME_OFS_GCP",
                title="OFS and general corporate purpose disclosures",
                sebi_provision="SEBI ICDR SME offer-document requirements",
                status="INFO" if ofs_ok and gcp_ok else "WARN",
                plain_english_explanation=(
                    f"Disclosed OFS is {book.ofs_pct}% and GCP is {gcp_pct:.1f}% "
                    "of fresh proceeds. Confirm the current limits and calculation "
                    "basis with the filed offer document."
                ),
            )
        )
    else:
        high_ofs = book.ofs_pct > 50.0
        items.append(
            SebiGuardrailItem(
                rule_id="MAINBOARD_OFS",
                title="Fresh issue versus Offer for Sale",
                sebi_provision="SEBI ICDR mainboard offer-document disclosures",
                status="WARN" if high_ofs else "INFO",
                plain_english_explanation=(
                    f"{book.ofs_pct}% of the issue (₹{book.ofs_cr} Cr) is disclosed "
                    "as OFS proceeds to selling shareholders."
                    if high_ofs
                    else f"{book.fresh_issue_pct}% is disclosed as fresh issue "
                    "proceeds for the company."
                ),
            )
        )

    threshold_cr = 50.0 if is_sme else 100.0
    has_agency = bool(offer.monitoring_agency)
    if book.fresh_issue_cr < threshold_cr:
        agency_status = "INFO"
        agency_note = (
            f"Fresh issue proceeds are below the ₹{threshold_cr:g} Cr threshold "
            "used by this check; confirm monitoring requirements against current rules."
        )
    elif has_agency:
        agency_status = "INFO"
        agency_note = (
            f"{offer.monitoring_agency} is disclosed as the monitoring agency; "
            "verify its appointment and scope in the offer document."
        )
    else:
        agency_status = "WARN"
        agency_note = (
            f"Fresh issue proceeds are at least ₹{threshold_cr:g} Cr but no monitoring "
            "agency was identified in the extracted offer data; verify the disclosure."
        )
    items.append(
        SebiGuardrailItem(
            rule_id="MONITORING_AGENCY",
            title="Monitoring of fresh issue proceeds",
            sebi_provision="Applicable SEBI ICDR monitoring-agency requirements",
            status=agency_status,
            plain_english_explanation=agency_note,
        )
    )

    minimum_ticket = int(
        offer.lot_size * offer.price_cap * (2 if is_sme else 1)
    )
    if is_sme:
        items.append(
            SebiGuardrailItem(
                rule_id="SME_LIQUIDITY",
                title="Ticket size and SME trading liquidity",
                sebi_provision="Applicable SME exchange lot and surveillance rules",
                status="WARN",
                plain_english_explanation=(
                    f"Indicative minimum ticket is about ₹{minimum_ticket:,}. "
                    "Lot, lock-in, circuit, and trading restrictions vary by issue "
                    "and exchange; verify current offer and exchange disclosures."
                ),
            )
        )
    else:
        lock_months = (
            36
            if offer.objects_capex_cr > offer.objects_debt_repayment_cr
            else 18
        )
        items.append(
            SebiGuardrailItem(
                rule_id="MAINBOARD_LIQUIDITY",
                title="Indicative ticket size and lock-in disclosures",
                sebi_provision="Applicable SEBI ICDR and listing requirements",
                status="INFO",
                plain_english_explanation=(
                    f"Indicative retail-lot ticket is about ₹{minimum_ticket:,}. "
                    f"The heuristic indicates a {lock_months}-month promoter "
                    "lock-in; verify actual categories and periods in the RHP."
                ),
            )
        )

    return items
