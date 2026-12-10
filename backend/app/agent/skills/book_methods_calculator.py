from app.agent.schemas import BookMethodsResult, ExtractedRHPData


def run_skill_book_methods_calculator(data: ExtractedRHPData) -> BookMethodsResult:
    """Calculate issue sizing, pro forma leverage, cash conversion, and valuation."""
    offer = data.offer
    cap = offer.price_cap

    fresh_issue_cr = round(offer.fresh_issue_shares * cap / 1e7, 2)
    ofs_cr = round(offer.ofs_shares * cap / 1e7, 2)
    total_issue_size_cr = round(fresh_issue_cr + ofs_cr, 2)
    fresh_pct = (
        round(fresh_issue_cr / total_issue_size_cr * 100, 2)
        if total_issue_size_cr
        else 0.0
    )
    ofs_pct = (
        round(ofs_cr / total_issue_size_cr * 100, 2)
        if total_issue_size_cr
        else 0.0
    )

    post_issue_shares = offer.pre_issue_shares + offer.fresh_issue_shares
    post_issue_mcap_cr = round(post_issue_shares * cap / 1e7, 2)
    full_fys = [period for period in data.financials if period.months == 12]
    stubs = [period for period in data.financials if period.months < 12]
    if not full_fys:
        raise ValueError("At least one full-year financial period is required.")
    latest_fy = full_fys[-1]
    latest_snapshot = stubs[-1] if stubs else latest_fy

    estimated_expenses = (
        offer.estimated_issue_expenses_cr
        if offer.estimated_issue_expenses_cr > 0
        else round(fresh_issue_cr * (0.09 if offer.segment == "SME" else 0.07), 2)
    )
    net_fresh_equity_cr = max(0.0, round(fresh_issue_cr - estimated_expenses, 2))
    pre_nw = latest_snapshot.net_worth_cr
    post_nw = round(pre_nw + net_fresh_equity_cr, 2)
    pre_debt = latest_snapshot.total_debt_cr
    post_debt = max(
        0.0,
        round(
            pre_debt
            - offer.objects_debt_repayment_cr
            + offer.new_sanctioned_project_debt_cr,
            2,
        ),
    )
    pre_de = round(pre_debt / pre_nw, 2) if pre_nw > 0 else 99.0
    post_de = round(post_debt / post_nw, 2) if post_nw > 0 else 99.0
    interest_savings_cr = round(
        min(pre_debt, offer.objects_debt_repayment_cr) * 0.10, 2
    )

    if offer.new_sanctioned_project_debt_cr > 0:
        new_fixed_charges = round(
            offer.new_sanctioned_project_debt_cr * 0.10
            + offer.objects_capex_cr * 0.07,
            2,
        )
        if (
            new_fixed_charges > latest_fy.ebitda_cr
            or new_fixed_charges > latest_fy.pat_cr
        ):
            stress_status = "FAIL"
            if new_fixed_charges > latest_fy.ebitda_cr:
                stress_note = (
                    f"New annual interest and depreciation (~₹{new_fixed_charges} Cr) "
                    f"exceeds {latest_fy.period_label} EBITDA "
                    f"(₹{latest_fy.ebitda_cr} Cr)."
                )
            else:
                stress_note = (
                    f"New annual interest and depreciation (~₹{new_fixed_charges} Cr) "
                    f"exceeds {latest_fy.period_label} PAT "
                    f"(₹{latest_fy.pat_cr} Cr), leaving limited earnings cover."
                )
        else:
            stress_status = "WARN"
            stress_pct = round(
                new_fixed_charges / max(latest_fy.ebitda_cr, 0.01) * 100, 1
            )
            stress_note = (
                f"New fixed charges (~₹{new_fixed_charges} Cr) consume "
                f"{stress_pct}% of current EBITDA."
            )
    elif offer.objects_debt_repayment_cr > 0:
        stress_status = "PASS"
        stress_note = (
            f"Deleveraging IPO: ₹{offer.objects_debt_repayment_cr} Cr debt cut "
            f"lowers D/E from {pre_de}x to {post_de}x and unlocks "
            f"~₹{interest_savings_cr} Cr/yr pre-tax interest savings."
        )
    else:
        stress_status = "PASS"
        stress_note = (
            "No new project debt is disclosed; verify actual funding and "
            "execution costs against offer disclosures."
        )

    recent_3_fys = full_fys[-3:]
    cumulative_pat = round(sum(period.pat_cr for period in recent_3_fys), 2)
    cumulative_cfo = round(sum(period.cfo_cr for period in recent_3_fys), 2)
    cfo_pat_pct = (
        round(cumulative_cfo / cumulative_pat * 100, 1)
        if cumulative_pat > 0
        else 0.0
    )
    cash_status = "PASS" if cfo_pat_pct >= 75.0 else "FLAG"
    normalized_pat = round(
        max(0.01, latest_fy.pat_cr - latest_fy.non_operating_other_income_cr * 0.75),
        2,
    )

    annualized_stub_pat = None
    seasonality_warning = None
    if stubs:
        stub = stubs[-1]
        annualized_stub_pat = round(stub.pat_cr * 12.0 / stub.months, 2)
        if stub.is_peak_season_stub:
            seasonality_warning = (
                f"{stub.period_label} ({stub.months}M) is identified as a peak-season "
                f"stub; annualized PAT (₹{annualized_stub_pat} Cr) may overstate "
                "sustainable full-year earnings."
            )
        elif annualized_stub_pat < latest_fy.pat_cr * 0.85:
            seasonality_warning = (
                f"{stub.period_label} annualized PAT (₹{annualized_stub_pat} Cr) "
                f"trails {latest_fy.period_label} PAT (₹{latest_fy.pat_cr} Cr), "
                "which may indicate margin compression."
            )

    unrounded_diluted_eps = latest_fy.pat_cr * 1e7 / post_issue_shares
    diluted_eps = round(unrounded_diluted_eps, 2)
    headline_pe = (
        round(cap / unrounded_diluted_eps, 2)
        if unrounded_diluted_eps > 0
        else 999.0
    )
    normalized_eps = normalized_pat * 1e7 / post_issue_shares
    normalized_pe = round(cap / normalized_eps, 2) if normalized_eps > 0 else 999.0
    post_pb = round(post_issue_mcap_cr / post_nw, 2) if post_nw > 0 else 99.0
    valid_peer_pes = [
        peer.pe_ratio
        for peer in data.peers
        if peer.pe_ratio is not None and peer.pe_ratio > 0
    ]
    peer_avg_pe = (
        round(sum(valid_peer_pes) / len(valid_peer_pes), 2)
        if valid_peer_pes
        else None
    )
    implied_discount = (
        round((peer_avg_pe - normalized_pe) / peer_avg_pe * 100, 1)
        if peer_avg_pe is not None
        else None
    )

    return BookMethodsResult(
        total_issue_size_cr=total_issue_size_cr,
        fresh_issue_cr=fresh_issue_cr,
        ofs_cr=ofs_cr,
        fresh_issue_pct=fresh_pct,
        ofs_pct=ofs_pct,
        post_issue_shares=post_issue_shares,
        post_issue_market_cap_cr=post_issue_mcap_cr,
        pre_ipo_net_worth_cr=pre_nw,
        post_ipo_net_worth_cr=post_nw,
        pre_ipo_debt_cr=pre_debt,
        post_ipo_debt_cr=post_debt,
        pre_ipo_de_ratio=pre_de,
        post_ipo_de_ratio=post_de,
        annual_interest_savings_cr=interest_savings_cr,
        capex_stress_test_status=stress_status,
        capex_stress_test_note=stress_note,
        cumulative_3yr_pat_cr=cumulative_pat,
        cumulative_3yr_cfo_cr=cumulative_cfo,
        cfo_to_pat_3yr_pct=cfo_pat_pct,
        cash_conversion_status=cash_status,
        latest_fy_pat_cr=latest_fy.pat_cr,
        normalized_fy_pat_cr=normalized_pat,
        stub_annualized_pat_cr=annualized_stub_pat,
        seasonality_warning=seasonality_warning,
        post_issue_diluted_eps=diluted_eps,
        headline_post_issue_pe=headline_pe,
        normalized_post_issue_pe=normalized_pe,
        post_issue_pb=post_pb,
        peer_avg_pe=peer_avg_pe,
        implied_pe_discount_pct=implied_discount,
    )
