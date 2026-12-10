import csv
import io
import json
import re
import uuid
import zipfile
from pathlib import Path
from typing import Any, Mapping

import requests

from app.agent.schemas import FullIPOAnalysisReport

POWER_BI_API = "https://api.powerbi.com/v1.0/myorg"
POWER_BI_SCOPE = "https://analysis.windows.net/powerbi/api/.default"
REQUEST_TIMEOUT = (5, 15)


class PowerBIError(RuntimeError):
    pass


def is_powerbi_configured(config: Mapping[str, Any]) -> bool:
    required = (
        "POWERBI_TENANT_ID",
        "POWERBI_CLIENT_ID",
        "POWERBI_CLIENT_SECRET",
        "POWERBI_WORKSPACE_ID",
        "POWERBI_DATASET_ID",
        "POWERBI_REPORT_ID",
    )
    return all(str(config.get(key, "")).strip() for key in required)


def _safe_company_slug(company_name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", company_name).strip("_") or "IPO"


def _csv_content(headers: list[str], rows: list[list[Any]]) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def _analysis_tables(report: FullIPOAnalysisReport, analysis_id: int) -> dict[str, str]:
    offer = report.extracted.offer
    book = report.book_methods
    scan = report.company_scan
    verdict = report.verdict
    trace = report.audit_trace
    risk_rows = [
        [
            f"{analysis_id}-sebi-{index}",
            analysis_id,
            analysis_id,
            item.title,
            item.sebi_provision,
            item.status,
            item.plain_english_explanation,
        ]
        for index, item in enumerate(report.sebi_guardrails, start=1)
    ]
    risk_rows.extend(
        [
            f"{analysis_id}-scan-{index}",
            analysis_id,
            analysis_id,
            "Sanctions / Trade / Forex Risk",
            "External Scan",
            "WARN",
            risk,
        ]
        for index, risk in enumerate(scan.sanctions_and_tariff_risks, start=1)
    )
    risk_rows.extend(
        [
            f"{analysis_id}-governance-{index}",
            analysis_id,
            analysis_id,
            "Governance / Compliance Flag",
            "RHP Disclosure",
            "WARN",
            flag,
        ]
        for index, flag in enumerate(scan.regulatory_and_governance_flags, start=1)
    )

    tables = {
        "Fact_Analysis.csv": _csv_content(
            [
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
            ],
            [
                [
                    analysis_id,
                    analysis_id,
                    analysis_id,
                    verdict.short_term_verdict,
                    verdict.long_term_verdict,
                    verdict.empowering_headline,
                    book.fresh_issue_cr,
                    book.ofs_cr,
                    book.total_issue_size_cr,
                    book.post_issue_market_cap_cr,
                    book.normalized_post_issue_pe,
                    book.post_issue_pb,
                    book.peer_avg_pe,
                    book.implied_pe_discount_pct,
                    book.cfo_to_pat_3yr_pct,
                    trace.rubric_version,
                ]
            ],
        ),
        "Dim_Company.csv": _csv_content(
            [
                "company_id",
                "company_name",
                "cin",
                "segment",
                "business_model_summary",
                "capacity_utilization_summary",
                "top_10_customers_pct",
                "top_10_suppliers_pct",
            ],
            [
                [
                    analysis_id,
                    offer.company_name,
                    offer.cin,
                    offer.segment,
                    scan.business_model_summary,
                    scan.capacity_utilization_summary,
                    scan.top_10_customers_pct,
                    scan.top_10_suppliers_pct,
                ]
            ],
        ),
        "Dim_Offer.csv": _csv_content(
            [
                "offer_id",
                "company_id",
                "price_floor",
                "price_cap",
                "lot_size",
                "fresh_issue_shares",
                "ofs_shares",
                "fresh_issue_pct",
                "ofs_pct",
                "promoter_pre_holding_pct",
                "promoter_post_holding_pct",
            ],
            [
                [
                    analysis_id,
                    analysis_id,
                    offer.price_floor,
                    offer.price_cap,
                    offer.lot_size,
                    offer.fresh_issue_shares,
                    offer.ofs_shares,
                    book.fresh_issue_pct,
                    book.ofs_pct,
                    offer.promoter_pre_holding_pct,
                    offer.promoter_post_holding_pct,
                ]
            ],
        ),
        "Fact_FinancialPeriod.csv": _csv_content(
            [
                "financial_period_id",
                "analysis_id",
                "company_id",
                "period_label",
                "months",
                "revenue_cr",
                "ebitda_cr",
                "pat_cr",
                "cfo_cr",
                "net_worth_cr",
                "total_debt_cr",
            ],
            [
                [
                    f"{analysis_id}-{index}",
                    analysis_id,
                    analysis_id,
                    item.period_label,
                    item.months,
                    item.revenue_cr,
                    item.ebitda_cr,
                    item.pat_cr,
                    item.cfo_cr,
                    item.net_worth_cr,
                    item.total_debt_cr,
                ]
                for index, item in enumerate(report.extracted.financials, start=1)
            ],
        ),
        "Fact_Peer.csv": _csv_content(
            [
                "peer_id",
                "analysis_id",
                "company_id",
                "peer_name",
                "revenue_cr",
                "pe_ratio",
                "pb_ratio",
                "roe_pct",
            ],
            [
                [
                    f"{analysis_id}-{index}",
                    analysis_id,
                    analysis_id,
                    peer.name,
                    peer.revenue_cr,
                    peer.pe_ratio,
                    peer.pb_ratio,
                    peer.roe_pct,
                ]
                for index, peer in enumerate(report.extracted.peers, start=1)
            ],
        ),
        "Fact_Risk.csv": _csv_content(
            [
                "risk_id",
                "analysis_id",
                "company_id",
                "category",
                "provision",
                "status",
                "assessment",
            ],
            risk_rows,
        ),
    }
    return tables


def build_powerbi_bundle(
    report: FullIPOAnalysisReport, analysis_id: int, output_dir: str | Path
) -> str:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    slug = _safe_company_slug(report.extracted.offer.company_name)
    archive_path = destination / f"{slug}_PowerBI_Kit_{uuid.uuid4().hex[:8]}.zip"
    tables = _analysis_tables(report, analysis_id)
    safe_slug = slug

    power_query = [
        "let",
        r'    ExportFolder = "C:\Path\To\Extracted\PowerBI_Kit",',
        "    LoadCsv = (FileName as text) as table =>",
        "        let",
        (
            '            Source = Csv.Document(File.Contents(ExportFolder & "\\" & FileName), '
            '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),'
        ),
        (
            "            Headers = Table.PromoteHeaders("
            "Source, [PromoteAllScalars=true])"
        ),
        "        in",
        "            Headers,",
    ]
    query_names = []
    for file_name in tables:
        query_name = Path(file_name).stem
        query_names.append(query_name)
        power_query.append(f'    {query_name} = LoadCsv("{file_name}"),')
    power_query.extend(
        [
            "in",
            "    [" + ", ".join(f"{name} = {name}" for name in query_names) + "]",
        ]
    )

    manifest = {
        "version": "1.0",
        "artifacts": {
            "reports": {
                "path": f"{safe_slug}.Report",
            }
        },
        "settings": {"enableAutoRecovery": True},
        "note": "CSV source kit for Power BI Desktop; see README.txt for import steps.",
    }
    readme = (
        f"Power BI CSV star-schema export for {report.extracted.offer.company_name}.\n\n"
        "Import the six CSV files into Power BI Desktop. Relate Dim_Company.company_id "
        "to company_id in each fact table, and Dim_Offer.offer_id to "
        "Fact_Analysis.offer_id. "
        "then paste PowerQuery_LoadAll.m into a Power Query blank query. Update "
        "ExportFolder in the M script to the extracted folder path; the query returns "
        "a record containing the six loaded tables. "
        "The PBIP manifest is a project descriptor; use Power BI Desktop to create "
        "and save a report before opening a full PBIP project.\n"
    )

    with zipfile.ZipFile(
        archive_path, mode="w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for file_name, content in tables.items():
            archive.writestr(file_name, content.encode("utf-8"))
        archive.writestr(
            "PowerQuery_LoadAll.m", "\n".join(power_query).encode("utf-8")
        )
        archive.writestr(
            f"{safe_slug}.pbip",
            json.dumps(manifest, indent=2).encode("utf-8"),
        )
        archive.writestr("README.txt", readme.encode("utf-8"))
    return str(archive_path)


def _request_json(method: str, url: str, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    try:
        response = requests.request(method, url, **kwargs)
        response.raise_for_status()
        payload = response.json() if response.content.strip() else {}
    except requests.exceptions.RequestException as exc:
        status = exc.response.status_code if exc.response is not None else "unavailable"
        raise PowerBIError(f"Power BI request failed (HTTP {status}).") from exc
    except ValueError as exc:
        raise PowerBIError("Power BI returned an invalid response.") from exc
    if not isinstance(payload, dict):
        raise PowerBIError("Power BI returned an invalid response.")
    return payload


def push_analysis_to_powerbi(
    report: FullIPOAnalysisReport,
    analysis_id: int,
    config: Mapping[str, Any],
) -> dict[str, Any]:
    if not is_powerbi_configured(config):
        raise PowerBIError("Power BI service-principal configuration is incomplete.")

    tenant_id = str(config["POWERBI_TENANT_ID"]).strip()
    token_payload = _request_json(
        "POST",
        f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token",
        data={
            "grant_type": "client_credentials",
            "client_id": str(config["POWERBI_CLIENT_ID"]).strip(),
            "client_secret": str(config["POWERBI_CLIENT_SECRET"]),
            "scope": POWER_BI_SCOPE,
        },
    )
    access_token = token_payload.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise PowerBIError("Microsoft Entra ID did not return an access token.")

    workspace_id = str(config["POWERBI_WORKSPACE_ID"]).strip()
    dataset_id = str(config["POWERBI_DATASET_ID"]).strip()
    report_id = str(config["POWERBI_REPORT_ID"]).strip()
    headers = {"Authorization": f"Bearer {access_token}"}
    analysis = {
        "analysis_id": analysis_id,
        "company_id": analysis_id,
        "offer_id": analysis_id,
        "short_term_verdict": report.verdict.short_term_verdict,
        "long_term_verdict": report.verdict.long_term_verdict,
        "headline": report.verdict.empowering_headline,
        "fresh_issue_cr": report.book_methods.fresh_issue_cr,
        "ofs_cr": report.book_methods.ofs_cr,
        "total_issue_size_cr": report.book_methods.total_issue_size_cr,
        "post_issue_market_cap_cr": report.book_methods.post_issue_market_cap_cr,
        "normalized_post_issue_pe": report.book_methods.normalized_post_issue_pe,
        "post_issue_pb": report.book_methods.post_issue_pb,
        "peer_avg_pe": report.book_methods.peer_avg_pe,
        "implied_pe_discount_pct": report.book_methods.implied_pe_discount_pct,
        "cash_conversion_pct": report.book_methods.cfo_to_pat_3yr_pct,
        "rubric_version": report.audit_trace.rubric_version,
    }
    _request_json(
        "POST",
        f"{POWER_BI_API}/groups/{workspace_id}/datasets/{dataset_id}"
        "/tables/Fact_Analysis/rows",
        headers=headers,
        json={"rows": [analysis]},
    )

    report_payload = _request_json(
        "GET",
        f"{POWER_BI_API}/groups/{workspace_id}/reports/{report_id}",
        headers=headers,
    )
    embed_url = report_payload.get("embedUrl")
    if not isinstance(embed_url, str) or not embed_url:
        raise PowerBIError("Power BI did not return a report embed URL.")

    embed_payload = _request_json(
        "POST",
        f"{POWER_BI_API}/groups/{workspace_id}/reports/{report_id}/GenerateToken",
        headers=headers,
        json={"accessLevel": "View"},
    )
    embed_token = embed_payload.get("token")
    if not isinstance(embed_token, str) or not embed_token:
        raise PowerBIError("Power BI did not return an embed token.")

    return {
        "report_id": report_id,
        "embed_url": embed_url,
        "embed_token": embed_token,
        "expiration": embed_payload.get("expiration"),
    }
