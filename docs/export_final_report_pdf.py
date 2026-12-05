"""Export all Case Study 2 Markdown deliverables to formal university-grade PDFs."""

from __future__ import annotations

import re
from pathlib import Path
from fpdf import FPDF
from fpdf.fonts import FontFace

ROOT = Path(__file__).resolve().parent.parent

STUDENT_NAME = "Ankitraj Jha"
ROLL_NO = "150096725050"
INSTITUTION = "ITM SKILLS UNIVERSITY - SCHOOL OF FUTURE TECH"
PROGRAM = "B.Tech CSE (2025-2029) | Semester II | AI and Prompt Engineering"

DOC_TARGETS = [
    (
        ROOT / "prompts" / "prompt_engineering_comparison.md",
        ROOT / "submission" / "01_Three_Prompts_and_Comparison_Report.pdf",
        "Three Prompts and Output Comparison Report",
    ),
    (
        ROOT / "README.md",
        ROOT / "submission" / "02_Generated_User_Guide_and_Technical_Doc.pdf",
        "User Guide and Technical Documentation",
    ),
    (
        ROOT / "tests" / "test_cases_and_validation.md",
        ROOT / "submission" / "03_Five_Test_Cases_and_Verification_Report.pdf",
        "Five Test Cases and Verification Report",
    ),
    (
        ROOT / "docs" / "CASE_STUDY_2_FINAL_REPORT.md",
        ROOT / "submission" / "05_Case_Study_2_Final_Report.pdf",
        "Case Study 2: Final Project Report",
    ),
]


def clean_text(text: str) -> str:
    text = text.replace("₹", "Rs. ").replace("—", "-").replace("–", "-").replace("->", "to")
    text = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`(.*?)`", r"\1", text)
    return text.encode("latin-1", "replace").decode("latin-1")


class AcademicPDF(FPDF):
    def __init__(self, doc_title: str) -> None:
        super().__init__()
        self.doc_title = doc_title
        self.set_margins(20, 20, 20)

    def header(self) -> None:
        if self.page_no() > 1:
            self.set_font("Helvetica", "", 8.5)
            self.set_text_color(100, 116, 139)
            self.cell(0, 5, clean_text(f"{STUDENT_NAME}  |  Roll No: {ROLL_NO}"), align="L")
            self.set_x(self.l_margin)
            self.cell(0, 5, clean_text(self.doc_title), align="R", new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(203, 213, 225)
            self.set_line_width(0.25)
            self.line(self.l_margin, self.get_y() + 1.5, self.w - self.r_margin, self.get_y() + 1.5)
            self.ln(5)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_draw_color(203, 213, 225)
        self.set_line_width(0.25)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(100, 116, 139)
        self.cell(0, 6, clean_text("AI-Based Personal Finance & Expense Analysis Assistant"), align="L")
        self.set_x(self.l_margin)
        self.cell(0, 6, f"Page {self.page_no()}", align="R")


def _draw_cover_header(pdf: AcademicPDF, doc_title: str) -> None:
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 5, clean_text(INSTITUTION), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(0, 5, clean_text(PROGRAM), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_draw_color(30, 41, 59)
    pdf.set_line_width(0.5)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(5)

    pdf.set_font("Times", "B", 18)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(pdf.epw, 8.5, clean_text(doc_title), align="C")
    pdf.ln(4)

    pdf.set_font("Helvetica", "", 9.5)
    label_style = FontFace(emphasis="BOLD", color=(30, 41, 59), fill_color=(241, 245, 249))
    val_style = FontFace(color=(15, 23, 42), fill_color=(255, 255, 255))
    pdf.set_draw_color(203, 213, 225)
    with pdf.table(
        col_widths=(30, 56, 28, 56),
        borders_layout="ALL",
        line_height=6.2,
        padding=2.5,
    ) as tbl:
        r1 = tbl.row()
        r1.cell("Student Name", style=label_style)
        r1.cell(STUDENT_NAME, style=val_style)
        r1.cell("Roll Number", style=label_style)
        r1.cell(ROLL_NO, style=val_style)

        r2 = tbl.row()
        r2.cell("Case Study", style=label_style)
        r2.cell("Case Study 2 (Personal Finance AI)", style=val_style)
        r2.cell("Submission", style=label_style)
        r2.cell("Academic Year 2025-2026", style=val_style)

    pdf.ln(7)


def _flush_table(pdf: AcademicPDF, rows: list[list[str]]) -> None:
    if not rows:
        return
    num_cols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (num_cols - len(r)) for r in rows]
    header_style = FontFace(emphasis="BOLD", color=(15, 23, 42), fill_color=(241, 245, 249))
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(30, 41, 59)
    pdf.set_draw_color(203, 213, 225)
    with pdf.table(
        headings_style=header_style,
        borders_layout="ALL",
        line_height=5.6,
        padding=2.5,
        repeat_headings=1,
    ) as tbl:
        for r in norm_rows:
            row = tbl.row()
            for cell in r:
                row.cell(clean_text(cell))
    pdf.ln(4)


def markdown_to_pdf(md_path: Path, pdf_path: Path, doc_title: str) -> Path:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    pdf = AcademicPDF(doc_title)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    _draw_cover_header(pdf, doc_title)

    in_code_block = False
    skipped_top_h1 = False
    table_buffer: list[list[str]] = []

    skip_prefixes = (
        "**Student Name:**",
        "**Roll Number:**",
        "**Program:**",
        "**Semester:**",
        "**Course:**",
        "**Institution:**",
        "**Architecture:**",
    )

    for raw in lines:
        line = raw.strip()

        if table_buffer and not line.startswith("|"):
            _flush_table(pdf, table_buffer)
            table_buffer = []

        if line.startswith("```"):
            in_code_block = not in_code_block
            pdf.ln(2)
            continue

        if in_code_block:
            pdf.set_fill_color(248, 250, 252)
            pdf.set_text_color(30, 41, 59)
            pdf.set_font("Courier", "", 8.5)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 4.8, clean_text(raw.rstrip()), fill=True)
            continue

        if not line or line == "---":
            pdf.ln(2)
            continue

        if line.startswith("# ") and not skipped_top_h1:
            skipped_top_h1 = True
            continue

        if any(line.startswith(p) for p in skip_prefixes):
            continue

        if line.startswith("|"):
            stripped = line.replace("|", "").replace(":", "").replace("-", "").strip()
            if stripped == "":
                continue
            table_buffer.append([c.strip() for c in line.strip("|").split("|")])
            continue

        if line.startswith("# "):
            pdf.ln(3)
            pdf.set_font("Times", "B", 14.5)
            pdf.set_text_color(15, 23, 42)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 7.5, clean_text(line[2:]))
            pdf.ln(1.5)
        elif line.startswith("## "):
            pdf.ln(4)
            pdf.set_font("Times", "B", 13)
            pdf.set_text_color(15, 23, 42)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 7, clean_text(line[3:]))
            pdf.set_draw_color(203, 213, 225)
            pdf.set_line_width(0.3)
            y = pdf.get_y()
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.ln(3)
        elif line.startswith("### "):
            pdf.ln(2.5)
            pdf.set_font("Helvetica", "B", 10.5)
            pdf.set_text_color(30, 41, 59)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 6, clean_text(line[4:]))
            pdf.ln(1)
        elif line.startswith("> "):
            pdf.set_fill_color(248, 250, 252)
            pdf.set_font("Helvetica", "I", 9.5)
            pdf.set_text_color(51, 65, 85)
            pdf.set_x(pdf.l_margin + 3)
            pdf.multi_cell(pdf.epw - 3, 5.5, clean_text(line[2:]), fill=True)
            pdf.ln(1.5)
        elif line.startswith("- ") or re.match(r"^\d+\.\s", line):
            bullet_char = chr(149)
            text_out = f"{bullet_char}  {line[2:]}" if line.startswith("- ") else line
            pdf.set_font("Helvetica", "", 10.2)
            pdf.set_text_color(30, 41, 59)
            pdf.set_x(pdf.l_margin + 4)
            pdf.multi_cell(pdf.epw - 4, 5.8, clean_text(text_out))
            pdf.ln(0.8)
        else:
            pdf.set_font("Helvetica", "", 10.2)
            pdf.set_text_color(30, 41, 59)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5.8, clean_text(line))
            pdf.ln(1.5)

    if table_buffer:
        _flush_table(pdf, table_buffer)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(pdf_path))
    return pdf_path


def export_all_pdfs() -> list[Path]:
    generated = []
    for md_path, pdf_path, title in DOC_TARGETS:
        if md_path.exists():
            generated.append(markdown_to_pdf(md_path, pdf_path, title))
    return generated


if __name__ == "__main__":
    for out in export_all_pdfs():
        print(f"Generated: {out}")
