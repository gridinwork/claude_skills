# Инструкция по сборке PAROL6 (PDF) + папка "3D-печать" с 6 папками по осям.
# Нужны: render_manual.py (картинки и manual_data.json). python build_manual_pdf.py
import os, re, json, shutil, collections
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether

ROOT = "G:/GEC/PAROL"; R3 = ROOT + "/3D"; MR = R3 + "/manual_render"
PRINT_ROOT = ROOT + "/3D-печать"
PDF = ROOT + "/PAROL6_Инструкция_по_сборке_2026-11-18.pdf"
D = json.load(open(MR + "/manual_data.json", encoding="utf-8"))
pdfmetrics.registerFont(TTFont("F", "C:/Windows/Fonts/arial.ttf")); pdfmetrics.registerFont(TTFont("FB", "C:/Windows/Fonts/arialbd.ttf"))
ORANGE = colors.Color(0.95, 0.5, 0.08); STEEL = colors.Color(0.38, 0.52, 0.72); DARK = colors.Color(0.15, 0.17, 0.22)
st = lambda name, **kw: ParagraphStyle(name, fontName=kw.pop("fn", "F"), **kw)
S = dict(body=st("b", fontSize=9.5, leading=13), small=st("s", fontSize=8, leading=10), h1=st("h1", fn="FB", fontSize=20, leading=24, textColor=DARK, spaceAfter=6),
         h2=st("h2", fn="FB", fontSize=13, leading=16, textColor=DARK, spaceBefore=8, spaceAfter=4), cell=st("c", fontSize=8.5, leading=10.5), cellb=st("cb", fn="FB", fontSize=8.5, leading=10.5),
         white=st("w", fn="FB", fontSize=9, leading=11, textColor=colors.white), title=st("t", fn="FB", fontSize=30, leading=34, textColor=DARK))

# ---------- названия ----------
P_RU = {"38_pulley_J3": "Шкив J3 (38 зубьев)", "42_pulley": "Шкив J2 (42 зуба)", "Elbow_lid_1": "Крышка локтя 1", "Elbow_lid_2": "Крышка локтя 2", "Elbow_part": "Корпус локтя",
        "Electronics_case_v1_1": "Корпус электроники основания", "fan_cover": "Крышка вентилятора", "lid_electronics": "Крышка электроники основания", "HTD3_48_J5_pulley": "Шкив J5 (HTD, 48 зубьев)",
        "J1_backplate": "Задняя пластина J1", "J1_belt_cover_rework": "Крышка ремня J1", "J1_bottom_lid": "Нижняя крышка основания", "J1_rotation_shaft": "Вал вращения J1",
        "J1_turret_motor_holder": "Держатель мотора башни J1", "J1_turret_rework_blocker": "Корпус башни J1", "J1_wires_cover_rework": "Крышка проводов J1",
        "J2_bearing_backplate": "Задняя пластина подшипника J2", "J2_cover": "Крышка J2", "J2_limit_switch_cover": "Крышка концевика J2", "J2_shaft": "Вал J2", "J2_stopper_block": "Упорный блок J2",
        "J3_limit_switch_cover": "Крышка концевика J3", "J4_bearing_backplate": "Задняя пластина подшипника J4", "J4_limiter": "Ограничитель J4", "J4_output_pulley": "Выходной шкив J4",
        "J5_belt_lid": "Крышка ремня J5", "J5_electronics_lid": "Крышка электроники J5", "J5_part": "Корпус предплечья (J5)", "main_base_blocker": "Основание робота (блок)",
        "Pneumatic_gripper_holder": "Держатель захвата (J6)", "Upper_arm": "Верхнее плечо", "Upper_arm_cover": "Крышка верхнего плеча", "Upper_arm_wires_cover": "Крышка проводов верхнего плеча", "wrist": "Запястье",
        "ESTOP_TOP": "Корпус аварийной кнопки (верх)", "ESTOP_BOTTOM": "Корпус аварийной кнопки (низ)", "connectors_4_alu_profiles": "Соединители алюминиевых профилей (4 шт)",
        "ee_jaw_A": "Губка A: рейка с пальцем одной деталью", "ee_base_plate_servo_camera_mount": "Плита захвата с лапой (серво, камера)", "ee_finger_A_floating": "Плавающий палец A", "ee_jaw_A_carrier": "Рейка с кареткой (губка A)", "ee_jaw_B": "Губка B с рейкой",
        "ee_pad_A": "Накладка A (гибкий TPU)", "ee_pad_B": "Накладка B (гибкий TPU)", "ee_pinion_m1_z12": "Шестерня захвата", "ee_spring_seat": "Седло пружины", "ee_wall_clamp_inner": "Планка стенки (внутренняя)", "ee_wire_clamp": "Скоба проводов"}
def hw_name(k):
    m = re.match(r"^(?:ee_)?screw_M(\d+)x(\d+)(_low|_csk)?", k)
    if m: return "Винт M%s×%s (DIN 912%s)" % (m.group(1), m.group(2), {"_low": ", низкая головка", "_csk": ", потайная головка"}.get(m.group(3), "")), "Крепёж"
    m = re.match(r"^(?:ee_)?grub_M(\d+)x(\d+)", k)
    if m: return "Установочный винт M%s×%s (без головки)" % (m.group(1), m.group(2)), "Крепёж"
    if k == "ee_nut_M4": return "Гайка M4", "Крепёж"
    if k == "ee_washer_M2_d6": return "Шайба M2 (Ø6)", "Крепёж"
    if k.startswith("motor_NEMA17_L40"): return "Двигатель NEMA17 17HS44-01 (корпус 40 мм)", "Двигатели и редукторы"
    if k.startswith("motor_NEMA17_L23"): return "Двигатель NEMA17 17HS4023 (корпус 23 мм)", "Двигатели и редукторы"
    if k.startswith("motor_NEMA17_L60"): return "Двигатель NEMA17 60 мм (42BYGH60-401S / Cloudray 17CS07A-180E)", "Двигатели и редукторы"
    if k.startswith("gearbox_CM36"): return "Планетарный редуктор CM36 (19,2:1 или 13,7:1)", "Двигатели и редукторы"
    m = re.match(r"^bearing_NSK_(HR\w+?)_(\d+x\d+x\d+)", k)
    if m: return "Подшипник NSK %s %s мм (конический роликовый)" % (m.group(1), m.group(2).replace("x", "×")), "Подшипники"
    m = re.match(r"^belt_HTD3M-(\d+)-(\d+)_(J\d)", k)
    if m: return "Ремень HTD3M-%s-%s (ось %s)" % (m.group(1), m.group(2), m.group(3)), "Ремни, шкивы, муфты"
    m = re.match(r"^pulley_HTD3M_(\d+)T", k)
    if m: return "Шкив HTD3M %s зубьев, вал Ø5, ширина 10" % m.group(1), "Ремни, шкивы, муфты"
    if k.startswith("coupler_flange"): return "Муфта фланцевая, отверстие Ø8", "Ремни, шкивы, муфты"
    if k.startswith("sensor_limit_switch"): return "Концевой выключатель ZW12-3 (микропереключатель)", "Датчики и выключатели"
    if k.startswith("sensor_inductive_D4"): return "Индуктивный датчик Ø4×30, NPN NO", "Датчики и выключатели"
    if k.startswith("sensor_inductive_M5"): return "Индуктивный датчик M5, NPN NO", "Датчики и выключатели"
    if k == "ee_esp32cam_OV2640": return "Камера ESP32-CAM (OV2640)", "Электроника и кабели"
    if k == "ee_vl53l0x_GY530_module": return "Лазерный дальномер VL53L0X (модуль GY-530)", "Датчики и выключатели"
    if k == "ee_servo_MG90_feedback": return "Серво MG90 с обратной связью", "Двигатели и редукторы"
    if k == "ee_mb_power_module": return "Плата питания ESP32-CAM-MB (micro-USB)", "Электроника и кабели"
    if k == "ee_microusb_plug": return "Штекер micro-USB", "Электроника и кабели"
    if k == "ee_spring_A": return "Пружина сжатия", "Прочее"
    if k.startswith("Кабель"): return k.replace("_", " "), "Электроника и кабели"
    return k, "Прочее"
CATS = ["Двигатели и редукторы", "Ремни, шкивы, муфты", "Подшипники", "Датчики и выключатели", "Электроника и кабели", "Прочее", "Крепёж"]
AX_NAME = {1: ("J1", "Основание и башня"), 2: ("J2", "Верхнее плечо"), 3: ("J3", "Локоть"), 4: ("J4", "Предплечье"), 5: ("J5", "Запястье"), 6: ("J6", "Захват")}
AX_FOLDER = {1: "1_Ось_J1_основание_и_башня", 2: "2_Ось_J2_верхнее_плечо", 3: "3_Ось_J3_локоть", 4: "4_Ось_J4_предплечье", 5: "5_Ось_J5_запястье", 6: "6_Ось_J6_захват"}
UNPLACED = {1: ["ESTOP_TOP", "ESTOP_BOTTOM", "connectors_4_alu_profiles"], 2: ["J2_cover"], 4: ["J4_limiter"]}
CUT = {1: ["J1_turret_rework_blocker_A_turret_end", "J1_turret_rework_blocker_B_arm_end"], 2: ["Upper_arm_A_long_end", "Upper_arm_B_short_end"]}
# ---------- индекс STL ----------
idx = {}
for dp, dn, fn in os.walk(R3 + "/CAD/STL/printed_parts"):
    for f in fn:
        if f.lower().endswith(".stl"): idx.setdefault(os.path.splitext(f)[0].lower(), os.path.join(dp, f))
# ---------- папки печати ----------
if os.path.isdir(PRINT_ROOT): shutil.rmtree(PRINT_ROOT)
manifest = {}
for ax in range(1, 7):
    folder = PRINT_ROOT + "/" + AX_FOLDER[ax]; os.makedirs(folder)
    rows = []
    for e in D["axes"][str(ax)]["parts"]:
        if not e["printed"]: continue
        src = idx.get(e["key"].lower())
        rows.append(dict(key=e["key"], qty=e["qty"], placed=True, src=src))
    for k in UNPLACED.get(ax, []): rows.append(dict(key=k, qty=1, placed=False, src=idx.get(k.lower())))
    lines = []
    for r in rows:
        if not r["src"]: lines.append("НЕТ ФАЙЛА: %s" % r["key"]); continue
        nm = "%s_ПЕЧАТЬ_%s%s%s.stl" % (AX_NAME[ax][0], r["key"], ("_x%d" % r["qty"]) if r["qty"] > 1 else "", "" if r["placed"] else "_НЕ_В_МОДЕЛИ")
        shutil.copy(r["src"], folder + "/" + nm); r["file"] = nm
        lines.append("%s | %s | %d шт | %s%s" % (nm, P_RU.get(r["key"], r["key"]), r["qty"], "TPU 95A (гибкий)" if r["key"].startswith("ee_pad") else "PETG", "" if r["placed"] else " | НЕ размещена в 3D-модели (доп. деталь PAROL6)"))
    for k in CUT.get(ax, []):
        if idx.get(k.lower()):
            os.makedirs(folder + "/для_малого_стола_печати", exist_ok=True)
            shutil.copy(idx[k.lower()], folder + "/для_малого_стола_печати/%s_ПЕЧАТЬ_%s.stl" % (AX_NAME[ax][0], k))
    open(folder + "/ЧТО_ПЕЧАТАТЬ_ось_%s.txt" % AX_NAME[ax][0], "w", encoding="utf-8").write(
        "ОСЬ %s: %s. ВСЕ ФАЙЛЫ В ЭТОЙ ПАПКЕ ДЛЯ 3D-ПЕЧАТИ.\nМатериал по умолчанию PETG, накладки только TPU 95A. Суффикс _xN = количество экземпляров.\n\n" % (AX_NAME[ax][0], AX_NAME[ax][1]) + "\n".join(lines) + "\n" +
        ("\nПапка 'для_малого_стола_печати': те же детали, разрезанные на части для небольшого стола принтера (вместо целых, склеивать эпоксидкой).\n" if ax in CUT else ""))
    manifest[ax] = rows
open(PRINT_ROOT + "/README.txt", "w", encoding="utf-8").write("3D-ПЕЧАТЬ: 6 папок по осям PAROL6 (снизу вверх: J1 … J6). Во всех папках только детали для печати. Покупные детали в этих папках не лежат: смотри инструкцию PDF.\n")
print("PRINT FOLDERS OK", {a: len(r) for a, r in manifest.items()})

# ---------- PDF ----------
def hdr(canvas, doc):
    canvas.saveState(); canvas.setFont("F", 8); canvas.setFillColor(colors.grey)
    canvas.drawString(15 * mm, 8 * mm, "PAROL6: инструкция по сборке. Оранжевый цвет на фото = пластик для 3D-печати, серо-синий = покупные детали.")
    canvas.drawRightString(195 * mm, 8 * mm, "стр. %d" % doc.page); canvas.setFillColor(ORANGE); canvas.rect(15 * mm, 285 * mm, 8 * mm, 3 * mm, fill=1, stroke=0)
    canvas.restoreState()
doc = BaseDocTemplate(PDF, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=15 * mm, title="PAROL6: инструкция по сборке", author="GEC")
doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(15 * mm, 15 * mm, 180 * mm, 270 * mm, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=hdr)])
E = []
def img(path, w, h=None):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize(); h = h or w * ih / iw
    return Image(path, width=w, height=h)
def tag(text, color, w=44 * mm):
    t = Table([[Paragraph("<font color='white'>%s</font>" % text, S["white"])]], colWidths=[w]); t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), color), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)])); return t
# обложка
E += [Spacer(1, 30 * mm), Paragraph("PAROL6", S["title"]), Paragraph("Инструкция по сборке", st("t2", fn="FB", fontSize=22, leading=26)), Spacer(1, 6 * mm),
      Paragraph("Шестиосевой настольный манипулятор. Версия документа от 18.11.2026. Оси описаны снизу вверх: J1 (основание и башня), J2, J3, J4, J5, J6 (захват).", S["body"]), Spacer(1, 8 * mm)]
leg = Table([[tag("ПЛАСТИК ДЛЯ 3D-ПЕЧАТИ", ORANGE, 70 * mm), Paragraph("Оранжевые детали на всех фото: печатаются на 3D-принтере (PETG; накладки захвата из гибкого TPU 95A).", S["body"])],
             [tag("ПОКУПНЫЕ ДЕТАЛИ", STEEL, 70 * mm), Paragraph("Серо-синие детали на фото: моторы, редукторы, ремни, подшипники, датчики, выключатели, винты, гайки.", S["body"])],
             [tag("СЕРЫЙ (светлый)", colors.Color(0.7, 0.7, 0.74), 70 * mm), Paragraph("Остальной робот: показан для ориентира, где находится текущая ось.", S["body"])]], colWidths=[72 * mm, 108 * mm])
leg.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])); E += [leg, Spacer(1, 6 * mm), img(MR + "/overview.png", 150 * mm), PageBreak()]
# общие сведения
tot = {a: (sum(1 for r in manifest[a]), sum(r["qty"] for r in manifest[a])) for a in manifest}
E += [Paragraph("1. Как пользоваться инструкцией", S["h1"]),
      Paragraph("Для каждой оси (J1…J6) дано: общий вид с выделенной осью, разнесённый вид, список деталей для 3D-печати с фото, список покупных деталей с фото и количеством, порядок сборки. Все детали на фото каждой оси сгруппированы по цвету: оранжевый только пластик для печати, серо-синий только покупное.", S["body"]),
      Paragraph("Печатайте файлы из папки <b>3D-печать</b>: в ней шесть папок по осям, в каждой лежат только пластиковые детали этой оси и файл-список ЧТО_ПЕЧАТАТЬ. В имени каждого файла есть слово ПЕЧАТЬ и номер оси.", S["body"]),
      Paragraph("Рекомендации по печати (общие): материал PETG, высота слоя 0,2 мм, периметров 3–4, заполнение по ситуации (корпуса с нагрузкой и валы плотнее, крышки лёгкие). Накладки на губки захвата печатать только мягким TPU 95A на малой скорости. Валы J1 и J2 и шкивы печатать с повышенной плотностью. Точные параметры по каждой детали см. официальную документацию PAROL6 (Source Robotics), здесь они не дублируются.", S["body"]),
      Paragraph("Порядок описания в этой инструкции совпадает с порядком сборки: сначала J1, затем J2, и так до захвата. Перед установкой каждой оси убедитесь, что предыдущая ось вращается легко и без люфта.", S["body"]), Spacer(1, 4 * mm), Paragraph("Карта осей", S["h2"]), img(MR + "/axis_map.png", 140 * mm)]
rows = [["Папка печати", "Ось", "Файлов", "Деталей всего"]] + [[AX_FOLDER[a], "%s: %s" % AX_NAME[a], str(tot[a][0]), str(tot[a][1])] for a in range(1, 7)]
t = Table(rows, colWidths=[78 * mm, 52 * mm, 22 * mm, 28 * mm]); t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "F", 9), ("FONT", (0, 0), (-1, 0), "FB", 9), ("BACKGROUND", (0, 0), (-1, 0), ORANGE), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey)]))
E += [Spacer(1, 3 * mm), Paragraph("Папки 3D-печати", S["h2"]), t, PageBreak()]
from manual_extra import bolts_legend, axis_bolts, bolt_drawing
import bolt_palette as BP
RSCR = json.load(open(R3 + "/tools/screw_final.json", encoding="utf-8"))
E += bolts_legend(S, D, RSCR)
# шаги сборки
def steps(ax, mine):
    hw = {k: v for k, v in ((e["key"], e) for e in mine if not e["printed"])}
    pr = [e for e in mine if e["printed"]]
    def grp(pred): return [e for e in mine if not e["printed"] and pred(e["key"])]
    out = ["Напечатайте и очистите все оранжевые детали этой оси (таблица ниже). Проверьте отверстия под винты и посадочные места подшипников, при необходимости обработайте надфилем."]
    bear = grp(lambda k: k.startswith("bearing")); mot = grp(lambda k: k.startswith(("motor", "gearbox", "ee_servo"))); belt = grp(lambda k: k.startswith(("belt", "pulley", "coupler")))
    sens = grp(lambda k: k.startswith(("sensor", "ee_vl53")))
    def near(e):
        n = sorted(e["near"].items(), key=lambda x: -x[1]); return (" (рядом с деталью «%s»)" % P_RU.get(n[0][0], n[0][0])) if n else ""
    if bear: out.append("Подшипники: " + "; ".join("%s ×%d%s" % (hw_name(e["key"])[0], e["qty"], near(e)) for e in bear) + ". Запрессовывайте ровно, без перекоса.")
    if mot: out.append("Моторы и редукторы: " + "; ".join("%s ×%d%s" % (hw_name(e["key"])[0], e["qty"], near(e)) for e in mot) + ". Моторы крепятся винтами M3 к печатному держателю, редукторы соединяются с валом через муфту или шкив.")
    if belt: out.append("Шкивы, муфты и ремни: " + "; ".join("%s ×%d" % (hw_name(e["key"])[0], e["qty"]) for e in belt) + ". Натяжение ремня проверьте после установки, шкивы фиксируются установочными винтами.")
    if sens: out.append("Датчики и концевые выключатели: " + "; ".join("%s ×%d%s" % (hw_name(e["key"])[0], e["qty"], near(e)) for e in sens) + ". Проверьте срабатывание вручную до установки крышки.")
    out.append("Электрика: провода от моторов и датчиков проложите во внутренних каналах, не допускайте натяжения в крайних положениях оси; разъёмы по схеме платы управления PAROL6.")
    covers = [e for e in pr if any(w in e["key"].lower() for w in ("cover", "lid"))]
    if covers: out.append("Крышки: " + ", ".join(P_RU.get(e["key"], e["key"]) for e in covers) + ". Закрепляйте крышки после проверки движения оси.")
    scr = sum(e["qty"] for e in mine if not e["printed"] and hw_name(e["key"])[1] == "Крепёж")
    out.append("Крепёж: всего %d винтов, гаек и шайб на эту ось (перечень в таблице крепежа). Не перетягивайте винты в пластик." % scr)
    out.append("Прокрутите ось рукой по всему ходу: вращение должно быть плавным, без заеданий. Затем присоединяйте следующую ось.")
    return out
for ax in range(1, 7):
    ent = D["axes"][str(ax)]; mine = ent["parts"]
    code, name = AX_NAME[ax]
    band = Table([[Paragraph("ОСЬ %s: %s" % (code, name.upper()), st("bn", fn="FB", fontSize=18, leading=22, textColor=colors.white))]], colWidths=[180 * mm])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), DARK), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    nprint = sum(e["qty"] for e in mine if e["printed"]); nhw = sum(e["qty"] for e in mine if not e["printed"])
    E += [band, Spacer(1, 3 * mm), Paragraph("Папка для печати: <b>3D-печать/%s</b>. Пластиковых деталей: %d, покупных деталей: %d." % (AX_FOLDER[ax], nprint, nhw), S["body"]), Spacer(1, 2 * mm)]
    E += [img(MR + "/" + ent["assembled"], 150 * mm), Paragraph("Ось %s в сборе. Оранжевое = пластик для 3D-печати, серо-синее = покупные детали, светло-серое = остальной робот." % code, S["small"]), Spacer(1, 3 * mm),
          img(MR + "/" + ent["exploded"], 150 * mm), Paragraph("Разнесённый вид оси %s: все детали по отдельности." % code, S["small"]), PageBreak()]
    # печатные
    E += [Spacer(1, 2 * mm), tag("ДЕТАЛИ ДЛЯ 3D-ПЕЧАТИ", ORANGE, 70 * mm), Spacer(1, 1 * mm)]
    rows = [[Paragraph("Фото", S["cellb"]), Paragraph("Деталь", S["cellb"]), Paragraph("Файл в папке печати", S["cellb"]), Paragraph("Шт.", S["cellb"]), Paragraph("Материал", S["cellb"])]]
    prs = [r for r in manifest[ax]]
    for r in prs:
        th = D["parts"].get("%s|1" % r["key"]); im = img(MR + "/" + th, 22 * mm, 22 * mm) if th else ""
        mat = "TPU 95A (гибкий)" if r["key"].startswith("ee_pad") else "PETG"
        note = "" if r["placed"] else "<br/><font color='#B03000'>не размещена в 3D-модели, доп. деталь PAROL6</font>"
        rows.append([im, Paragraph("<b>%s</b><br/><font size=7 color='#666666'>%s</font>%s" % (P_RU.get(r["key"], r["key"]), r["key"], note), S["cell"]), Paragraph(r.get("file", "нет файла"), st("fs", fontSize=7, leading=8.5)), Paragraph(str(r["qty"]), S["cell"]), Paragraph(mat, S["cell"])])
    t = Table(rows, colWidths=[24 * mm, 68 * mm, 56 * mm, 10 * mm, 22 * mm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.Color(1, 0.88, 0.7)), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBEFORE", (0, 1), (0, -1), 3, ORANGE)]))
    E += [t, PageBreak()]
    # покупные
    E += [Paragraph("Ось %s: покупные и механические детали" % code, S["h2"]), tag("ПОКУПНЫЕ ДЕТАЛИ", STEEL, 70 * mm), Spacer(1, 1 * mm)]
    hw_by = collections.defaultdict(list)
    for e in mine:
        if e["printed"]: continue
        if BP.norm(e["key"]): continue
        nm, cat = hw_name(e["key"]); hw_by[cat].append((nm, e))
    for cat in CATS:
        if cat not in hw_by: continue
        rows = [[Paragraph(cat, S["cellb"]), "", "", ""]]
        for nm, e in sorted(hw_by[cat], key=lambda x: x[0]):
            th = D["parts"].get("%s|0" % e["key"]); im = img(MR + "/" + th, 22 * mm, 22 * mm) if th else ""
            nr = ""
            if e["near"] and cat != "Крепёж": nr = "рядом: " + ", ".join(P_RU.get(k, k) for k, _ in sorted(e["near"].items(), key=lambda x: -x[1])[:2])
            rows.append([im, Paragraph("<b>%s</b>" % nm, S["cell"]), Paragraph(nr, S["small"]), Paragraph("%d шт." % e["qty"], S["cellb"])])
        t = Table(rows, colWidths=[22 * mm, 86 * mm, 52 * mm, 20 * mm], repeatRows=1)
        t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.82, 0.87, 0.94)), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBEFORE", (0, 1), (0, -1), 3, STEEL)]))
        E += [t, Spacer(1, 2 * mm)]
    E += [PageBreak()] + axis_bolts(S, ax, ent, D, RSCR, P_RU, img, AX_NAME)[:-1] + [PageBreak(), Paragraph("Порядок сборки оси %s" % code, S["h2"])]
    for i, s_ in enumerate(steps(ax, mine), 1): E += [Paragraph("<b>%d.</b> %s" % (i, s_), S["body"])]
    E += [Spacer(1, 2 * mm), Paragraph("Порядок составлен по составу узла в 3D-модели. Для точных операций (какой винт куда) сверяйтесь с моделью в Blender и официальной инструкцией PAROL6.", S["small"]), PageBreak()]
# приложения
from manual_extra import screws_section, electric_section, base_section
E += screws_section(S, P_RU)
_el, CABLE_LEN = electric_section(S, P_RU); E += _el
E += base_section(S)
E += [Paragraph("Приложение А. Прочие мелкие детали, которых нет в модели", S["h1"]),
      Paragraph("Актуальные статусы заказа смотри в файле PAROL6_BOM_2026-11-18.xlsx.", S["body"])]
rows = [["Позиция", "Кол-во", "Где применяется"], ["Натяжные подшипники 3×8×4 (693) и 3×10×4 (623)", "до 4", "Натяжители ремней J3, J4, J5 (модели подшипников есть в библиотеке, в сборке не размещены)"],
        ["Латунные вставки M3 и M4 под нагрев", "см. раздел «Крепёж»", "Печатные корпуса"], ["Фиксатор резьбы (синий), литиевая смазка", "по 1 тюбику", "Валы, шкивы, подшипники, шестерни"]]
from manual_extra import tbl
t = tbl(rows, [70, 30, 80], S, font=9)
E += [Spacer(1, 3 * mm), t, Spacer(1, 6 * mm), Paragraph("Приложение Б. Чек-лист перед запуском", S["h1"])]
for s_ in ["Все оси вращаются рукой плавно, без заеданий, винты не перетянуты.", "Ремни натянуты, шкивы закреплены установочными винтами, ремни не трутся о крышки.", "Концевые выключатели и индуктивные датчики срабатывают в нужных положениях.",
           "Провода уложены, не защемлены крышками и не натягиваются в крайних положениях.", "Аварийная кнопка отключает питание (проверить до включения двигателей).", "Первый запуск на малой скорости и токе, каждая ось по очереди."]:
    E += [Paragraph("☐ " + s_, S["body"])]
doc.build(E)
print("PDF OK", PDF, os.path.getsize(PDF) // 1024, "KB")
