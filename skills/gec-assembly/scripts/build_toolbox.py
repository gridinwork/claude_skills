# -*- coding: utf-8 -*-
"""Собирает toolbox.json из: набора владельца (крепёж в наличии), hardware_catalog.json, папки STL/hardware. Запуск: python -X utf8 build_toolbox.py"""
import json, os, re, glob

STL = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
CAT = "G:/GEC/PAROL/3D/CAD/hardware_catalog.json"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "toolbox.json")
items = {}

def ensure_rnd40():
    """Модель круглого винта M3x40 (голова Ø6x2 + стержень Ø3x40) - в папке STL её не было, подставлялся винт другого типа."""
    fn = STL + "screw_M3x40_rnd.stl"
    if not os.path.exists(fn):
        import numpy as np, trimesh
        m = trimesh.creation.revolve(np.array([(0, 2), (3.0, 2), (3.0, 0), (1.5, 0), (1.5, -40), (0, -40)], float), sections=40); m.export(fn)
    return "screw_M3x40_rnd.stl"
ensure_rnd40()

def add(id, cat, name, dims, stl=None, stock=None, src="оценка", note="", use=None):
    """stock: 'в наличии' | 'нет в наличии' | 'не подтверждено'; qty - число, если известно; src: замер владельца | стандарт | оценка | чертёж продавца"""
    items[id] = dict(id=id, category=cat, name=name, dims=dims, stl=(STL + stl if stl and os.path.exists(STL + stl) else None), stock=stock or "не подтверждено", qty=None, source=src, note=note, use=use or {})

# ------------------------------------------------------------ крепёж в наличии у владельца (сообщение 23.11.2026), шлиц - крест
for T in (6, 8, 10.5, 15):
    n = ("%g" % T).replace(".5", "")
    add("screw_M3_csk_%s" % ("%g" % T), "screw", "Винт M3 потай 90°, резьба %g мм" % T,
        dict(d=3.0, thread_len=T, total_len=T + 1.5, head="csk90", head_d=6.0, head_h=1.5, drive="PH"), "screw_M3x%s_csk.stl" % n, "в наличии", "замер владельца",
        "потайная головка заподлицо", dict(hole="csk"))
for L in (12, 20, 25, 35):
    add("screw_M3_rnd_%d" % L, "screw", "Винт M3 круглая головка, длина %d мм" % L,
        dict(d=3.0, thread_len=L, total_len=L + 2.0, head="round", head_d=6.0, head_h=2.0, drive="PH"), "screw_M3x%d_rnd.stl" % L, "в наличии", "замер владельца", "", dict(hole="cbore"))
add("screw_M3_rnd_40", "screw", "Винт M3 круглая головка, 40 мм (есть, но не используется)", dict(d=3.0, thread_len=40, total_len=42.0, head="round", head_d=6.0, head_h=2.0, drive="PH"), "screw_M3x40_rnd.stl", "в наличии", "замер владельца", "не используется в моделях")
add("insert_M3_brass_3p6x4", "insert", "Латунная вставка M3 (heat-set), накатка Ø3,6×4", dict(d_out=3.6, length=4.0, thread="M3"), "insert_M3_brass_3p6x4.stl", "в наличии", "замер владельца",
    "отверстие под вставку Ø3,6, глубина 10 мм (ниже уходит выдавленный пластик); паяльником", dict(hole="insert"))
add("nut_M3_hex", "nut", "Гайка M3 шестигранная, 5,5 под ключ, толщина 2,4", dict(thread="M3", af=5.5, thickness=2.4), "nut_M3_hex.stl", "в наличии", "стандарт", "для карманов/впаивания в пластик", dict(hole="nut_pocket"))
add("grub_M3x4", "screw", "Установочный винт M3×4", dict(d=3.0, total_len=4.0, head="none"), "grub_M3x4.stl", "не подтверждено", "стандарт", "стопор шкивов и муфт", dict(hole="insert"))
add("grub_M4x6", "screw", "Установочный винт M4×6", dict(d=4.0, total_len=6.0, head="none"), "grub_M4x6.stl", "нет в наличии", "стандарт", "у владельца M4 нет")
# винты, которых у владельца нет: оставлены в каталоге с пометкой (модель могла их использовать раньше)
for fn in sorted(glob.glob(STL + "screw_M*.stl")):
    b = os.path.basename(fn)[:-4]
    m = re.match(r"screw_M(\d)x([\d.]+)$", b)
    if not m: continue
    d, L = int(m.group(1)), float(m.group(2)); iid = "screw_M%d_std_%g" % (d, L)
    if d == 3 and L in (6, 8, 10.5, 15, 12, 20, 25, 35, 40) and False: continue
    add(iid, "screw", "Винт M%d×%g (прежние модели; шестигранное углубление DIN 912)" % (d, L), dict(d=float(d), thread_len=L, total_len=L, head="socket", head_d=1.5 * d, head_h=float(d)), os.path.basename(fn),
        "нет в наличии" if (d != 3 or True) else "не подтверждено", "стандарт", "НЕ из набора владельца: заменить на винт из набора (см. suggest_screw)", dict(hole="cbore"))

# ------------------------------------------------------------ покупные компоненты (замеры владельца и каталог проекта)
add("motor_NEMA17_L23_17HS4023", "motor", "NEMA17 L23 (17HS4023), J6", dict(body=42.3, length=23.0, chamfer=3.0, pilot_d=22.0, pilot_h=2.0, shaft_d=5.0, shaft_len=24.0, holes="4×M3 на 31×31", hole_depth=4.5, mass_kg=0.20), "motor_NEMA17_L23_17HS4023.stl", "в наличии", "чертёж продавца", "разъём JST-PH 4P сзади сбоку; размеры гнезда оценочные", dict(pocket="motor"))
add("motor_NEMA17_L40_17HS44-01", "motor", "NEMA17 L40 (17HS44-01), J3-J5", dict(body=42.3, length=40.0, chamfer=3.0, pilot_d=22.0, pilot_h=2.0, shaft_d=5.0, shaft_len=24.0, holes="4×M3 на 31×31", hole_depth=4.5, mass_kg=0.28), "motor_NEMA17_L40_17HS44-01.stl", "в наличии", "чертёж продавца", "разъём JST-PH 4P", dict(pocket="motor"))
add("motor_NEMA17_L60_42BYGH60-401S", "motor", "NEMA17 L60 (42BYGH60-401S), J1/J2", dict(body=42.3, length=60.0, chamfer=3.0, pilot_d=22.0, pilot_h=2.0, shaft_d=5.0, shaft_len=24.0, holes="4×M3 на 31×31", hole_depth=4.5, mass_kg=0.45), "motor_NEMA17_L60_42BYGH60-401S.stl", "не подтверждено", "чертёж продавца", "по списку закупки: 2 шт. нужно купить", dict(pocket="motor"))
add("gearbox_CM36_19-2_and_13-7", "gearbox", "Редуктор CM36 19,2:1 / 13,7:1", dict(flange=41.9, flange_thk=3.9, ring_d=35.9, boss_d=21.8, shaft_d=7.9, out_holes="4×M3 на 20×20 (замер владельца)", body_d=36.0, mass_kg=0.25), "gearbox_CM36_19-2_and_13-7.stl", "в наличии", "замер владельца", "2 шт. 19,2:1 (J2, J3); для J6 вероятно 13,7:1", dict(pocket="gearbox"))
add("coupler_flange_D8", "coupler", "Муфта фланцевая Ø8", dict(flange_d=32.0, flange_t=3.0, hub_d=16.0, hub_h=10.0, bore=8.0, note="замер владельца; в модели прежние значения"), "coupler_flange_D8.stl", "в наличии", "замер владельца", "реальные размеры владелец обещал уточнить фото", dict(pocket="coupler"))
for N in (12, 15):
    add("pulley_HTD3M_%dT_bore5_w10" % N, "pulley", "Шкив HTD3M %dT, отверстие Ø5, ремень до 10 мм" % N, dict(teeth=N, bore=5.0, belt_w=10.0, pitch=3.0, set_screw="M3"), "pulley_HTD3M_%dT_bore5_w10.stl" % N, "в наличии", "чертёж продавца", "стопорный винт M3")
for L, nm in ((396, "J1"), (342, "J3"), (201, "J4"), (246, "J5")):
    add("belt_HTD3M-%d-6_%s" % (L, nm), "belt", "Ремень HTD3M %d мм, ширина 6, %s" % (L, nm), dict(length=float(L), width=6.0, pitch=3.0), "belt_HTD3M-%d-6_%s.stl" % (L, nm), "в наличии" if L in (396, 246) else "не подтверждено", "чертёж продавца")
for nm, od, idd, b, st in (("NSK_HR32906J_30x47x12", 47.0, 30.0, 12.0, "в наличии"), ("NSK_HR32907J_35x55x14", 55.0, 35.0, 14.0, "в наличии"), ("AXK3552_35x52x4", 52.0, 35.0, 4.0, "не подтверждено"),
                           ("ball_693_3x8x4", 8.0, 3.0, 4.0, "в наличии"), ("ball_623_3x10x4", 10.0, 3.0, 4.0, "не подтверждено")):
    fn = "bearing_" + nm + ".stl"
    add("bearing_" + nm, "bearing", "Подшипник " + nm.replace("_", " "), dict(od=od, id=idd, width=b), fn if os.path.exists(STL + fn) else None, st, "стандарт", "", dict(seat="bearing"))
add("sensor_limit_switch_ZW12-3", "sensor", "Концевик ZW12-3 (J2/J3/J5)", dict(), None, "в наличии", "оценка", "механический")
add("sensor_inductive_GX-F8A_NPN_NO", "sensor", "Индуктивный GX-F8A NPN NO 23×8×7,4", dict(l=23.0, w=8.0, h=7.4), None, "не подтверждено", "чертёж продавца", "купить")
add("motor_plug_JST_L40", "connector", "Штекер мотора JST-PH 4P (L40)", dict(width=14.6, depth=18.2, length=33.3), "motor_plug_JST_L40.stl", "в наличии", "оценка", "размеры оценочные по фото с линейкой")
add("servo_MG90S", "servo", "Серво MG90S с обратной связью", dict(w=22.8, tab_w=32.5), "ee_servo_MG90_feedback.stl", "в наличии", "оценка", "захват")
add("magnet_10x4", "other", "Магнит Ø10×4 (ТИ-64)", dict(d=10.0, h=4.0), None, "не подтверждено", "оценка")

# ------------------------------------------------------------ правила отверстий (формулы по профилю допусков: см. asm_toolbox.hole_for)
rules = dict(
    through_hole="d + 2*fit('slide') + 0.1   (обычный профиль: M3 -> 3,4)",
    csk="зенковка 90°: Ø головки + 0,3, проход как through_hole",
    cbore="цековка: Ø головки + 0,4, глубина = высота головки + 0,2; проход as through_hole",
    insert="Ø вставки (правило владельца: Ø3,6, глубина 10 мм при вставке длиной 4); профиль меняет Ø на ±0,1",
    nut_pocket="шестигранник: 'под ключ' + 2*fit('slide'); глубина = толщина + 0,3",
    bearing_seat="Ø = наружный + 2*fit('press'); глубина = ширина + 0,2",
    motor_pocket="сторона = корпус + 2*fit('motor') (обычный: 43,3 мм)",
)
json.dump(dict(version=1, owner_rule="Крепёж: только M3 (потай 6/8/10,5/15 и круглая головка 12/20/25/35), вставки M3 Ø3,6×4, гайки M3; M2/M4/M5 нет.", rules=rules, items=items), open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("toolbox.json", len(items), "позиций; по категориям:", {c: sum(1 for x in items.values() if x["category"] == c) for c in sorted({x["category"] for x in items.values()})})
