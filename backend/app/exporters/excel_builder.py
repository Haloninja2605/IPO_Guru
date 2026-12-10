import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.agent.schemas import FullIPOAnalysisReport

NAVY_FILL = PatternFill("solid", fgColor="1E3A5F")
SUBHEADER_FILL = PatternFill("solid", fgColor="E2E8F0")
PASS_FILL = PatternFill("solid", fgColor="DCFCE7")
WARN_FILL = PatternFill("solid", fgColor="FEF9C3")
FAIL_FILL = PatternFill("solid", fgColor="FEE2E2")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="1E3A5F")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=10, color="1E293B")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _style_header_row(ws, row_idx: int, col_count: int) -> None:
    for col in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = NAVY_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def _autofit_columns(ws, max_width: int = 52) -> None:
    for column in ws.columns:
        col_letter = get_column_letter(column[0].column)
        longest = 12
        for cell in column:
            value = str(cell.value or "")
            if not value.startswith("="):
                longest = max(longest, min(len(value) + 3, max_width))
        ws.column_dimensions[col_letter].width = longest


def _status_fill(status: str) -> PatternFill:
    if status in {
        "PASS",
        "INVEST",
        "STRONG APPLY (High-Conviction Listing Pop)",
    }:
        return PASS_FILL
    if status in {"FAIL", "AVOID", "SKIP", "FLAG"}:
        return FAIL_FILL
    return WARN_FILL


def _safe_company_slug(company_name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", company_name).strip("_") or "IPO"


def _set_title(ws, title: str, subtitle: str | None = None) -> None:
    ws["A1"] = title
    ws["A1"].font = TITLE_FONT
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws.sheet_view.showGridLines = False


def build_excel_report(report: FullIPOAnalysisReport, output_dir: str | Path) -> str:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    offer = report.extracted.offer
    book = report.book_methods
    verdict = report.verdict
    trace = report.audit_trace

    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    file_name = (
        f"{_safe_company_slug(offer.company_name)}_IPO_Model_"
        f"{date_tag}_{uuid.uuid4().hex[:8]}.xlsx"
    )
    file_path = destination / file_name

    workbook = Workbook()
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    workbook.calculation.calcMode = "auto"

    summary = workbook.active
    summary.title = "Executive_Summary"
    _set_title(
        summary,
        f"{offer.company_name} — Pre-IPO Financial Model & Verdict "
        f"({trace.rubric_version})",
        (
            f"Strict Pre-IPO Blind Mode | Segment: {offer.segment} | "
            f"CIN: {offer.cin} | Run: {trace.run_timestamp_utc}"
        ),
    )
    summary_headers = [
        "Metric / Decision Dimension",
        "Value / Verdict",
        "Key Context & Rationale",
    ]
    for col, value in enumerate(summary_headers, start=1):
        summary.cell(row=4, column=col, value=value)
    _style_header_row(summary, 4, len(summary_headers))

    _write_balance_sheet(workbook, report)
    _, cash_conversion_row = _write_financials_sheet(workbook, report)
    _write_peer_valuation(workbook, report)
    _write_risk_log(workbook, report)

    summary_rows = [
        (
            "Short-Term Verdict (T+3 Listing)",
            verdict.short_term_verdict,
            verdict.short_term_rationale,
        ),
        (
            "Long-Term Verdict (1–5 Year)",
            verdict.long_term_verdict,
            verdict.long_term_rationale,
        ),
        (
            "Price Band (INR)",
            f"{offer.price_floor} - {offer.price_cap}",
            f"Lot Size: {offer.lot_size} shares",
        ),
        (
            "Total Issue Size (₹ Cr)",
            "='Pro_Forma_Balance_Sheet'!B7",
            f"Fresh: {book.fresh_issue_pct}% | OFS: {book.ofs_pct}%",
        ),
        (
            "Post-Issue Market Cap (₹ Cr)",
            "='Pro_Forma_Balance_Sheet'!B17",
            f"Post-Issue Shares: {book.post_issue_shares:,}",
        ),
        (
            "Pro-Forma Post-IPO D/E Ratio",
            "='Pro_Forma_Balance_Sheet'!C14",
            book.capex_stress_test_note,
        ),
        (
            "3-Yr CFO / PAT Conversion (%)",
            f"='Restated_Financials_3Yr'!F{cash_conversion_row}",
            f"Status: {book.cash_conversion_status} (Target >= 75%)",
        ),
        (
            "Normalized Post-Issue P/E (x)",
            "='Peer_Valuation'!C4",
            f"Headline P/E: {book.headline_post_issue_pe}x",
        ),
        (
            "Post-Issue Price / Book (x)",
            "='Pro_Forma_Balance_Sheet'!B18",
            f"Post-IPO Net Worth: ₹{book.post_ipo_net_worth_cr} Cr",
        ),
    ]
    for row_idx, (label, value, note) in enumerate(summary_rows, start=5):
        summary.cell(row=row_idx, column=1, value=label).font = BOLD_FONT
        value_cell = summary.cell(row=row_idx, column=2, value=value)
        value_cell.font = BOLD_FONT
        summary.cell(row=row_idx, column=3, value=note).font = BODY_FONT
        summary.cell(row=row_idx, column=3).alignment = Alignment(wrap_text=True)
        for col in range(1, 4):
            summary.cell(row=row_idx, column=col).border = THIN_BORDER
        if row_idx in (5, 6):
            value_cell.fill = _status_fill(str(value))
        elif row_idx in (8, 9):
            value_cell.number_format = "#,##0.00"
        elif row_idx == 10:
            value_cell.number_format = '0.00"x"'
        elif row_idx == 11:
            value_cell.number_format = "0.0%"
        elif row_idx in (12, 13):
            value_cell.number_format = '0.00"x"'

    catalyst_header_row = 16
    for col, value in enumerate(
        ["Top 3 Profit Catalysts", "Top 3 Deal-Breaker Risks", "Pre-Open Triggers"],
        start=1,
    ):
        summary.cell(row=catalyst_header_row, column=col, value=value)
    _style_header_row(summary, catalyst_header_row, 3)
    for index in range(3):
        row_idx = catalyst_header_row + index + 1
        values = (
            verdict.top_3_catalysts[index]
            if index < len(verdict.top_3_catalysts)
            else "",
            verdict.top_3_risks[index] if index < len(verdict.top_3_risks) else "",
            verdict.pre_open_triggers[index]
            if index < len(verdict.pre_open_triggers)
            else "",
        )
        for col, value in enumerate(values, start=1):
            cell = summary.cell(row=row_idx, column=col, value=value)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = THIN_BORDER

    summary.cell(row=21, column=1, value="SEBI Risk-Ownership Note").font = BOLD_FONT
    summary.merge_cells("B21:C21")
    summary["B21"] = verdict.risk_ownership_note
    summary["B21"].font = Font(name="Calibri", size=10, italic=True, color="334155")
    summary["B21"].alignment = Alignment(wrap_text=True, vertical="top")
    _autofit_columns(summary)

    workbook.save(file_path)
    return str(file_path)


def _write_balance_sheet(workbook: Workbook, report: FullIPOAnalysisReport) -> None:
    offer = report.extracted.offer
    book = report.book_methods
    ws = workbook.create_sheet("Pro_Forma_Balance_Sheet")
    _set_title(ws, "Pro-Forma Projected Balance Sheet & Valuation Inputs (₹ Crore)")
    for col, value in enumerate(["Offer Inputs & Assumptions", "Value", "Notes"], start=1):
        ws.cell(row=3, column=col, value=value)
    _style_header_row(ws, 3, 3)

    expenses = (
        offer.estimated_issue_expenses_cr
        if offer.estimated_issue_expenses_cr > 0
        else round(book.fresh_issue_cr * (0.09 if offer.segment == "SME" else 0.07), 2)
    )
    inputs = [
        ("Cap Price (INR)", offer.price_cap, "Upper end of the price band"),
        (
            "Fresh Issue Proceeds (₹ Cr)",
            book.fresh_issue_cr,
            f"{offer.fresh_issue_shares:,} fresh shares at the cap price",
        ),
        (
            "Offer for Sale (OFS) (₹ Cr)",
            book.ofs_cr,
            f"{offer.ofs_shares:,} OFS shares; proceeds do not enter the company",
        ),
        ("Total Issue Size (₹ Cr)", "=B5+B6", "Fresh issue proceeds plus OFS"),
        ("Estimated Issue Expenses (₹ Cr)", expenses, "Deducted from fresh equity"),
        ("Net Fresh Equity Added (₹ Cr)", "=MAX(0,B5-B8)", "Fresh proceeds less expenses"),
        (
            "IPO Debt Repayment (₹ Cr)",
            offer.objects_debt_repayment_cr,
            "From objects of the issue",
        ),
        (
            "New Sanctioned Project Debt (₹ Cr)",
            offer.new_sanctioned_project_debt_cr,
            "Additional project debt",
        ),
    ]
    for row_idx, (label, value, note) in enumerate(inputs, start=4):
        ws.cell(row=row_idx, column=1, value=label).font = (
            BOLD_FONT if row_idx in (7, 9) else BODY_FONT
        )
        ws.cell(row=row_idx, column=2, value=value).number_format = "#,##0.00"
        ws.cell(row=row_idx, column=3, value=note).font = BODY_FONT
        for col in range(1, 4):
            ws.cell(row=row_idx, column=col).border = THIN_BORDER
            ws.cell(row=row_idx, column=col).alignment = Alignment(
                vertical="top", wrap_text=True
            )

    for col, value in enumerate(
        ["Balance Sheet Comparison (₹ Cr)", "Pre-IPO", "Post-IPO Pro-Forma"],
        start=1,
    ):
        ws.cell(row=13, column=col, value=value)
    _style_header_row(ws, 13, 3)

    rows = [
        ("Debt-to-Equity Ratio (x)", "=IF(B15>0,B16/B15,0)", "=IF(C15>0,C16/C15,0)"),
        ("Total Equity (Net Worth)", book.pre_ipo_net_worth_cr, "=B15+B9"),
        ("Total Borrowings (Debt)", book.pre_ipo_debt_cr, "=MAX(0,B16-B10+B11)"),
        (
            "Post-Issue Market Cap (₹ Cr)",
            f"=({book.post_issue_shares}*B4)/10000000",
            "At cap price",
        ),
        ("Post-Issue Price / Book (x)", "=IF(C15>0,B17/C15,0)", "Pro-forma net worth basis"),
    ]
    for row_idx, values in enumerate(rows, start=14):
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            if col_idx == 1:
                cell.font = BOLD_FONT
            elif row_idx in (14, 18):
                cell.number_format = '0.00"x"'
            elif row_idx in (15, 16, 17):
                cell.number_format = "#,##0.00"

    ws["A20"] = "Latest FY PAT (₹ Cr)"
    ws["B20"] = book.latest_fy_pat_cr
    ws["A21"] = "Normalized FY PAT (₹ Cr)"
    ws["B21"] = book.normalized_fy_pat_cr
    ws["A22"] = "Headline Post-Issue P/E (x)"
    ws["B22"] = "=IF(B20>0,B17/B20,0)"
    ws["A23"] = "Normalized Post-Issue P/E (x)"
    ws["B23"] = "=IF(B21>0,B17/B21,0)"
    for row_idx in range(20, 24):
        ws.cell(row=row_idx, column=1).font = BOLD_FONT
        ws.cell(row=row_idx, column=1).border = THIN_BORDER
        ws.cell(row=row_idx, column=2).border = THIN_BORDER
        ws.cell(row=row_idx, column=2).number_format = (
            '0.00"x"' if row_idx >= 22 else "#,##0.00"
        )

    chart = BarChart()
    chart.type = "col"
    chart.title = "Pre-IPO vs. Post-IPO Pro-Forma Balance Sheet (₹ Cr)"
    chart.y_axis.title = "INR Crore"
    chart.add_data(
        Reference(ws, min_col=2, max_col=3, min_row=15, max_row=16),
        from_rows=False,
        titles_from_data=False,
    )
    chart.set_categories(Reference(ws, min_col=1, min_row=15, max_row=16))
    for series, title in zip(chart.series, ("Pre-IPO", "Post-IPO Pro-Forma")):
        series.tx = SeriesLabel(v=title)
    chart.width = 16
    chart.height = 9
    ws.add_chart(chart, "E3")
    ws.freeze_panes = "A4"
    _autofit_columns(ws)


def _write_financials_sheet(
    workbook: Workbook, report: FullIPOAnalysisReport
) -> tuple[list[int], int]:
    ws = workbook.create_sheet("Restated_Financials_3Yr")
    _set_title(ws, "Restated Financial Statements & Cash Conversion Audit (₹ Crore)")
    headers = [
        "Period",
        "Months",
        "Revenue (₹ Cr)",
        "EBITDA (₹ Cr)",
        "EBITDA Margin",
        "PAT (₹ Cr)",
        "PAT Margin",
        "Operating Cash Flow (₹ Cr)",
        "Net Worth (₹ Cr)",
        "Total Debt (₹ Cr)",
    ]
    for col, value in enumerate(headers, start=1):
        ws.cell(row=3, column=col, value=value)
    _style_header_row(ws, 3, len(headers))

    full_fy_rows = []
    for row_idx, financial in enumerate(report.extracted.financials, start=4):
        values = [
            financial.period_label,
            financial.months,
            financial.revenue_cr,
            financial.ebitda_cr,
            f"=IF(C{row_idx}>0,D{row_idx}/C{row_idx},0)",
            financial.pat_cr,
            f"=IF(C{row_idx}>0,F{row_idx}/C{row_idx},0)",
            financial.cfo_cr,
            financial.net_worth_cr,
            financial.total_debt_cr,
        ]
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            if col_idx in (1, 2):
                cell.font = BOLD_FONT if col_idx == 1 else BODY_FONT
            if col_idx in (3, 4, 6, 8, 9, 10):
                cell.number_format = "#,##0.00"
            elif col_idx in (5, 7):
                cell.number_format = "0.0%"
        if financial.months == 12:
            full_fy_rows.append(row_idx)

    selected_rows = full_fy_rows[-3:]
    if not selected_rows:
        selected_rows = list(
            range(
                max(4, 4 + len(report.extracted.financials) - 3),
                4 + len(report.extracted.financials),
            )
        )
    summary_start = max(10, 4 + len(report.extracted.financials) + 2)
    pat_row = summary_start
    cfo_row = summary_start + 1
    cash_conversion_row = summary_start + 2
    sum_refs_pat = ",".join(f"F{row}" for row in selected_rows) or "F4"
    sum_refs_cfo = ",".join(f"H{row}" for row in selected_rows) or "H4"

    ws.cell(row=pat_row, column=1, value="Available FY PAT (up to 3 years)").font = BOLD_FONT
    ws.cell(row=pat_row, column=6, value=f"=SUM({sum_refs_pat})").number_format = "#,##0.00"
    ws.cell(row=cfo_row, column=1, value="Available FY CFO (up to 3 years)").font = BOLD_FONT
    ws.cell(row=cfo_row, column=6, value=f"=SUM({sum_refs_cfo})").number_format = "#,##0.00"
    ws.cell(row=cash_conversion_row, column=1, value="3-Yr CFO / PAT Cash Conversion %").font = BOLD_FONT
    conversion = ws.cell(
        row=cash_conversion_row,
        column=6,
        value=f"=IF(F{pat_row}>0,F{cfo_row}/F{pat_row},0)",
    )
    conversion.number_format = "0.0%"
    conversion.font = BOLD_FONT
    conversion.fill = _status_fill(report.book_methods.cash_conversion_status)
    for row_idx in (pat_row, cfo_row, cash_conversion_row):
        ws.cell(row=row_idx, column=1).border = THIN_BORDER
        ws.cell(row=row_idx, column=6).border = THIN_BORDER
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:J{3 + len(report.extracted.financials)}"
    _autofit_columns(ws)
    return selected_rows, cash_conversion_row


def _write_peer_valuation(workbook: Workbook, report: FullIPOAnalysisReport) -> None:
    ws = workbook.create_sheet("Peer_Valuation")
    _set_title(ws, "Relative Valuation & Listed Peer Benchmarking")
    headers = [
        "Company",
        "Latest FY Revenue (₹ Cr)",
        "P/E Ratio (x)",
        "P/B Ratio (x)",
        "ROE (%)",
    ]
    for col, value in enumerate(headers, start=1):
        ws.cell(row=3, column=col, value=value)
    _style_header_row(ws, 3, len(headers))

    ws.cell(row=4, column=1, value=f"{report.extracted.offer.company_name} (IPO @ Cap)")
    ws.cell(row=4, column=1).font = BOLD_FONT
    ws.cell(row=4, column=2, value=report.extracted.financials[-1].revenue_cr)
    ws.cell(row=4, column=2).number_format = "#,##0.00"
    ws.cell(row=4, column=3, value="='Pro_Forma_Balance_Sheet'!B23")
    ws.cell(row=4, column=3).number_format = '0.00"x"'
    ws.cell(row=4, column=4, value="='Pro_Forma_Balance_Sheet'!B18")
    ws.cell(row=4, column=4).number_format = '0.00"x"'
    ws.cell(row=4, column=5, value="N/A (Pre-IPO)")
    for col in range(1, 6):
        ws.cell(row=4, column=col).border = THIN_BORDER
        ws.cell(row=4, column=col).fill = SUBHEADER_FILL

    peer_end = 4
    for row_idx, peer in enumerate(report.extracted.peers, start=5):
        values = [
            peer.name,
            peer.revenue_cr,
            peer.pe_ratio,
            peer.pb_ratio,
            peer.roe_pct,
        ]
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            if col_idx == 2:
                cell.number_format = "#,##0.00"
            elif col_idx in (3, 4):
                cell.number_format = '0.00"x"'
            elif col_idx == 5:
                cell.number_format = "0.0"
        peer_end = row_idx

    avg_row = peer_end + 2
    ws.cell(row=avg_row, column=1, value="Listed Peer Average P/E").font = BOLD_FONT
    ws.cell(row=avg_row, column=1).border = THIN_BORDER
    ws.cell(row=avg_row, column=3).border = THIN_BORDER
    if peer_end >= 5:
        ws.cell(row=avg_row, column=3, value=f"=IFERROR(AVERAGE(C5:C{peer_end}),0)")
        ws.cell(row=avg_row, column=3).number_format = '0.00"x"'
        discount_row = avg_row + 1
        ws.cell(
            row=discount_row,
            column=1,
            value="Implied IPO Valuation Discount / (Premium)",
        ).font = BOLD_FONT
        ws.cell(
            row=discount_row,
            column=3,
            value=f"=IF(C{avg_row}>0,(C{avg_row}-C4)/C{avg_row},0)",
        ).number_format = "0.0%"

        chart = BarChart()
        chart.type = "col"
        chart.title = "IPO Normalized P/E vs. Listed Peers (x)"
        chart.y_axis.title = "P/E Multiple (x)"
        chart.add_data(
            Reference(ws, min_col=3, min_row=3, max_row=peer_end),
            titles_from_data=True,
        )
        chart.set_categories(Reference(ws, min_col=1, min_row=4, max_row=peer_end))
        chart.legend = None
        chart.width = 16
        chart.height = 9
        ws.add_chart(chart, "G3")
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:E{max(4, peer_end)}"
    _autofit_columns(ws)


def _write_risk_log(workbook: Workbook, report: FullIPOAnalysisReport) -> None:
    ws = workbook.create_sheet("Risk_&_Governance_Log")
    _set_title(ws, "SEBI ICDR Guardrails, Risk Matrix & RHP Audit Trace")
    headers = [
        "Category / SEBI Rule",
        "Provision / Type",
        "Status",
        "Plain-English Assessment",
    ]
    for col, value in enumerate(headers, start=1):
        ws.cell(row=3, column=col, value=value)
    _style_header_row(ws, 3, len(headers))

    row_cursor = 4
    risk_rows = [
        (item.title, item.sebi_provision, item.status, item.plain_english_explanation)
        for item in report.sebi_guardrails
    ]
    risk_rows.extend(
        (
            "Sanctions / Trade / Forex Risk",
            "External Scan",
            "WARN",
            risk_text,
        )
        for risk_text in report.company_scan.sanctions_and_tariff_risks
    )
    risk_rows.extend(
        (
            "Governance / Compliance Flag",
            "RHP Disclosure",
            "WARN",
            flag,
        )
        for flag in report.company_scan.regulatory_and_governance_flags
    )
    for title, provision, status, explanation in risk_rows:
        values = (title, provision, status, explanation)
        for col_idx, value in enumerate(values, start=1):
            cell = ws.cell(row=row_cursor, column=col_idx, value=value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        ws.cell(row=row_cursor, column=1).font = BOLD_FONT
        ws.cell(row=row_cursor, column=3).font = BOLD_FONT
        ws.cell(row=row_cursor, column=3).fill = _status_fill(status)
        row_cursor += 1

    row_cursor += 1
    ws.cell(row=row_cursor, column=1, value="Audit Formula Derivations")
    ws.cell(row=row_cursor, column=2, value="Derivation")
    _style_header_row(ws, row_cursor, 2)
    for key, value in report.audit_trace.formula_derivations.items():
        row_cursor += 1
        ws.cell(row=row_cursor, column=1, value=key).font = BOLD_FONT
        ws.cell(row=row_cursor, column=2, value=value)
        ws.cell(row=row_cursor, column=1).border = THIN_BORDER
        ws.cell(row=row_cursor, column=2).border = THIN_BORDER

    row_cursor += 2
    ws.cell(row=row_cursor, column=1, value="RHP Page Citations")
    ws.cell(row=row_cursor, column=2, value="Page")
    _style_header_row(ws, row_cursor, 2)
    for section, page in report.audit_trace.page_citations.items():
        row_cursor += 1
        ws.cell(row=row_cursor, column=1, value=section)
        ws.cell(row=row_cursor, column=2, value=page)
        ws.cell(row=row_cursor, column=1).border = THIN_BORDER
        ws.cell(row=row_cursor, column=2).border = THIN_BORDER

    ws.freeze_panes = "A4"
    _autofit_columns(ws)
