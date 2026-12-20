"""Markdown and PDF report export utilities."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from fpdf import FPDF


def make_safe_filename(topic: str, extension: str) -> str:
    """Create a timestamped, filesystem-safe filename for a report."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", topic.lower()).strip("_")[:45] or "research_report"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{timestamp}_{slug}.{extension.lstrip('.')}"


def save_markdown_report(report_markdown: str, topic: str, reports_dir: Path) -> Path:
    """Save the Markdown report to disk and return the file path."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / make_safe_filename(topic, "md")
    path.write_text(report_markdown, encoding="utf-8")
    return path


def generate_pdf_bytes(report_markdown: str) -> bytes:
    """Render a Markdown research report into clean PDF bytes using fpdf2."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    font_family = _configure_pdf_font(pdf)

    for raw_line in report_markdown.splitlines():
        line = raw_line.strip()
        if not line:
            pdf.ln(3)
            continue

        pdf.set_x(pdf.l_margin)
        if line.startswith("# "):
            text = _clean_inline_markdown(line[2:].strip(), unicode_ok=(font_family != "Helvetica"))
            pdf.set_font(font_family, "B", 16)
            pdf.multi_cell(pdf.epw, 8, text)
            pdf.ln(3)
        elif line.startswith("## "):
            text = _clean_inline_markdown(line[3:].strip(), unicode_ok=(font_family != "Helvetica"))
            pdf.ln(2)
            pdf.set_font(font_family, "B", 13)
            pdf.multi_cell(pdf.epw, 7, text)
            pdf.ln(1)
        elif line.startswith("### "):
            text = _clean_inline_markdown(line[4:].strip(), unicode_ok=(font_family != "Helvetica"))
            pdf.set_font(font_family, "B", 11)
            pdf.multi_cell(pdf.epw, 6, text)
        elif line.startswith(("- ", "* ")):
            text = _clean_inline_markdown(line[2:].strip(), unicode_ok=(font_family != "Helvetica"))
            pdf.set_font(font_family, "", 10)
            pdf.multi_cell(pdf.epw, 5.5, f"  - {text}")
        else:
            text = _clean_inline_markdown(line, unicode_ok=(font_family != "Helvetica"))
            pdf.set_font(font_family, "", 10)
            pdf.multi_cell(pdf.epw, 5.5, text)

    return bytes(pdf.output())


def save_pdf_report(report_markdown: str, topic: str, reports_dir: Path) -> Path:
    """Save the PDF report to disk and return the file path."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / make_safe_filename(topic, "pdf")
    path.write_bytes(generate_pdf_bytes(report_markdown))
    return path


def _configure_pdf_font(pdf: FPDF) -> str:
    """Use Arial Unicode TTF on Windows if available, else fall back to Helvetica."""
    arial_regular = Path(r"C:\Windows\Fonts\arial.ttf")
    arial_bold = Path(r"C:\Windows\Fonts\arialbd.ttf")
    if arial_regular.exists() and arial_bold.exists():
        try:
            pdf.add_font("ArialUnicode", "", str(arial_regular))
            pdf.add_font("ArialUnicode", "B", str(arial_bold))
            return "ArialUnicode"
        except Exception:
            pass
    return "Helvetica"


def _clean_inline_markdown(text: str, unicode_ok: bool) -> str:
    """Convert Markdown links/bold/code into clean plain text for PDF rendering."""
    # [Label](URL) -> Label (URL)
    cleaned = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    # Remove bold/italic/backtick markers
    cleaned = cleaned.replace("**", "").replace("__", "").replace("`", "")
    if not unicode_ok:
        replacements = {
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\u2013": "-",
            "\u2014": "--",
            "\u2022": "-",
            "\u2026": "...",
        }
        for src, dst in replacements.items():
            cleaned = cleaned.replace(src, dst)
        cleaned = cleaned.encode("latin-1", errors="replace").decode("latin-1")
    return cleaned
