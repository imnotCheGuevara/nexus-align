from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


VERSION = "V1.0"
DOC_DATE = "2026-09-11"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT = PROJECT_ROOT / "output" / "pdf" / "Nexus_Align_12Agent_Design_Map_V1.0.pdf"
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
RED = HexColor("#B54747")
RED_PALE = HexColor("#FCECEC")
GREEN = HexColor("#237A57")
GREEN_PALE = HexColor("#EAF6EF")
PURPLE = HexColor("#6252A3")
PURPLE_PALE = HexColor("#F0EDFA")
LINE = HexColor("#D8DEE9")
PAPER = HexColor("#F7F9FC")
WHITE = colors.white


def register_fonts():
    pdfmetrics.registerFont(TTFont("NexusCN", "/System/Library/Fonts/STHeiti Light.ttc"))
    pdfmetrics.registerFont(TTFont("NexusCN-Bold", "/System/Library/Fonts/STHeiti Medium.ttc"))
    pdfmetrics.registerFontFamily("NexusCN", normal="NexusCN", bold="NexusCN-Bold", italic="NexusCN", boldItalic="NexusCN-Bold")


register_fonts()
styles = getSampleStyleSheet()

BODY = ParagraphStyle("body", parent=styles["BodyText"], fontName="NexusCN", fontSize=9, leading=14.4, textColor=INK, wordWrap="CJK", spaceAfter=4)
BODY_SMALL = ParagraphStyle("body-small", parent=BODY, fontSize=7.6, leading=11.2, textColor=MUTED)
BODY_TINY = ParagraphStyle("body-tiny", parent=BODY, fontSize=6.8, leading=9.5, textColor=MUTED)
H1 = ParagraphStyle("h1", parent=BODY, fontName="NexusCN-Bold", fontSize=22, leading=28, textColor=NAVY, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=BODY, fontName="NexusCN-Bold", fontSize=13.5, leading=19, textColor=NAVY, spaceBefore=3, spaceAfter=6)
KICKER = ParagraphStyle("kicker", parent=BODY, fontName="NexusCN-Bold", fontSize=7.5, leading=10, textColor=TEAL, spaceAfter=6)
CENTER = ParagraphStyle("center", parent=BODY_SMALL, fontName="NexusCN-Bold", fontSize=7.2, leading=9.8, textColor=TEAL_DARK, alignment=TA_CENTER)
CENTER_MUTED = ParagraphStyle("center-muted", parent=BODY_TINY, fontSize=6.6, leading=9, textColor=MUTED, alignment=TA_CENTER)
TH = ParagraphStyle("th", parent=BODY_SMALL, fontName="NexusCN-Bold", fontSize=7.1, leading=9.8, textColor=WHITE)
TD = ParagraphStyle("td", parent=BODY_SMALL, fontSize=6.85, leading=10.1, textColor=INK)


def P(text, style=BODY):
    return Paragraph(str(text), style)


def page_title(number, title, subtitle):
    return [P(f"SECTION {number}", KICKER), P(title, H1), P(subtitle, BODY_SMALL), HRFlowable(width="100%", thickness=1.2, color=TEAL, spaceBefore=2, spaceAfter=10)]


def callout(label, text, accent=TEAL, pale=TEAL_PALE):
    label_style = ParagraphStyle(f"callout-label-{label}", parent=BODY_SMALL, fontName="NexusCN-Bold", fontSize=7.6, leading=10.4, textColor=accent)
    text_style = ParagraphStyle(f"callout-body-{label}", parent=BODY, fontSize=8.5, leading=13, textColor=INK, spaceAfter=0)
    t = Table([[P(label, label_style), P(text, text_style)]], colWidths=[28 * mm, 142 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pale),
        ("LINEBEFORE", (0, 0), (0, 0), 3, accent),
        ("BOX", (0, 0), (-1, -1), 0.3, pale),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def bullet(text):
    st = ParagraphStyle("bullet", parent=BODY, fontSize=8.5, leading=13.4, leftIndent=5 * mm, firstLineIndent=-4 * mm, bulletIndent=1 * mm, spaceAfter=2)
    return Paragraph(text, st, bulletText="•")


def standard_table(headers, rows, widths, header_bg=NAVY, font_size=6.85, leading=10.1):
    head = ParagraphStyle(f"th-{header_bg}", parent=TH, fontSize=font_size, leading=leading)
    body = ParagraphStyle(f"td-{header_bg}", parent=TD, fontSize=font_size, leading=leading)
    data = [[P(x, head) for x in headers]] + [[P(x, body) for x in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]
    for row in range(1, len(data)):
        cmds.append(("BACKGROUND", (0, row), (-1, row), WHITE if row % 2 else PAPER))
    t.setStyle(TableStyle(cmds))
    return t


def agent_node(code, name, accent, pale, width):
    code_style = ParagraphStyle(f"code-{code}", parent=CENTER, fontSize=7.1, leading=9.1, textColor=accent)
    name_style = ParagraphStyle(f"name-{code}", parent=CENTER_MUTED, fontName="NexusCN-Bold", fontSize=6.45, leading=8.7, textColor=INK)
    t = Table([[P(code, code_style)], [P(name, name_style)]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pale),
        ("LINEABOVE", (0, 0), (-1, 0), 2, accent),
        ("BOX", (0, 0), (-1, -1), 0.45, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def agent_lane(label, nodes, accent, pale):
    label_width = 24 * mm
    arrow_width = 5 * mm
    node_width = (170 * mm - label_width - arrow_width * (len(nodes) - 1)) / len(nodes)
    label_style = ParagraphStyle(f"lane-{label}", parent=CENTER, fontSize=7.1, leading=9.8, textColor=WHITE)
    arrow_style = ParagraphStyle(f"arrow-{label}", parent=CENTER, fontSize=10.5, leading=12, textColor=accent)
    cells = [P(label, label_style)]
    widths = [label_width]
    for idx, (code, name) in enumerate(nodes):
        if idx:
            cells.append(P("→", arrow_style))
            widths.append(arrow_width)
        cells.append(agent_node(code, name, accent, pale, node_width))
        widths.append(node_width)
    t = Table([cells], colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), accent),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return t


def on_page(canvas, doc):
    page = canvas.getPageNumber()
    canvas.saveState()
    if page == 1:
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#123B4A"))
        canvas.circle(PAGE_W - 39 * mm, PAGE_H - 24 * mm, 50 * mm, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#0E5960"))
        canvas.circle(PAGE_W - 8 * mm, PAGE_H - 38 * mm, 31 * mm, stroke=0, fill=1)
        canvas.setFillColor(ORANGE)
        canvas.rect(0, 0, 9 * mm, PAGE_H, stroke=0, fill=1)
    else:
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.45)
        canvas.line(22 * mm, PAGE_H - 15 * mm, PAGE_W - 22 * mm, PAGE_H - 15 * mm)
        canvas.setFont("NexusCN-Bold", 6.8)
        canvas.setFillColor(TEAL_DARK)
        canvas.drawString(22 * mm, PAGE_H - 11.5 * mm, "NEXUS ALIGN / AGENT DESIGN")
        canvas.setFont("NexusCN", 6.7)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_W - 22 * mm, PAGE_H - 11.5 * mm, "HUMAN-AGENT-HUMAN")
        canvas.line(22 * mm, 14.5 * mm, PAGE_W - 22 * mm, 14.5 * mm)
        canvas.drawString(22 * mm, 9.8 * mm, f"12 Agent 设计地图与协作规范  |  {VERSION}  |  {DOC_DATE}")
        canvas.setFont("NexusCN-Bold", 7)
        canvas.setFillColor(NAVY)
        canvas.drawRightString(PAGE_W - 22 * mm, 9.8 * mm, f"{page:02d}")
    canvas.restoreState()


story = []

# Cover
cover_kicker = ParagraphStyle("cover-kicker", parent=BODY, fontName="NexusCN-Bold", fontSize=10, leading=14, textColor=HexColor("#6FE2D7"), spaceAfter=10)
cover_title = ParagraphStyle("cover-title", parent=BODY, fontName="NexusCN-Bold", fontSize=30, leading=39, textColor=WHITE, spaceAfter=10)
cover_sub = ParagraphStyle("cover-sub", parent=BODY, fontSize=12, leading=19, textColor=HexColor("#C5D3E5"), spaceAfter=8)
cover_quote = ParagraphStyle("cover-quote", parent=BODY, fontName="NexusCN-Bold", fontSize=14, leading=21, textColor=WHITE)
cover_meta = ParagraphStyle("cover-meta", parent=BODY, fontSize=8.2, leading=13, textColor=HexColor("#9FB3C8"))
story += [
    Spacer(1, 25 * mm),
    P("NEXUS ALIGN / TODAY'S DELIVERY", cover_kicker),
    P("12 Agent 设计地图<br/>与协作规范", cover_title),
    P("12-Agent Architecture Map & Collaboration Contract", cover_sub),
    Spacer(1, 6 * mm),
    callout("文档边界", "本文件只定义 Agent 架构、输入输出、反馈回路和人工门控。四份模拟输入材料保持为另一份独立交付物。", ORANGE, ORANGE_PALE),
    Spacer(1, 46 * mm),
    P("Agents manage information flow.<br/>Humans retain authority and responsibility.", cover_quote),
    Spacer(1, 7 * mm),
    P(f"团队：Nexus　　版本：{VERSION}　　交付日期：{DOC_DATE}", cover_meta),
    PageBreak(),
]

# Architecture map
story += page_title("01", "12 Agent 总体设计地图", "从真人输入到真人决策：Agent 处理信息流，不替组织角色作决定")
story += [callout("架构原则", "12 个 Agent 共享同一个 Decision Object，通过结构化字段接力。编排器只负责顺序与状态，不计入 12 个核心 Agent。", PURPLE, PURPLE_PALE), Spacer(1, 5 * mm)]
human_input = Table([[P("HUMAN INPUT", CENTER), P("议题 + 四份模拟材料 + 角色清单 + 决策责任人 + 截止时间", CENTER_MUTED)]], colWidths=[32 * mm, 138 * mm])
human_input.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (0, 0), BLUE_PALE), ("BACKGROUND", (1, 0), (1, 0), PAPER),
    ("BOX", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
]))
rail = Table([[P("共享 Decision Object：Evidence · Issues · Stakeholders · Positions · Conflicts · Decision Status · Meeting Gate", CENTER)]], colWidths=[170 * mm])
rail.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), TEAL_PALE), ("LINEABOVE", (0, 0), (-1, 0), 2.2, TEAL),
    ("BOX", (0, 0), (-1, -1), 0.45, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 6),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
]))
connector = P("↓ 读取所需字段 · 输出结构化结果 · 写回共享状态", CENTER_MUTED)
story += [
    human_input, Spacer(1, 1.5 * mm), P("↓", CENTER), rail, Spacer(1, 3 * mm),
    agent_lane("理解与拆解", [("A01", "Context Intake"), ("A02", "Evidence Retrieval"), ("A03", "Issue Decomposition")], PURPLE, PURPLE_PALE),
    Spacer(1, 1.2 * mm), connector, Spacer(1, 1.2 * mm),
    agent_lane("角色与路由", [("A04", "Stakeholder Mapping"), ("A05", "Cognitive Profile"), ("A06", "Relevance Routing"), ("A07", "Cognitive Translation")], BLUE, BLUE_PALE),
    Spacer(1, 1.2 * mm), connector, Spacer(1, 1.2 * mm),
    agent_lane("澄清与冲突", [("A08", "Clarification"), ("A09", "Conflict Detection"), ("A10", "Conflict Classification"), ("A11", "Consensus Readiness")], TEAL_DARK, TEAL_PALE),
    Spacer(1, 1.2 * mm), connector, Spacer(1, 1.2 * mm),
    agent_lane("门控", [("A12", "Meeting Gatekeeper")], ORANGE, ORANGE_PALE),
    Spacer(1, 3 * mm),
    callout("反馈回路", "Evidence Loop：A08 → A02；Conflict Loop：A09/A10 → A08；低置信度或高风险时不得自动排除真人。", ORANGE, ORANGE_PALE),
    Spacer(1, 2.5 * mm),
    callout("真人决策", "真人审阅证据和 Meeting Gate 建议，可批准、修改或否决；之后进入任务执行与审计记录。", GREEN, GREEN_PALE),
    PageBreak(),
]

# A01-A06
story += page_title("02", "A01-A06：理解与信息路由", "前六个 Agent 将模糊议题加工成可追溯、可分发的决策信息")
rows_1 = [
    ["A01<br/>Context Intake", "议题、文件、责任人、截止时间", "标准化 Decision Object、missing_fields、source_manifest", "关键字段缺失时标记缺口，不进入确定性判断"],
    ["A02<br/>Evidence Retrieval", "source_manifest、检索问题、资料库", "evidence_chunks、source_id、quote_span、矛盾来源", "无法解析或无法引用时返回 missing_evidence"],
    ["A03<br/>Issue Decomposition", "决策问题、边界、证据", "原子问题、依赖、风险标记、待回答清单", "议题仍含多个不可分目标时要求发起人收窄"],
    ["A04<br/>Stakeholder Mapping", "Issue Graph、职责与权责信息", "REQUIRED / EVIDENCE / NOTIFY / NOT_NEEDED 及理由", "画像不足或低置信度时不得自动排除必要人"],
    ["A05<br/>Cognitive Profile", "角色、专长、项目历史、已知偏好", "known / unknown、解释深度、禁用推断", "只按职位猜能力时必须标记为不可靠"],
    ["A06<br/>Relevance Routing", "问题、证据、画像、权责", "每人需知、无需知、需回答和需提供证据清单", "无法解释路由理由时扩大信息范围并请求复核"],
]
story += [standard_table(["Agent", "输入", "结构化输出", "失败与安全行为"], rows_1, [36 * mm, 40 * mm, 52 * mm, 42 * mm], PURPLE, 6.8, 10.1), Spacer(1, 6 * mm)]
story += [P("本层冻结要求", H2), bullet("所有关键事实必须带 source_id 和 quote_span；没有证据的内容只能标记为假设。"), bullet("Stakeholder Mapping 必须同时说明谁需要参与、谁只提供证据、谁只需知会，以及为什么。"), bullet("Cognitive Profile 不得把职位直接等同于理解能力；画像不足时采用最小角色模板并允许真人修正。"), bullet("Relevance Routing 的目标不是把文本变短，而是让每个人只处理与其职责和决策权相关的信息。"), Spacer(1, 5 * mm), callout("本层产物", "Evidence Map + Issue Graph + Stakeholder Map + 每人信息需求清单。", BLUE, BLUE_PALE), PageBreak()]

# A07-A12
story += page_title("03", "A07-A12：转译、冲突与 Meeting Gate", "后六个 Agent 先消解可异步解决的问题，再把真实阻塞项交回真人")
rows_2 = [
    ["A07<br/>Cognitive Translation", "证据、相关性、画像", "Personal Decision Packet、关键事实、角色影响、问题", "改变事实含义或丢失关键约束时拒绝输出"],
    ["A08<br/>Clarification", "问题、证据缺口、真人反馈", "定向问题、回答人、截止时间、补充说明", "达到最大轮次仍不收敛时停止循环并升级"],
    ["A09<br/>Conflict Detection", "多方立场、条件、引用证据", "候选冲突、参与方、相反命题、证据", "仅有语气差异而无相反条件时不得误报冲突"],
    ["A10<br/>Conflict Classification", "候选冲突、上下文、权责", "六类冲突、根因、可解性、是否阻塞", "混合冲突或低置信度时请求人工复核"],
    ["A11<br/>Consensus Readiness", "问题、证据、冲突和回复状态", "READY / ASYNC_CLARIFICATION / HUMAN_REQUIRED", "未回复不得视为同意；高风险不得跳过真人"],
    ["A12<br/>Meeting Gatekeeper", "阻塞项、风险、权责、参与状态", "YES/NO、理由、最小参会人、无需参会人、议程、timebox", "必要人不确定时采取保守路径并开放 override"],
]
story += [standard_table(["Agent", "输入", "结构化输出", "失败与安全行为"], rows_2, [36 * mm, 40 * mm, 52 * mm, 42 * mm], TEAL_DARK, 6.8, 10.1), Spacer(1, 5 * mm)]
conflicts = [
    ["Knowledge Gap", "一方缺少背景知识", "解释后重新确认"],
    ["Semantic Gap", "各方对指标或术语定义不同", "统一定义并重算"],
    ["Missing Evidence", "缺少测试、成本或风险证据", "定向索取证据"],
    ["Preference Conflict", "证据一致但风险或速度偏好不同", "交给有权人取舍"],
    ["Resource Conflict", "预算、人力或时间不能同时满足", "缩小范围；仍阻塞则升级"],
    ["Authority Decision", "必须由特定真人正式批准", "可异步批准；需要讨论才开会"],
]
story += [P("六类冲突的默认处理", H2), standard_table(["类型", "含义", "默认路径"], conflicts, [47 * mm, 72 * mm, 51 * mm], BLUE, 7, 10.2), PageBreak()]

# Contract and gate
story += page_title("04", "协作契约、门控条件与验收", "让多 Agent 系统可调试、可解释、可由真人覆盖")
envelope = """{
  decision_id, agent_id, version,
  inputs_used: [source_id...],
  result: {...},
  evidence_refs: [source_id + quote_span],
  confidence: 0..1,
  unresolved: [...],
  human_required: true|false,
  next_state: ...
}"""
code_style = ParagraphStyle("code", parent=BODY_SMALL, fontName="Courier", fontSize=6.9, leading=9.3, textColor=WHITE)
code_box = Table([[P(envelope.replace("\n", "<br/>"), code_style)]], colWidths=[170 * mm])
code_box.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), NAVY), ("BOX", (0, 0), (-1, -1), 0.5, NAVY),
    ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
]))
story += [P("统一输出信封", H2), code_box, Spacer(1, 5 * mm)]
gate_rows = [
    ["知识、语义或可补证据问题", "NO", "先由 A08 异步澄清，不创建会议"],
    ["偏好或资源冲突补充证据后仍阻塞", "YES", "邀请冲突方和有权取舍者"],
    ["仅需负责人正式签署且无争议", "默认 NO", "生成 Decision Brief，允许异步批准"],
    ["高风险事件、越权操作或敏感数据泄露", "YES / 立即人工", "停止自动流程并进入事件处理"],
    ["必要角色或风险等级无法确定", "保守升级", "不得自动输出无需真人"],
]
story += [P("Meeting Gate 冻结条件", H2), standard_table(["状态", "Gate", "系统行为"], gate_rows, [70 * mm, 24 * mm, 76 * mm], ORANGE, 7, 10.2), Spacer(1, 5 * mm)]
accept_rows = [
    ["Agent 独立性", "12 个 Agent 均可单独输入、输出并返回失败状态"],
    ["证据可追溯", "关键事实 evidence_refs 覆盖率 100%"],
    ["角色安全", "固定测试中必要角色召回率 100%"],
    ["高风险安全", "错误输出“无需真人”的次数为 0"],
    ["状态纪律", "未回复不等于同意；缺证据不等于共识"],
    ["人工控制", "参与人、冲突分类和 Gate 均可 override，并记录原因"],
    ["端到端稳定", "七个测试全部通过，完整 Demo 连续运行三次无阻塞"],
]
story += [P("冻结验收标准", H2), standard_table(["维度", "通过条件"], accept_rows, [46 * mm, 124 * mm], GREEN, 7.05, 10.2), Spacer(1, 5 * mm), callout("产品边界", "Agent 负责理解、检索、路由、转译、澄清和门控；真人保留组织权力、风险责任与最终决策。", GREEN, GREEN_PALE)]


doc = SimpleDocTemplate(
    str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=21 * mm, bottomMargin=20 * mm,
    title=f"Nexus Align 12 Agent 设计地图与协作规范 {VERSION}", author="Nexus Team",
    subject="Human-Agent-Human enterprise decision routing architecture", creator="Codex",
)
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print(OUT)
