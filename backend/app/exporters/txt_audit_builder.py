import re
from datetime import datetime, timezone
from pathlib import Path

from app.agent.schemas import FullIPOAnalysisReport


def build_txt_audit_report(
    report: FullIPOAnalysisReport, output_dir: str | Path
) -> str:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    offer = report.extracted.offer
    scan = report.company_scan
    book = report.book_methods
    verdict = report.verdict
    trace = report.audit_trace

    safe_slug = re.sub(r"[^A-Za-z0-9]+", "_", offer.company_name).strip("_")
    safe_slug = safe_slug or "IPO"
    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    min_ticket = int(
        offer.lot_size * offer.price_cap * (2 if offer.segment == "SME" else 1)
    )

    financial_lines = [
        (
            f"  - {period.period_label} ({period.months}M): "
            f"Rev=INR {period.revenue_cr} Cr | EBITDA=INR {period.ebitda_cr} Cr | "
            f"PAT=INR {period.pat_cr} Cr | CFO=INR {period.cfo_cr} Cr | "
            f"NW=INR {period.net_worth_cr} Cr | Debt=INR {period.total_debt_cr} Cr"
        )
        for period in report.extracted.financials
    ]
    peer_lines = [
        f"  - {peer.name}: Rev=INR {peer.revenue_cr} Cr | "
        f"P/E={peer.pe_ratio}x | P/B={peer.pb_ratio}x"
        for peer in report.extracted.peers
    ] or ["  - No comparable listed peers disclosed in the supplied RHP data."]
    guardrail_lines = [
        f"  - [{item.status}] {item.title} ({item.sebi_provision}): "
        f"{item.plain_english_explanation}"
        for item in report.sebi_guardrails
    ] or ["  - No guardrail items were produced."]

    content = f"""================================================================================
IPO ANALYSING AGENT — STRUCTURED PRE-IPO AUDIT REPORT (RUBRIC {trace.rubric_version})
================================================================================

[METADATA]
Company_Name        : {offer.company_name}
CIN                 : {offer.cin}
Segment             : {offer.segment}
Price_Band_INR      : {offer.price_floor} - {offer.price_cap} (Face Value: INR {offer.face_value})
Lot_Size            : {offer.lot_size} shares (Indicative Ticket: INR {min_ticket:,})
Issue_Size_Cr       : INR {book.total_issue_size_cr} Cr (Fresh: {book.fresh_issue_pct}% | OFS: {book.ofs_pct}%)
Blind_Mode_Run_UTC  : {trace.run_timestamp_utc}

[STAGE_1_COMPANY_AND_EXTERNAL]
Business_Model      : {scan.business_model_summary}
Capacity_Util       : {scan.capacity_utilization_summary}
Concentration       : Top-10 Customers={scan.top_10_customers_pct}% | Top-10 Suppliers={scan.top_10_suppliers_pct}% | LongTermContracts={scan.has_long_term_contracts}
Macro_Tailwinds     : {"; ".join(scan.macro_tailwinds) or "None cited"}
Sanctions_Tariffs   : {"; ".join(scan.sanctions_and_tariff_risks) or "None cited"}
Governance_Flags    : {"; ".join(scan.regulatory_and_governance_flags) or "None cited"}
Note                : Risk profile is based on supplied RHP excerpts; no live sanctions screening was performed.

[STAGE_2_BOOK_METHODS]
Pro_Forma_BS_Cr     : Pre_Equity=INR {book.pre_ipo_net_worth_cr} Cr -> Post_Equity=INR {book.post_ipo_net_worth_cr} Cr | Pre_Debt=INR {book.pre_ipo_debt_cr} Cr -> Post_Debt=INR {book.post_ipo_debt_cr} Cr
Pro_Forma_DE_Shift  : {book.pre_ipo_de_ratio}x -> {book.post_ipo_de_ratio}x | Stress_Test={book.capex_stress_test_status} ({book.capex_stress_test_note})
Financials_3Yr_Stub :
{chr(10).join(financial_lines)}
Cash_Conversion_3Yr : Cumulative_CFO=INR {book.cumulative_3yr_cfo_cr} Cr / Cumulative_PAT=INR {book.cumulative_3yr_pat_cr} Cr = {book.cfo_to_pat_3yr_pct}% ({book.cash_conversion_status})
Seasonality_Check   : {book.seasonality_warning or "No stub seasonality distortion flagged."}
Valuation_Diluted   : Post_MCap=INR {book.post_issue_market_cap_cr} Cr | Post_EPS={book.post_issue_diluted_eps} | Headline_PE={book.headline_post_issue_pe}x | Normalized_PE={book.normalized_post_issue_pe}x | Post_PB={book.post_issue_pb}x
Peer_Benchmark      : Avg_Peer_PE={book.peer_avg_pe}x | Implied_Discount={book.implied_pe_discount_pct}%
{chr(10).join(peer_lines)}

[STAGE_3_SEBI_GUARDRAILS]
{chr(10).join(guardrail_lines)}
Note                : Automated summaries are not legal advice; verify current regulations and offer documents.

[STAGE_4_VERDICT_CARD]
Headline            : {verdict.empowering_headline}
Short_Term_Verdict  : {verdict.short_term_verdict}
Short_Term_Notes    : {verdict.short_term_rationale}
Long_Term_Verdict   : {verdict.long_term_verdict}
Long_Term_Notes     : {verdict.long_term_rationale}
Top_3_Catalysts     :
  1) {verdict.top_3_catalysts[0]}
  2) {verdict.top_3_catalysts[1]}
  3) {verdict.top_3_catalysts[2]}
Top_3_Risks         :
  1) {verdict.top_3_risks[0]}
  2) {verdict.top_3_risks[1]}
  3) {verdict.top_3_risks[2]}
Pre_Open_Triggers   :
{chr(10).join(f"  {index}) {trigger}" for index, trigger in enumerate(verdict.pre_open_triggers, 1))}
Risk_Ownership_Note : "{verdict.risk_ownership_note}"

[RAW_AUDIT_TRACE]
{chr(10).join(f"{key:<20}: {value}" for key, value in trace.formula_derivations.items())}
RHP_Page_Citations  : {trace.page_citations}
Extraction_Conf     : {trace.extraction_confidence}
================================================================================
"""

    for suffix in range(10_000):
        extra = f"_{suffix + 1}" if suffix else ""
        path = destination / f"{safe_slug}_IPO_Audit_{date_tag}{extra}.txt"
        try:
            with path.open("x", encoding="utf-8", newline="\n") as audit_file:
                audit_file.write(content)
            return str(path)
        except FileExistsError:
            continue
    raise FileExistsError("Could not allocate a unique audit report filename.")
