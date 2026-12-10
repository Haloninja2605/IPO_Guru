import pytest
import pymupdf as fitz

from app.services.pdf_parser import parse_rhp_pdf


def test_parser_extracts_sections_with_one_based_page_numbers(tmp_path):
    pdf_path = tmp_path / "sample-rhp.pdf"
    with fitz.open() as document:
        for text in ("Cover page", "RISK FACTORS", "Objects of the Issue"):
            page = document.new_page()
            page.insert_text((72, 72), text)
        document.save(pdf_path)

    parsed = parse_rhp_pdf(pdf_path, max_pages_per_section=1)

    assert parsed["total_pages"] == 3
    assert parsed["section_index"]["risk_factors"] == 2
    assert parsed["section_index"]["objects_of_issue"] == 3
    assert parsed["sections"]["risk_factors"]["pages"] == [
        {"page": 2, "text": "RISK FACTORS\n"}
    ]
    assert parsed["financial_tables_count"] == 0


def test_parser_rejects_non_positive_section_window(tmp_path):
    pdf_path = tmp_path / "sample-rhp.pdf"
    with fitz.open() as document:
        document.new_page()
        document.save(pdf_path)

    with pytest.raises(ValueError, match="at least 1"):
        parse_rhp_pdf(pdf_path, max_pages_per_section=0)
