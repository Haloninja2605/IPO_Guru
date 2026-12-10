import re
from pathlib import Path
from typing import Any

import pymupdf as fitz
import pdfplumber

TARGET_SECTIONS = {
    "risk_factors": (
        r"\bsection\s+ii\s*[-–—]?\s*risk\s+factors\b",
        r"^risk\s+factors$",
    ),
    "objects_of_issue": (r"\bobjects\s+of\s+the\s+(issue|offer)\b",),
    "basis_for_price": (r"\bbasis\s+for\s+(the\s+)?(issue|offer)\s+price\b",),
    "restated_financials": (
        r"\bsummary\s+of\s+(restated\s+)?(consolidated\s+)?financial",
        r"\brestated\s+(consolidated\s+)?financial\s+(information|statements)",
    ),
    "related_party": (r"\bsummary\s+of\s+related\s+party\s+transactions\b",),
    "capital_structure": (r"^capital\s+structure$",),
    "offer_summary": (
        r"\bthe\s+issue\b",
        r"\bthe\s+offer\b",
        r"\bdetails\s+of\s+the\s+(issue|offer)\b",
    ),
}


def _match_section(line: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", line.strip().lower())
    for key, patterns in TARGET_SECTIONS.items():
        if any(re.search(pattern, cleaned) for pattern in patterns):
            return key
    return None


def parse_rhp_pdf(
    file_path: str | Path, max_pages_per_section: int = 8
) -> dict[str, Any]:
    if max_pages_per_section < 1:
        raise ValueError("max_pages_per_section must be at least 1.")

    with fitz.open(file_path) as document:
        total_pages = document.page_count
        cover_text = "\n".join(
            document[index].get_text("text")
            for index in range(min(3, total_pages))
        )

        section_starts: dict[str, int] = {}
        for _level, title, page_number in document.get_toc():
            section = _match_section(title)
            if (
                section
                and section not in section_starts
                and 1 <= page_number <= total_pages
            ):
                section_starts[section] = page_number

        if len(section_starts) < len(TARGET_SECTIONS):
            for page_index in range(min(total_pages, 180)):
                lines = document[page_index].get_text("text").splitlines()[:12]
                for line in lines:
                    section = _match_section(line)
                    if section and section not in section_starts:
                        section_starts[section] = page_index + 1

        sections: dict[str, dict[str, Any]] = {}
        for section, start_page in section_starts.items():
            end_page = min(
                total_pages, start_page + max_pages_per_section - 1
            )
            sections[section] = {
                "start_page": start_page,
                "end_page": end_page,
                "pages": [
                    {
                        "page": page_index + 1,
                        "text": document[page_index].get_text("text")[:6000],
                    }
                    for page_index in range(start_page - 1, end_page)
                ],
            }

    table_target_pages: set[int] = set()
    for section in ("restated_financials", "objects_of_issue", "basis_for_price"):
        start_page = section_starts.get(section)
        if start_page is not None:
            table_target_pages.update(
                range(start_page, min(total_pages, start_page + 5) + 1)
            )

    financial_tables: list[dict[str, Any]] = []
    if table_target_pages:
        with pdfplumber.open(file_path) as pdf:
            for page_number in sorted(table_target_pages):
                if page_number > len(pdf.pages):
                    continue
                tables = pdf.pages[page_number - 1].extract_tables() or []
                for table_index, table in enumerate(tables):
                    rows = [
                        [cell.strip() if cell else "" for cell in row]
                        for row in table
                        if row and any(cell for cell in row)
                    ]
                    if len(rows) >= 2:
                        financial_tables.append(
                            {
                                "page": page_number,
                                "table_index": table_index,
                                "rows": rows[:40],
                            }
                        )

    return {
        "total_pages": total_pages,
        "cover_excerpt": cover_text[:4000],
        "section_index": section_starts,
        "sections": sections,
        "financial_tables_count": len(financial_tables),
        "financial_tables": financial_tables[:25],
    }
