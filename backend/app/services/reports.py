"""Downloadable quiz result reports (PDF and HTML). No Flask or database imports.

``ctx`` is a plain dict::

    {"title", "subtitle", "participant", "email", "submitted_at", "score_pct", "correct", "total", "answered",
     "time_s", "weak_topics": [{"label", "pct"}], "items": [review items from quizkit.review_item]}
"""
import html as _html
import io
import os
import re

from app.services.quizkit import TYPE_LABEL, letter

_PUNCT = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2026": "...",
          "\u2192": "->", "\u2713": "", "\u2717": "", "\u00a0": " ", "\u2264": "<=", "\u2265": ">=", "\u00d7": "x"}


def _e(v):
    return _html.escape(str(v if v is not None else ""))


def _verdict(it):
    return "Correct" if it.get("is_correct") else ("Not answered" if not it.get("answered") else "Incorrect")


def _mins(s):
    s = int(s or 0)
    return f"{s // 60}m {s % 60:02d}s" if s else "-"


def _stamp(ctx):
    v = str(ctx.get("submitted_at") or "")[:16].replace("T", " ")
    return (v + " UTC") if v else ""


def _answer_lines(it):
    """[(label, text)] describing what the student answered and what was right, per question type."""
    t = it.get("qtype", "mcq")
    if t == "match":
        return None
    your = it.get("your_answer")
    if t == "mcq" and it.get("chosen_index") is not None:
        your = f"{letter(it['chosen_index'])}. {your}"
    right = it.get("correct_answer")
    if t == "mcq" and it.get("correct_index") is not None:
        right = f"{letter(it['correct_index'])}. {right}"
    out = [("Your answer", your if your else "(not answered)")]
    if not it.get("is_correct"):
        out.append(("Correct answer", right))
    elif t == "fill" and len(it.get("accepted") or []) > 1:
        out.append(("Also accepted", ", ".join(it["accepted"][1:])))
    return out


# ------------------------------------------------------------------ HTML
def report_html(ctx):
    score = round(ctx.get("score_pct") or 0)
    tone = "#1a7f4b" if score >= 75 else "#b7791f" if score >= 50 else "#c0392b"
    rows = []
    for n, it in enumerate(ctx.get("items") or [], 1):
        ok = it.get("is_correct")
        body = ""
        if it.get("qtype") == "match":
            body = "<table class='m'><tr><th>Item</th><th>Your match</th><th>Correct match</th></tr>" + "".join(
                f"<tr class='{'g' if p['ok'] else 'r'}'><td>{_e(p['left'])}</td><td>{_e(p['your'] or '(blank)')}</td>"
                f"<td>{_e(p['correct'])}</td></tr>" for p in it.get("pairs") or []) + "</table>"
        else:
            body = "".join(f"<p><b>{_e(k)}:</b> {_e(v)}</p>" for k, v in _answer_lines(it) or [])
        expl = f"<p class='x'><b>Explanation:</b> {_e(it['explanation'])}</p>" if it.get("explanation") else ""
        rows.append(f"<section class='q {'ok' if ok else 'bad'}'><div class='h'><span>Question {n} &middot; "
                    f"{_e(TYPE_LABEL.get(it.get('qtype'), ''))}</span><span class='v'>{_verdict(it)}</span></div>"
                    f"<p class='p'>{_e(it.get('prompt'))}</p>{body}{expl}</section>")
    weak = "".join(f"<li>{_e(w['label'])} ({_e(w['pct'])}%)</li>" for w in ctx.get("weak_topics") or [])
    meta = " &middot; ".join(x for x in (_e(ctx.get("participant")), _e(ctx.get("email")), _e(_stamp(ctx))) if x)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(ctx.get('title'))} - Result</title><style>
body{{font:15px/1.5 "Segoe UI",Arial,sans-serif;color:#1f2933;max-width:820px;margin:24px auto;padding:0 16px}}
h1{{font-size:22px;margin:0}} .sub{{color:#52606d;margin:2px 0 14px}} .sum{{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}}
.sum div{{border:1px solid #d9e2ec;border-radius:6px;padding:10px 16px}} .sum b{{display:block;font-size:22px}}
.q{{border:1px solid #d9e2ec;border-left:5px solid #9aa5b1;border-radius:6px;padding:10px 14px;margin:12px 0;break-inside:avoid}}
.q.ok{{border-left-color:#1a7f4b}} .q.bad{{border-left-color:#c0392b}} .h{{display:flex;justify-content:space-between;color:#52606d;font-size:13px}}
.q.ok .v{{color:#1a7f4b;font-weight:600}} .q.bad .v{{color:#c0392b;font-weight:600}} .p{{font-weight:600;margin:6px 0}} p{{margin:4px 0}}
.x{{color:#52606d}} table.m{{border-collapse:collapse;width:100%;font-size:14px}} .m th,.m td{{border:1px solid #d9e2ec;padding:4px 8px;text-align:left}}
.m tr.g td{{background:#e8f6ee}} .m tr.r td{{background:#fdecea}} footer{{color:#7b8794;font-size:12px;margin-top:24px}}
@media print{{body{{margin:0}}}}</style></head><body>
<h1>{_e(ctx.get('title'))}</h1><div class="sub">{_e(ctx.get('subtitle'))}</div><div class="sub">{meta}</div>
<div class="sum"><div><b style="color:{tone}">{score}%</b>Score</div><div><b>{_e(ctx.get('correct'))} / {_e(ctx.get('total'))}</b>Correct</div>
<div><b>{_e(ctx.get('answered'))}</b>Answered</div><div><b>{_e(_mins(ctx.get('time_s')))}</b>Time taken</div></div>
{('<h3>Topics to revisit</h3><ul>' + weak + '</ul>') if weak else ''}
<h3>Question by question</h3>{''.join(rows)}<footer>Adeptiq result report</footer></body></html>"""


# ------------------------------------------------------------------ PDF
_FONT_SETS = [
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
    ("C:\\Windows\\Fonts\\arial.ttf", "C:\\Windows\\Fonts\\arialbd.ttf"),
]


def _fonts():
    """(regular, bold, unicode_ok). Uses a Unicode TrueType font when the machine has one, else built-in Helvetica."""
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        for reg, bold in _FONT_SETS:
            if os.path.exists(reg) and os.path.exists(bold):
                if "AdqReg" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("AdqReg", reg))
                    pdfmetrics.registerFont(TTFont("AdqBold", bold))
                return "AdqReg", "AdqBold", True
    except Exception:  # noqa: BLE001 - any font trouble: fall back to the built-in font
        pass
    return "Helvetica", "Helvetica-Bold", False


def report_pdf(ctx):
    """Return the PDF bytes. Raises RuntimeError if reportlab is not installed."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:                                  # pragma: no cover
        raise RuntimeError("reportlab is not installed") from exc
    reg, bold, uni = _fonts()

    def T(v):
        s = str(v if v is not None else "")
        if not uni:
            s = "".join(_PUNCT.get(ch, ch) for ch in s).encode("latin-1", "replace").decode("latin-1")
        return _html.escape(s)

    st = {"h1": ParagraphStyle("h1", fontName=bold, fontSize=17, leading=21, spaceAfter=2),
          "sub": ParagraphStyle("sub", fontName=reg, fontSize=9.5, leading=13, textColor=colors.HexColor("#52606d")),
          "h3": ParagraphStyle("h3", fontName=bold, fontSize=12, leading=16, spaceBefore=10, spaceAfter=4),
          "q": ParagraphStyle("q", fontName=bold, fontSize=10.5, leading=14, spaceBefore=2, spaceAfter=3),
          "t": ParagraphStyle("t", fontName=reg, fontSize=9.5, leading=13),
          "x": ParagraphStyle("x", fontName=reg, fontSize=9, leading=12, textColor=colors.HexColor("#52606d"))}
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=str(ctx.get("title") or "Result"), author="Adeptiq")
    score = round(ctx.get("score_pct") or 0)
    tone = "#1a7f4b" if score >= 75 else "#b7791f" if score >= 50 else "#c0392b"
    flow = [Paragraph(T(ctx.get("title")), st["h1"])]
    if ctx.get("subtitle"):
        flow.append(Paragraph(T(ctx["subtitle"]), st["sub"]))
    meta = "  |  ".join(x for x in (ctx.get("participant"), ctx.get("email"), _stamp(ctx)) if x)
    if meta:
        flow.append(Paragraph(T(meta), st["sub"]))
    flow.append(Spacer(1, 6))
    big = ParagraphStyle("big", fontName=bold, fontSize=20, leading=24, textColor=colors.HexColor(tone), alignment=1)
    lab = ParagraphStyle("lab", fontName=reg, fontSize=8.5, leading=11, alignment=1, textColor=colors.HexColor("#52606d"))
    cells = [(f"{score}%", "Score"), (f"{ctx.get('correct', 0)} / {ctx.get('total', 0)}", "Correct"),
             (str(ctx.get("answered", 0)), "Answered"), (_mins(ctx.get("time_s")), "Time taken")]
    tbl = Table([[Paragraph(T(v), big if i == 0 else ParagraphStyle("b2", parent=big, textColor=colors.HexColor("#1f2933")))
                  for i, (v, _) in enumerate(cells)], [Paragraph(T(l), lab) for _, l in cells]], colWidths=[43 * mm] * 4)
    tbl.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#d9e2ec")), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9e2ec")),
                             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    flow.append(tbl)
    weak = ctx.get("weak_topics") or []
    if weak:
        flow.append(Paragraph("Topics to revisit", st["h3"]))
        flow.append(Paragraph(T(", ".join(f"{w['label']} ({w['pct']}%)" for w in weak)), st["t"]))
    flow.append(Paragraph("Question by question", st["h3"]))
    for n, it in enumerate(ctx.get("items") or [], 1):
        ok = it.get("is_correct")
        col = "#1a7f4b" if ok else "#c0392b"
        block = [Paragraph(f"Question {n} &middot; {T(TYPE_LABEL.get(it.get('qtype'), ''))} &middot; "
                           f"<font color='{col}'>{_verdict(it)}</font>", st["x"]), Paragraph(T(it.get("prompt")), st["q"])]
        if it.get("qtype") == "match":
            data = [[Paragraph(f"<b>{h}</b>", st["t"]) for h in ("Item", "Your match", "Correct match")]]
            shade = []
            for i, p in enumerate(it.get("pairs") or [], 1):
                data.append([Paragraph(T(p["left"]), st["t"]), Paragraph(T(p["your"] or "(blank)"), st["t"]), Paragraph(T(p["correct"]), st["t"])])
                shade.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#e8f6ee" if p["ok"] else "#fdecea")))
            mt = Table(data, colWidths=[48 * mm, 62 * mm, 62 * mm])
            mt.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c8d1db")), ("VALIGN", (0, 0), (-1, -1), "TOP")] + shade))
            block.append(mt)
        else:
            for k, v in _answer_lines(it) or []:
                block.append(Paragraph(f"<b>{T(k)}:</b> {T(v)}", st["t"]))
        if it.get("explanation"):
            block.append(Paragraph(f"<b>Explanation:</b> {T(it['explanation'])}", st["x"]))
        block.append(Spacer(1, 7))
        flow.append(KeepTogether(block))

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont(reg, 8)
        canvas.setFillColor(colors.HexColor("#7b8794"))
        canvas.drawString(18 * mm, 9 * mm, "Adeptiq result report")
        canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {d.page}")
        canvas.restoreState()

    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


def safe_name(title, ext):
    base = re.sub(r"[^A-Za-z0-9]+", "-", str(title or "quiz")).strip("-")[:60] or "quiz"
    return f"{base}-result.{ext}"


def render(ctx, fmt="pdf"):
    """(bytes, mimetype, filename). A PDF request falls back to HTML if the PDF library is unavailable."""
    if fmt != "html":
        try:
            return report_pdf(ctx), "application/pdf", safe_name(ctx.get("title"), "pdf")
        except RuntimeError:
            pass
    return report_html(ctx).encode("utf-8"), "text/html; charset=utf-8", safe_name(ctx.get("title"), "html")
