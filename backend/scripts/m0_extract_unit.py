"""M0 throwaway: extract one TR unit's elements and performance criteria with pdfplumber.

Usage (from backend/):  uv run python scripts/m0_extract_unit.py <pdf> <page_number>

Prints JSON to stdout. Deterministic, no LLM.
"""

import json
import re
import sys

import pdfplumber

ELEMENT_START = re.compile(r"^(\d+)\.\s+(.*)$")
CRITERION_START = re.compile(r"^(\d+\.\d+)\.?\s+(.*)$")


def join_lines(lines: list[str]) -> str:
    """Join wrapped lines of one cell into a single line of text."""
    return " ".join(part.strip() for part in lines if part.strip())


def split_elements(element_cell: str) -> list[dict]:
    """One element cell becomes {number, title}. Titles wrap onto a second line."""
    lines = element_cell.split("\n")
    elements = []
    for line in lines:
        match = ELEMENT_START.match(line.strip())
        if match:
            elements.append({"number": int(match.group(1)), "title_lines": [match.group(2)]})
        elif elements:
            elements[-1]["title_lines"].append(line)
    return [
        {"number": e["number"], "title": join_lines(e["title_lines"])} for e in elements
    ]


def split_criteria(criteria_cell: str) -> list[dict]:
    """One criteria cell becomes [{number, text}]. Each criterion may wrap over several lines."""
    criteria: list[dict] = []
    for line in criteria_cell.split("\n"):
        if line.startswith("Italicized terms"):
            continue
        match = CRITERION_START.match(line.strip())
        if match:
            criteria.append({"number": match.group(1), "text_lines": [match.group(2)]})
        elif criteria:
            criteria[-1]["text_lines"].append(line)
    return [{"number": c["number"], "text": join_lines(c["text_lines"])} for c in criteria]


def extract(pdf_path: str, page_number: int) -> dict:
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number - 1]
        tables = page.extract_tables()

    if not tables:
        raise SystemExit(f"No table found on page {page_number}")

    rows = tables[0]
    body = [row for row in rows if row[0] != "ELEMENT"]  # skip the header row
    elements = []
    for element_cell, criteria_cell in body:
        if not element_cell:
            continue
        element = split_elements(element_cell)[0]
        element["performance_criteria"] = split_criteria(criteria_cell)
        elements.append(element)

    return {"page": page_number, "elements": elements}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(extract(sys.argv[1], int(sys.argv[2])), indent=2, ensure_ascii=False))
