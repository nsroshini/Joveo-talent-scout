"""Brief Markdown -> PDF, for sending to clients.

Works from the same Markdown the app offers for download, so the PDF never shows a number the
Markdown does not. Uses fpdf2's built-in Helvetica, which covers Latin-1 only: other characters
are transliterated (e.g. an en dash becomes "-", "ã" stays, emoji badges become words).
"""

from __future__ import annotations

import re
import unicodedata

from fpdf import FPDF
from fpdf.fonts import FontFace

_REPLACE = {
    "–": "-", "—": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...", "·": "-", "•": "-",
    "🟢": "", "🟡": "", "🟠": "", "🔴": "", "⚪": "", "≤": "<=", "≥": ">=", "→": "->",
}
INDIGO = (67, 56, 202)
NAVY = (27, 27, 63)


def _latin1(text: str) -> str:
    for a, b in _REPLACE.items():
        text = text.replace(a, b)
    out = []
    for ch in text:
        try:
            ch.encode("latin-1")
            out.append(ch)
        except UnicodeEncodeError:
            out.append(unicodedata.normalize("NFKD", ch).encode("latin-1", "ignore").decode("latin-1"))
    return "".join(out).strip()


def _cells(line: str) -> list[str]:
    return [_latin1(c.strip()).replace("**", "") for c in line.strip().strip("|").split("|")]


def to_pdf(markdown: str) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(16, 16, 16)
    pdf.add_page()
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):                      # a Markdown table: collect it whole
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.fullmatch(r"\|[\s\-|:]+\|?", lines[i].strip()):
                    rows.append(_cells(lines[i]))
                i += 1
            pdf.set_font("Helvetica", size=8.5)
            pdf.set_text_color(*NAVY)
            widths = (8, 120, 26, 24) if len(rows[0]) == 4 else None
            with pdf.table(col_widths=widths, line_height=4.6, padding=1.5,
                           headings_style=FontFace(emphasis="BOLD", fill_color=(236, 236, 248))) as table:
                for r in rows:
                    table.row(r)
            pdf.ln(3)
            continue
        text = _latin1(line)
        if line.startswith("# "):
            pdf.set_font("Helvetica", "B", 16)
            pdf.set_text_color(*INDIGO)
            pdf.multi_cell(0, 8, text[2:], new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 12.5)
            pdf.set_text_color(*INDIGO)
            pdf.multi_cell(0, 7, text[3:], new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        elif text:
            indent = len(line) - len(line.lstrip(" "))
            bullet = line.lstrip().startswith("- ")
            body = text[2:] if bullet else text
            pdf.set_font("Helvetica", size=9.5)
            pdf.set_text_color(*NAVY)
            pdf.set_x(pdf.l_margin + (4 + indent * 2 if bullet else 0))
            pdf.multi_cell(0, 5, ("- " if bullet else "") + body, markdown=True, new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.ln(2)
        i += 1
    return bytes(pdf.output())
