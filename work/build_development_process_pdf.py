from __future__ import annotations

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "DEVELOPMENT_PROCESS.md"
OUT = ROOT / "output" / "pdf" / "Nexus_Align_Three_Person_Development_Process_V1.0.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

PAGE_W, PAGE_H = A4
NAVY = HexColor("#0B132B")
INK = HexColor("#172033")
MUTED = HexColor("#667085")
TEAL = HexColor("#157A7B")
TEAL_DARK = HexColor("#0F5F60")
TEAL_PALE = HexColor("#E8F6F5")
BLUE = HexColor("#3A6EA5")
BLUE_PALE = HexColor("#EAF1F8")
ORANGE = HexColor("#F28C28")
ORANGE_PALE = HexColor("#FFF2E3")
GREEN = HexColor("#237A57")
GREEN_PALE = HexColor("#EAF6EF")
PURPLE = HexColor("#6252A3")
PURPLE_PALE = HexColor("#F0EDFA")
RED = HexColor("#B54747")
LINE = HexColor("#D8DEE9")
PAPER = HexColor("#F7F9FC")
WHITE = colors.white


def register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("NexusCN", "/System/Library/Fonts/STHeiti Light.ttc"))
    pdfmetrics.registerFont(TTFont("NexusCN-Bold", "/System/Library/Fonts/STHeiti Medium.ttc"))
    pdfmetrics.registerFontFamily(
        "NexusCN",
        normal="NexusCN",
        bold="NexusCN-Bold",
        italic="NexusCN",
        boldItalic="NexusCN-Bold",
    )


register_fonts()
base = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=base["BodyText"], fontName="NexusCN", fontSize=8.7, leading=14, textColor=INK, wordWrap="CJK", spaceAfter=4)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7.4, leading=11.2, textColor=MUTED)
TINY = ParagraphStyle("tiny", parent=BODY, fontSize=6.5, leading=9.2, textColor=MUTED)
H1 = ParagraphStyle("h1", parent=BODY, fontName="NexusCN-Bold", fontSize=21, leading=27, textColor=NAVY, spaceBefore=3, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=BODY, fontName="NexusCN-Bold", fontSize=13.7, leading=19, textColor=NAVY, spaceBefore=7, spaceAfter=6)
H3 = ParagraphStyle("h3", parent=BODY, fontName="NexusCN-Bold", fontSize=10.8, leading=15, textColor=TEAL_DARK, spaceBefore=5, spaceAfter=4)
H4 = ParagraphStyle("h4", parent=BODY, fontName="NexusCN-Bold", fontSize=9.4, leading=13, textColor=BLUE, spaceBefore=4, spaceAfter=3)
QUOTE = ParagraphStyle("quote", parent=BODY, fontName="NexusCN-Bold", fontSize=9, leading=14, textColor=TEAL_DARK, leftIndent=6 * mm, rightIndent=5 * mm, borderColor=TEAL, borderWidth=0, borderPadding=6, backColor=TEAL_PALE)
# Code blocks contain both identifiers and Chinese workflow labels. The bundled
# Courier font lacks CJK glyphs, so use the registered Chinese font to avoid
# black replacement squares in the exported PDF.
CODE = ParagraphStyle("code", parent=SMALL, fontName="NexusCN", fontSize=6.5, leading=9, textColor=WHITE)
TH = ParagraphStyle("th", parent=TINY, fontName="NexusCN-Bold", fontSize=6.5, leading=9, textColor=WHITE)
TD = ParagraphStyle("td", parent=TINY, fontSize=6.35, leading=9.4, textColor=INK)


def markup(text: str) -> str:
    value = html.escape(text.strip())
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    # Inline code may contain Chinese formulas as well as ASCII identifiers.
    # NexusCN keeps both readable; Courier renders CJK as black squares.
    value = re.sub(r"`([^`]+)`", r'<font name="NexusCN">\1</font>', value)
    return value


def P(text: str, style=BODY) -> Paragraph:
    return Paragraph(markup(text), style)


def bullet(text: str, level: int = 0) -> Paragraph:
    style = ParagraphStyle(
        f"bullet-{level}",
        parent=BODY,
        fontSize=8.25 if level == 0 else 7.8,
        leading=13.1,
        leftIndent=(5 + level * 5) * mm,
        firstLineIndent=-4 * mm,
        bulletIndent=(1 + level * 5) * mm,
        spaceAfter=2,
    )
    return Paragraph(markup(text), style, bulletText="•")


def numbered(text: str, number: str) -> Paragraph:
    style = ParagraphStyle("numbered", parent=BODY, fontSize=8.25, leading=13.1, leftIndent=7 * mm, firstLineIndent=-6 * mm, spaceAfter=2)
    return Paragraph(markup(text), style, bulletText=number)


def table_widths(headers: list[str]) -> list[float]:
    key = [h.strip() for h in headers]
    if key == ["人员", "最终责任", "可以独立决定", "必须与他人确认", "不负责"]:
        return [24, 42, 34, 37, 33]
    if key and key[0] == "Agent":
        return [31, 49, 44, 46]
    if key and key[0] == "Gate":
        return [13, 23, 29, 52, 53]
    if key and key[0] == "日期":
        return [16, 36, 36, 36, 46]
    if key == ["信息标签", "含义"]:
        return [35, 135]
    if len(headers) == 2:
        return [42, 128]
    if len(headers) == 3:
        return [38, 54, 78]
    if len(headers) == 4:
        return [31, 48, 45, 46]
    if len(headers) == 5:
        return [34] * 5
    return [170 / len(headers)] * len(headers)


def markdown_table(lines: list[str]) -> Table:
    rows = []
    for idx, line in enumerate(lines):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if idx == 1 and all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    headers, body = rows[0], rows[1:]
    data = [[Paragraph(markup(c), TH) for c in headers]]
    data.extend([[Paragraph(markup(c), TD) for c in row] for row in body])
    widths = [w * mm for w in table_widths(headers)]
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for idx in range(1, len(data)):
        commands.append(("BACKGROUND", (0, idx), (-1, idx), WHITE if idx % 2 else PAPER))
    table.setStyle(TableStyle(commands))
    return table


def code_box(lines: list[str]) -> Table:
    escaped = "<br/>".join(html.escape(line).replace(" ", "&nbsp;") for line in lines)
    box = Table([[Paragraph(escaped, CODE)]], colWidths=[170 * mm], hAlign="LEFT")
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("BOX", (0, 0), (-1, -1), 0.5, NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return box


def phase_flow() -> Table:
    labels = ["产品边界", "契约冻结", "数据与骨架", "最短闭环", "12 Agent", "完整UI", "评估", "RC", "提交"]
    cells = []
    widths = []
    for idx, label in enumerate(labels):
        if idx:
            cells.append(P("→", ParagraphStyle(f"arrow-{idx}", parent=TINY, fontName="NexusCN-Bold", textColor=TEAL, alignment=TA_CENTER)))
            widths.append(3 * mm)
        style = ParagraphStyle(f"phase-{idx}", parent=TINY, fontName="NexusCN-Bold", fontSize=6.1, leading=8.2, textColor=WHITE, alignment=TA_CENTER)
        cells.append(Paragraph(markup(label), style))
        widths.append((170 * mm - 8 * 3 * mm) / 9)
    table = Table([cells], colWidths=widths, hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    cell_index = 0
    palette = [PURPLE, PURPLE, BLUE, BLUE, TEAL_DARK, TEAL_DARK, ORANGE, GREEN, GREEN]
    for color in palette:
        commands.append(("BACKGROUND", (cell_index, 0), (cell_index, 0), color))
        cell_index += 2
    table.setStyle(TableStyle(commands))
    return table


PAGE_BREAK_HEADINGS = {
    "3. 精确到人的工作包",
    "4. 12-Agent实施责任矩阵",
    "5. 阶段、依赖和出门条件",
    "6. 倒排执行日历",
    "7. 每日协作节奏",
    "11. 今天立即执行的顺序",
}
PAGE_BREAK_SUBHEADINGS = {
    "3.2 二号 Wang：Agent、后端和Orchestrator",
    "3.3 三号 He：模拟材料、前端、Demo和录屏",
}


def parse_markdown() -> list:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()[1:]
    story = []
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 1.5 * mm))
            index += 1
            continue
        if stripped.startswith("```"):
            code_lines = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            index += 1
            story.extend([code_box(code_lines), Spacer(1, 3 * mm)])
            continue
        if stripped.startswith("|") and index + 1 < len(lines) and lines[index + 1].strip().startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            story.extend([markdown_table(table_lines), Spacer(1, 4 * mm)])
            continue
        if stripped.startswith("## "):
            title = stripped[3:]
            if title in PAGE_BREAK_HEADINGS:
                story.append(PageBreak())
            story.extend([P(title, H1), HRFlowable(width="100%", thickness=1.1, color=TEAL, spaceAfter=5)])
        elif stripped.startswith("### "):
            title = stripped[4:]
            if title in PAGE_BREAK_SUBHEADINGS:
                story.append(PageBreak())
            story.append(P(title, H2))
        elif stripped.startswith("#### "):
            story.append(P(stripped[5:], H3))
        elif stripped.startswith("> "):
            story.append(P(stripped[2:], QUOTE))
        elif re.match(r"^- ", stripped):
            story.append(bullet(stripped[2:]))
        elif match := re.match(r"^(\d+)\.\s+(.+)", stripped):
            story.append(numbered(match.group(2), f"{match.group(1)}."))
        elif stripped == "---":
            story.append(HRFlowable(width="100%", thickness=0.5, color=LINE, spaceBefore=2, spaceAfter=3))
        else:
            story.append(P(stripped, BODY))
        index += 1
    return story


def on_page(canvas, doc) -> None:
    page = canvas.getPageNumber()
    canvas.saveState()
    if page == 1:
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#123B4A"))
        canvas.circle(PAGE_W - 40 * mm, PAGE_H - 23 * mm, 50 * mm, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#0E5960"))
        canvas.circle(PAGE_W - 9 * mm, PAGE_H - 38 * mm, 31 * mm, stroke=0, fill=1)
        canvas.setFillColor(ORANGE)
        canvas.rect(0, 0, 9 * mm, PAGE_H, stroke=0, fill=1)
    else:
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.45)
        canvas.line(22 * mm, PAGE_H - 15 * mm, PAGE_W - 22 * mm, PAGE_H - 15 * mm)
        canvas.setFont("NexusCN-Bold", 6.8)
        canvas.setFillColor(TEAL_DARK)
        canvas.drawString(22 * mm, PAGE_H - 11.5 * mm, "NEXUS ALIGN / DEVELOPMENT PROCESS")
        canvas.setFont("NexusCN", 6.7)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_W - 22 * mm, PAGE_H - 11.5 * mm, "YANG · WANG · HE")
        canvas.line(22 * mm, 14.5 * mm, PAGE_W - 22 * mm, 14.5 * mm)
        canvas.drawString(22 * mm, 9.8 * mm, "三人开发流程与交付责任  |  V1.0  |  2026-09-12")
        canvas.setFont("NexusCN-Bold", 7)
        canvas.setFillColor(NAVY)
        canvas.drawRightString(PAGE_W - 22 * mm, 9.8 * mm, f"{page:02d}")
    canvas.restoreState()


cover_kicker = ParagraphStyle("cover-kicker", parent=BODY, fontName="NexusCN-Bold", fontSize=10, leading=14, textColor=HexColor("#6FE2D7"), spaceAfter=10)
cover_title = ParagraphStyle("cover-title", parent=BODY, fontName="NexusCN-Bold", fontSize=29, leading=38, textColor=WHITE, spaceAfter=10)
cover_sub = ParagraphStyle("cover-sub", parent=BODY, fontSize=11.5, leading=18, textColor=HexColor("#C5D3E5"))
cover_quote = ParagraphStyle("cover-quote", parent=BODY, fontName="NexusCN-Bold", fontSize=14, leading=21, textColor=WHITE)
cover_meta = ParagraphStyle("cover-meta", parent=BODY, fontSize=8.2, leading=13, textColor=HexColor("#9FB3C8"))

story = [
    Spacer(1, 25 * mm),
    P("NEXUS ALIGN / EXECUTION PLAN", cover_kicker),
    Paragraph("三人开发流程<br/>与交付责任", cover_title),
    P("Precise Ownership · Delivery Gates · Acceptance Criteria", cover_sub),
    Spacer(1, 12 * mm),
    phase_flow(),
    Spacer(1, 43 * mm),
    Paragraph("One contract. One vertical slice.<br/>One accountable owner for every output.", cover_quote),
    Spacer(1, 7 * mm),
    P("一号 Yang / 产品与验收　·　二号 Wang / Agent后端　·　三号 He / 前端与Demo", cover_meta),
    Spacer(1, 2 * mm),
    P("状态：REVIEW　版本：V1.0　日期：2026-09-12", cover_meta),
    PageBreak(),
]
story.extend(parse_markdown())

doc = SimpleDocTemplate(
    str(OUT),
    pagesize=A4,
    leftMargin=20 * mm,
    rightMargin=20 * mm,
    topMargin=21 * mm,
    bottomMargin=20 * mm,
    title="Nexus Align 三人开发流程与交付责任 V1.0",
    author="Nexus Team",
    subject="Yang Wang He development ownership and delivery gates",
    creator="Codex",
)
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print(OUT)
