from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from app.agent.schemas import AuditTrace, FullIPOAnalysisReport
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


def run_ipo_agent_pipeline(
    parsed_rhp: dict[str, Any],
    user_meta: dict[str, Any],
    on_step: Callable[[int], None] | None = None,
) -> FullIPOAnalysisReport:
    """Run the five skills in order, reporting zero-based step indexes."""
    if on_step:
        on_step(0)
    extracted = run_skill_rhp_extractor(parsed_rhp, user_meta)

    if on_step:
        on_step(1)
    company_scan = run_skill_company_and_sanctions_scan(extracted, parsed_rhp)

    if on_step:
        on_step(2)
    book_methods = run_skill_book_methods_calculator(extracted)

    if on_step:
        on_step(3)
    sebi_guardrails = run_skill_sebi_guardrails_auditor(extracted, book_methods)

    if on_step:
        on_step(4)
    verdict = run_skill_verdict_and_audit_writer(
        extracted, company_scan, book_methods
    )

    audit_trace = AuditTrace(
        run_timestamp_utc=datetime.now(timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        ),
        formula_derivations={
            "Post_Issue_Shares": (
                f"{extracted.offer.pre_issue_shares:,} + "
                f"{extracted.offer.fresh_issue_shares:,} = "
                f"{book_methods.post_issue_shares:,}"
            ),
            "Post_Issue_MCap_Cr": (
                f"{book_methods.post_issue_shares:,} * INR "
                f"{extracted.offer.price_cap} / 1e7 = INR "
                f"{book_methods.post_issue_market_cap_cr} Cr"
            ),
            "Pro_Forma_DE": (
                f"Pre ({book_methods.pre_ipo_debt_cr}/"
                f"{book_methods.pre_ipo_net_worth_cr}="
                f"{book_methods.pre_ipo_de_ratio}x) -> Post "
                f"({book_methods.post_ipo_debt_cr}/"
                f"{book_methods.post_ipo_net_worth_cr}="
                f"{book_methods.post_ipo_de_ratio}x)"
            ),
            "CFO_to_PAT_3Yr": (
                f"INR {book_methods.cumulative_3yr_cfo_cr} Cr / INR "
                f"{book_methods.cumulative_3yr_pat_cr} Cr = "
                f"{book_methods.cfo_to_pat_3yr_pct}%"
            ),
            "Normalized_PE": (
                f"INR {extracted.offer.price_cap} / (INR "
                f"{book_methods.normalized_fy_pat_cr} Cr / "
                f"{book_methods.post_issue_shares:,}) = "
                f"{book_methods.normalized_post_issue_pe}x"
            ),
        },
        page_citations=extracted.offer.page_citations,
        extraction_confidence=extracted.confidence_scores,
    )
    return FullIPOAnalysisReport(
        extracted=extracted,
        company_scan=company_scan,
        book_methods=book_methods,
        sebi_guardrails=sebi_guardrails,
        verdict=verdict,
        audit_trace=audit_trace,
    )
