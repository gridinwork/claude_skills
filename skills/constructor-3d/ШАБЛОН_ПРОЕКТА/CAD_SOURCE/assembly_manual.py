"""Step-by-step manual from tlcad/project.py: python assembly_manual.py  ->  docs/<SLUG>_ИНСТРУКЦИЯ.pdf  (run after build.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build as B
from tlcad import parts as X, project as CFG, render as R
from tlcad.util import REGISTRY, bbox

STEP_IMG = os.path.join(ROOT, "docs", "IMAGES", "steps")
PDF = os.path.join(ROOT, "docs", f"{CFG.SLUG}_ИНСТРУКЦИЯ.pdf")
GHOST = (0.80, 0.82, 0.86)


def step_items(step):
    _, _, ghosts, grefs, news, nrefs, _ = step
    items = []
    for g in ghosts:
        items += [(i.placed_shape(), GHOST, 1.0) for i in X.group(g)]
    for r in X.refs():
        if any(r.name.startswith(k) for k in grefs):
            items.append((r.placed_shape(), (0.62, 0.64, 0.68), 1.0))
        elif any(r.name.startswith(k) for k in nrefs):
            items.append((r.placed_shape(), r.color, 1.0))
    for name, e in news:
        items += [(i.placed_shape(), i.color, 1.0) for i in X.group(name, e)]
    return items


def build_pdf():
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    pdfmetrics.registerFont(TTFont("Arial", r"C:\Windows\Fonts\arial.ttf"))
    pdfmetrics.registerFont(TTFont("Arial-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
    registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial", boldItalic="Arial-Bold")
    ST = {"t": ParagraphStyle("t", fontName="Arial-Bold", fontSize=26, leading=32, textColor=colors.HexColor("#b5121b")),
          "h": ParagraphStyle("h", fontName="Arial-Bold", fontSize=15, leading=20, spaceBefore=8, spaceAfter=5),
          "p": ParagraphStyle("p", fontName="Arial", fontSize=10.5, leading=15, spaceAfter=3),
          "c": ParagraphStyle("c", fontName="Arial", fontSize=9.5, leading=12.5),
          "b": ParagraphStyle("b", fontName="Arial-Bold", fontSize=9.5, leading=12.5)}
    W = A4[0] - 36 * mm

    def table(rows, widths):
        data = [[Paragraph(str(c), ST["b" if r == 0 else "c"]) for c in row] for r, row in enumerate(rows)]
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8bcc4")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9ecf1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    def pic(path, w=W):
        iw, ih = ImageReader(path).getSize()
        return Image(path, width=w, height=w * ih / iw)

    where = {n: q[0] for q in B.PLATES for row in q[4] for n, _ in row}
    printer = {n: q[6] for q in B.PLATES for row in q[4] for n, _ in row}
    s = [Paragraph(CFG.TITLE, ST["t"]), Paragraph("Печать и сборка", ST["p"]), Paragraph("<b>" + getattr(CFG, "DRAFT_NOTE", "") + "</b>", ST["p"]), Spacer(1, 4 * mm), pic(os.path.join(ROOT, "docs", "IMAGES", f"{CFG.SLUG}_ISO.png")), Spacer(1, 3 * mm),
         Paragraph(f"<b>{sum(p.qty for p in REGISTRY)} печатных деталей</b>. Детали печатаются плашмя, без поддержек; цвет и надписи рельефом сверху, крепёж отдельно и лёжа.", ST["p"]), PageBreak(),
         Paragraph(f"Печать: {len(B.PLATES)} столов", ST["h"]),
         Paragraph("Папка PRINT_KIT разложена по цвету и материалу. На каждый стол свой файл <b>СТОЛ_xx_....3mf</b>: откройте его в Studio Slicer, принтер, профиль и детали уже на месте. Катушки заправьте в порядке, написанном на картинке стола.", ST["p"]),
         pic(os.path.join(ROOT, "docs", "IMAGES", "ВСЕ_СТОЛЫ.png")), PageBreak()]
    rows = [["Стол", "Деталь", "Шт", "Название", "Размер на столе Д×Ш×В, мм", "Принтер"]]
    for p in sorted(REGISTRY, key=lambda q: where[q.name]):
        bb = bbox(p.print_shape())
        rows.append([where[p.name], p.name, p.qty, B.RU[p.name], f"{bb.xlen:.1f}×{bb.ylen:.1f}×{bb.zlen:.1f}", B.E.PRINTERS[printer[p.name]]["title"]])
    s += [Paragraph("Детали и наружные размеры", ST["h"]), table(rows, [W * 0.07, W * 0.23, W * 0.05, W * 0.27, W * 0.2, W * 0.18]), Spacer(1, 4 * mm),
          Paragraph("Покупные детали", ST["h"]), table([["Позиция", "Шт"]] + [list(b) for b in CFG.BOUGHT], [W * 0.88, W * 0.12]), PageBreak()]
    for k, st in enumerate(CFG.STEPS, 1):
        block = [Paragraph(f"Шаг {k}. {st[0]}", ST["h"]), pic(os.path.join(STEP_IMG, f"step_{k:02d}.png"), W * 0.9)]
        block += [Paragraph("• " + b, ST["p"]) for b in st[1]]
        s.append(KeepTogether(block))
    if CFG.WIRES:
        s += [PageBreak(), Paragraph("Проводка", ST["h"]), table([["Что", "Куда"]] + [list(w) for w in CFG.WIRES], [W * 0.32, W * 0.68])]
        s += [Spacer(1, 3 * mm)] + [Paragraph(t, ST["p"]) for t in getattr(CFG, "AFTER_WIRES", [])]
    SimpleDocTemplate(PDF, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=15 * mm, title=f"{CFG.TITLE} инструкция").build(s)
    print("PDF", PDF)


if __name__ == "__main__":
    B.init()
    os.makedirs(STEP_IMG, exist_ok=True)
    for k, st in enumerate(CFG.STEPS, 1):
        R.render(step_items(st), os.path.join(STEP_IMG, f"step_{k:02d}.png"), view=st[6], size=(1400, 900))
    build_pdf()
