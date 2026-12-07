# PDF «Инструкция по сборке блоков 1-3» из assembly_steps_manifest.json + кадры pdf_frames (render_assembly_frames.py)
# python -X utf8 build_steps_pdf.py
import json, os, io, datetime
from PIL import Image as PI
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether

pdfmetrics.registerFont(TTFont("Arial", "C:/Windows/Fonts/arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", "C:/Windows/Fonts/arialbd.ttf"))
BASE = "G:/GEC/PAROL/3D"
FR = BASE + "/screenshots/pdf_frames/f_%05d.png"
JP = BASE + "/screenshots/pdf_jpg/"; os.makedirs(JP, exist_ok=True)
OUT = "G:/GEC/PAROL/PAROL6_Инструкция_сборки_блоки1-3.pdf"
M = json.load(open(BASE + "/tools/assembly_steps_manifest.json", encoding="utf-8"))
st = lambda n, **k: ParagraphStyle(n, fontName=k.pop("fontName", "Arial"), **k)
S = dict(h1=st("h1", fontName="Arial-Bold", fontSize=20, leading=24, spaceAfter=4 * mm), h2=st("h2", fontName="Arial-Bold", fontSize=14, leading=17, spaceBefore=2 * mm, spaceAfter=2 * mm),
         p=st("p", fontSize=9.5, leading=12.5, spaceAfter=1.5 * mm), t=st("t", fontName="Arial-Bold", fontSize=10, leading=12.5, spaceBefore=3 * mm, spaceAfter=1 * mm),
         c=st("c", fontSize=7.5, leading=9, textColor=colors.HexColor("#555555"), alignment=1))
P = lambda t, s="p": Paragraph(t, s if not isinstance(s, str) else S[s])

from PIL import ImageChops
def crop_box(fs):
    bx = None
    for f in fs:
        im = PI.open(FR % f).convert("RGB"); b = ImageChops.difference(im, PI.new("RGB", im.size, (255, 255, 255))).point(lambda v: 255 if v > 12 else 0).getbbox()
        if b: bx = b if bx is None else (min(bx[0], b[0]), min(bx[1], b[1]), max(bx[2], b[2]), max(bx[3], b[3]))
    x0, y0, x1, y1 = bx or (0, 0, 900, 506); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w = max((x1 - x0) * 1.08, (y1 - y0) * 1.08 * 16 / 9, 200); h = w * 9 / 16
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
CB = {}
def jpg(f, pair):
    p = JP + "%05d.jpg" % f
    key = tuple(pair)
    if key not in CB: CB[key] = crop_box(pair)
    PI.open(FR % f).convert("RGB").crop(tuple(int(round(v)) for v in CB[key])).resize((720, 405), PI.LANCZOS).save(p, quality=84)
    return p
def img(f, w, pair=None):
    return Image(jpg(f, pair or (f,)), width=w * mm, height=w * 9 / 16 * mm)

BLK = {1: "Нижняя часть: основание", 2: "Средняя часть: башня (ось J1)", 3: "Верхняя часть: плечо (ось J2)"}
KEYRU = {"insert": "Вставки", "screw": "Винты", "bearing": "Подшипник", "thrust": "Упорный подшипник", "sensor": "Датчик/концевик", "motor": "Двигатель", "plug": "Штекер", "gearbox": "Редуктор",
         "pulley": "Шкив", "belt": "Ремень", "coupler": "Муфта", "cover": "Крышка/деталь", "part": "Печатная деталь", "pshaft": "Печатная деталь", "frame": "Основная деталь", "nut": "Гайки"}
doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=13 * mm, bottomMargin=13 * mm, title="PAROL6 — инструкция по сборке, блоки 1–3", author="GEC Engineering")
E = []
E.append(P("PAROL6 — инструкция по сборке", "h1"))
E.append(P("Блоки 1–3: основание, башня (J1), верхнее плечо (J2). Дата: %s." % datetime.date.today().isoformat()))
E.append(P("Документ идёт вместе с файлом Blender <b>PAROL6_blocks1-3_assembly_animation.blend</b>: там тот же порядок сборки в виде анимации, которую можно вращать со всех сторон "
           "(откройте файл, нажмите пробел или двигайте ползунок кадров). Под каждым шагом в инструкции указаны номера кадров анимации."))
E.append(P("Как собирать", "h2"))
for t in ("Блоки собираются снизу вверх: сначала основание (блок 1), на него ставится башня (блок 2), на башню — верхнее плечо (блок 3).",
          "Каждая деталь добавляется по одной. Сначала в печатную деталь впаиваются латунные вставки M3 (Ø3,6×4, паяльником в отверстия Ø3,6 глубиной 10 мм) и вставляются гайки M3 в шестигранные карманы; затем деталь ставится на место, и сразу после неё закручиваются её винты.",
          "На каждый шаг показано два кадра: слева — деталь на подходе (куда и в какую сторону она вставляется), справа — деталь на месте.",
          "Крепёж только из набора: M3 потай (6/8/10/15 мм) и M3 круглая головка (12/20/25/35 мм), гайки и вставки M3. Болт не должен выступать за вставку или гайку больше, чем на 2 мм."):
    E.append(P("• " + t))
E.append(P("Что ещё не доведено (честно)", "h2"))
for t in ("Электроника в блоке 1 пока убрана; крепления под неё в основании сохранены.",
          "Около 19 коротких стопок крепежа не укладываются в правило «не более 2 мм»: минимальная резьба в наборе 6 мм. Там поставлен ближайший более длинный винт.",
          "Винты M3×40 и M4×50 заменены на 35 мм; винты M2 на концевиках и M4 на муфтах и шкивах пока не из набора.",
          "Упорный подшипник AXK3552 на оси J2 стоит в зазоре 3,8 мм при толщине 4,0 мм — зазор нужно увеличить на 0,2 мм.",
          "Защита ремня J1 состоит из трёх частей (левая, правая, у шкива мотора), которые вставляются сбоку; стыки пока встык, без замков."):
    E.append(P("• " + t))
E.append(PageBreak())

step_no = {}
cur = None
for s in M:
    b = s["block"]
    if b != cur:
        if cur is not None: E.append(PageBreak())
        cur = b; n = 0
        E.append(P("Блок %d. %s" % (b, BLK.get(b, "")), "h1"))
        intro = s["text"].replace("(корпус, электроника, опора J1)", "(корпус, подшипники, опора J1)").split("\n")
        for ln in intro[1:]: E.append(P(ln))
        E.append(Spacer(1, 2 * mm))
        continue
    if s["key"] == "end":
        E.append(KeepTogether([P("Блок %d собран" % b, "t"), img(s["frame"] + s["frames"] - 1, 120)]))
        continue
    n += 1
    e = s["frame"] + s["frames"] - 1; a = s["frame"] + int(0.4 * s["frames"])
    title = s["title"]
    row = Table([[img(a, 88, (a, e)), img(e, 88, (a, e))]], colWidths=[91 * mm, 91 * mm])
    row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    E.append(KeepTogether([P("Шаг %d.%d — %s" % (b, n, KEYRU.get(s["key"], "")), "t"), P(title), row,
                           Table([[P("на подходе (кадр %d)" % a, "c"), P("на месте (кадр %d)" % e, "c")]], colWidths=[91 * mm, 91 * mm])]))
doc.build(E)
print("PDF", OUT, os.path.getsize(OUT) // 1024, "KB")
