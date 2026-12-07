import os, math, json
import cadquery as cq

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP"
STLD = BASE + "/STL/hardware"
for d in (STEPD, STLD, BASE + "/drawings_notes"):
    os.makedirs(d, exist_ok=True)

catalog = []

def save(name, shape, kind, note, frame):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{STLD}/{name}.stl", tolerance=0.05, angularTolerance=0.1)
    catalog.append(dict(name=name, kind=kind, note=note, frame=frame))
    print("saved", name)

# ---------------- NEMA17 motors: Z along shaft, origin on the front (mounting) face, body toward -Z
def nema17(L, shaft_len=24.0, name=None, note=""):
    s = 42.3
    body = cq.Workplane("XY").workplane(offset=-L).rect(s, s).extrude(L).edges("|Z").chamfer(3.0)
    pilot = cq.Workplane("XY").circle(11.0).extrude(2.0)
    shaft = cq.Workplane("XY").circle(2.5).extrude(shaft_len)
    flat = cq.Workplane("XY").workplane(offset=shaft_len - 14).center(2.5 + 0.0, 0).rect(1.0, 6.0, centered=(True, True)).extrude(14)  # D-срез
    shaft = shaft.cut(cq.Workplane("XY").workplane(offset=shaft_len - 14).center(2.5, 0).rect(1.0, 6.0).extrude(14))
    m = body.union(pilot).union(shaft)
    holes = cq.Workplane("XY").workplane(offset=-4.5).pushPoints([(15.5, 15.5), (-15.5, 15.5), (15.5, -15.5), (-15.5, -15.5)]).circle(1.5).extrude(4.5)
    m = m.cut(holes)
    return m

for L, nm, note in [(60, "motor_NEMA17_L60_42BYGH60-401S", "Мотор J1 и J2. Корпус 60 мм, вал Ø5×24 с лыской, пилот Ø22, 4×M3 на 31×31."),
                    (40, "motor_NEMA17_L40_17HS44-01", "Моторы J3, J4, J5. Корпус 40 мм."),
                    (23, "motor_NEMA17_L23_17HS4023", "Мотор J6. Корпус 23 мм.")]:
    save(nm, nema17(L), "motor", note, "Z вдоль вала, начало на фронтальной плоскости, корпус в -Z")

# ---------------- CM36 gearbox: Z along the shaft, origin on the motor-side mounting plane, gearbox extends +Z
def cm36(name="gearbox_CM36", total_len=32.5, shaft_out=18.5, plate=6.0):
    plate_b = cq.Workplane("XY").rect(42.0, 42.0).extrude(plate).edges("|Z").chamfer(3.0)
    # шаг 31 мм, 4 отверстия M3 под винты мотора
    plate_b = plate_b.cut(cq.Workplane("XY").pushPoints([(15.5, 15.5), (-15.5, 15.5), (15.5, -15.5), (-15.5, -15.5)]).circle(1.6).extrude(plate))
    # центрирующее гнездо Ø22 под пилот мотора
    plate_b = plate_b.cut(cq.Workplane("XY").circle(11.1).extrude(2.0))
    # входное отверстие Ø5 под вал
    plate_b = plate_b.cut(cq.Workplane("XY").circle(2.6).extrude(plate))
    body = cq.Workplane("XY").workplane(offset=plate).circle(18.0).extrude(total_len - plate)
    # 4×M3 на Ø28 на выходном фланце
    pts = [(14 * math.cos(math.radians(a)), 14 * math.sin(math.radians(a))) for a in (45, 135, 225, 315)]
    body = body.cut(cq.Workplane("XY").workplane(offset=total_len - 6).pushPoints(pts).circle(1.25).extrude(6))
    shaft = cq.Workplane("XY").workplane(offset=total_len).circle(4.0).extrude(shaft_out)
    # лыска на выходном валу НЕ моделируется: наличие уточнить у продавца, сделать по необходимости (D-срез ~0,5 мм)
    return plate_b.union(body).union(shaft)

save("gearbox_CM36_19-2_and_13-7", cm36(), "gearbox",
     "Редуктор CM36 (19,2:1 для J2 и J3, 13,7:1 для J6, корпус одинаковый). По данным из чертежей продавца: корпус Ø36, плита 42×42 с шагом 31, центр Ø22, выход Ø8 длиной 18,5, 4×M3 на Ø28. Толщина плиты 6 мм и центрирующий выступ на выходе взяты приблизительно, ПРОВЕРИТЬ по чертежу.",
     "Z вдоль вала, начало на плоскости крепления мотора, редуктор в +Z, выходной вал в +Z")

# ---------------- flange coupler Ø8 (hub + flange, 4 holes M4 on PCD 24, set screw hole)
def coupler(bore=8.0, flange_d=32.0, flange_t=4.0, hub_d=18.0, hub_l=14.0, pcd=24.0):
    fl = cq.Workplane("XY").circle(flange_d / 2).extrude(flange_t)
    hub = cq.Workplane("XY").workplane(offset=flange_t).circle(hub_d / 2).extrude(hub_l)
    m = fl.union(hub)
    m = m.cut(cq.Workplane("XY").circle(bore / 2).extrude(flange_t + hub_l))
    pts = [(pcd / 2 * math.cos(math.radians(a)), pcd / 2 * math.sin(math.radians(a))) for a in (0, 90, 180, 270)]
    m = m.cut(cq.Workplane("XY").pushPoints(pts).circle(2.25).extrude(flange_t))
    # стопорный винт M4 радиально в ступице
    m = m.cut(cq.Workplane("XZ").workplane(offset=0).center(0, flange_t + hub_l / 2).circle(2.0).extrude(-hub_d / 2))
    return m
save("coupler_flange_D8", coupler(), "coupler",
     "Жёсткая фланцевая муфта Ø8: фланец 4×Ø4,5 на окружности Ø24 (по отверстиям M4 в 42_pulley и держателе захвата), ступица с отверстием Ø8 и стопорным винтом. Габариты фланца и ступицы приблизительные: ПРОВЕРИТЬ по карточке продавца.",
     "Z вдоль вала; фланец z=0..4, ступица выше")

# ---------------- HTD3M metal pulleys
def htd3m_pulley(N, bore=5.0, belt_w=10.5):
    pitch_d = N * 3.0 / math.pi
    od = pitch_d - 0.762
    r = od / 2
    teeth = cq.Workplane("XY").circle(r).extrude(belt_w)
    # впадины зубьев
    groove_pts = [((r + 0.1) * math.cos(2 * math.pi * k / N), (r + 0.1) * math.sin(2 * math.pi * k / N)) for k in range(N)]
    teeth = teeth.cut(cq.Workplane("XY").pushPoints(groove_pts).circle(0.85).extrude(belt_w))
    fl_d = od + 3.0
    f1 = cq.Workplane("XY").circle(fl_d / 2).extrude(1.0)
    f2 = cq.Workplane("XY").workplane(offset=belt_w + 1.0).circle(fl_d / 2).extrude(1.0)
    body = teeth.translate((0, 0, 1.0)).union(f1).union(f2)
    hub_d = min(od - 1.0, 12.0) if N > 12 else 9.0
    hub = cq.Workplane("XY").workplane(offset=belt_w + 2.0).circle(hub_d / 2).extrude(6.0)
    body = body.union(hub)
    body = body.cut(cq.Workplane("XY").circle(bore / 2).extrude(belt_w + 8.0))
    body = body.cut(cq.Workplane("XZ").center(0, belt_w + 5.0).circle(1.5).extrude(-hub_d / 2))
    return body
for N in (12, 15):
    save(f"pulley_HTD3M_{N}T_bore5_w10", htd3m_pulley(N), "pulley",
         f"Шкив HTD3M {N} зубьев, отверстие Ø5, под ремень до 10 мм, фланцы, ступица со стопорным винтом M3. Зубья упрощены (круглые впадины).",
         "Z вдоль оси, z=0 с торца фланца, ступица выше")

# ---------------- belts: pitch geometry
def centre_for_length(L, r1, r2):
    lo, hi = abs(r2 - r1) + 1.0, L / 2.0
    for _ in range(200):
        C = (lo + hi) / 2
        phi = math.asin((r2 - r1) / C)
        Lc = 2 * C * math.cos(phi) + r1 * (math.pi - 2 * phi) + r2 * (math.pi + 2 * phi)
        if Lc > L:
            hi = C
        else:
            lo = C
    return (lo + hi) / 2

def belt(L, N1, N2, width=6.0, t=1.8):
    r1, r2 = N1 * 3.0 / (2 * math.pi), N2 * 3.0 / (2 * math.pi)
    if r1 > r2:
        r1, r2 = r2, r1
    C = centre_for_length(L, r1, r2)
    phi = math.asin((r2 - r1) / C)
    def profile(off):
        a1, a2 = r1 + off, r2 + off
        u = (-math.sin(phi), math.cos(phi))
        p1u = (a1 * u[0], a1 * u[1]); p2u = (C + a2 * u[0], a2 * u[1])
        p2l = (C + a2 * u[0], -a2 * u[1]); p1l = (a1 * u[0], -a1 * u[1])
        w = (cq.Workplane("XY").moveTo(*p1u).lineTo(*p2u).threePointArc((C + a2, 0), p2l).lineTo(*p1l).threePointArc((-a1, 0), p1u).close())
        return w.extrude(width)
    return profile(t / 2).cut(profile(-t / 2)), C, r1, r2

belts = [("belt_HTD3M-396-6_J1", 396, 15, 96), ("belt_HTD3M-342-6_J3", 342, 38, 42),
         ("belt_HTD3M-201-6_J4", 201, 12, 48), ("belt_HTD3M-246-6_J5", 246, 12, 48)]
belt_info = {}
for nm, L, n1, n2 in belts:
    b, C, r1, r2 = belt(L, n1, n2)
    belt_info[nm] = dict(length=L, teeth=[n1, n2], centre_distance=round(C, 2), pitch_r=[round(r1, 3), round(r2, 3)])
    save(nm, b, "belt", f"Ремень HTD3M длиной {L} мм ({L//3} зубьев), ширина 6 мм. Шкивы {n1}T и {n2}T. Межосевое расстояние {C:.2f} мм (по формуле длины ремня). Профиль упрощён, без зубьев. Начало: центр малого шкива, большой шкив на оси X.",
         "Z вдоль осей шкивов, малый шкив в начале координат, большой на (C, 0)")
json.dump(belt_info, open(BASE + "/drawings_notes/belts_geometry.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------------- bearings (simplified rings)
def ring(d, D, T):
    return cq.Workplane("XY").circle(D / 2).circle(d / 2).extrude(T)
bearings = [("bearing_NSK_HR32906J_30x47x12", 30, 47, 12, "Конический роликоподшипник NSK HR32906J (J3, J4, J5). Размеры 30×47×12 по стандартному ряду 32906, ПРОВЕРИТЬ по каталогу NSK."),
            ("bearing_NSK_HR32907J_35x55x14", 35, 55, 14, "Конический роликоподшипник NSK HR32907J (J1, J2). Размеры 35×55×14 по стандартному ряду 32907, ПРОВЕРИТЬ по каталогу NSK."),
            ("bearing_ball_693_3x8x4", 3, 8, 4, "Шариковый подшипник 3×8×4 (натяжители ремней)."),
            ("bearing_ball_623_3x10x4", 3, 10, 4, "Шариковый подшипник 3×10×4 (натяжители ремней).")]
for nm, d, D, T, note in bearings:
    save(nm, ring(d, D, T), "bearing", note, "Z вдоль оси, z=0..T")
axk = ring(35, 52, 2).translate((0, 0, 1)).union(ring(35, 52, 1)).union(ring(35, 52, 1).translate((0, 0, 3)))
save("bearing_AXK3552_with_washers_35x52x4", axk, "bearing", "Упорный игольчатый подшипник AXK3552 с двумя шайбами, 35×52×4 мм.", "Z вдоль оси, z=0..4")

# ---------------- screws ISO 4762 + countersunk + low head
HEAD = {2: (3.8, 2.0, 1.5), 3: (5.5, 3.0, 2.5), 4: (7.0, 4.0, 3.0)}
def screw(d, L, head=None):
    hd, hk, hs = HEAD[d]
    if head == "low":
        hk = 2.0
    if head == "csk":
        hd = 6.0
        hk = 1.7
        h = cq.Workplane("XY").circle(hd / 2).workplane(offset=hk).circle(0.01).loft().mirror("XY")  # конус вниз
        h = cq.Workplane("XY").workplane(offset=-hk).circle(d / 2).workplane(offset=hk).circle(hd / 2).loft()
        sh = cq.Workplane("XY").workplane(offset=-L).circle(d / 2).extrude(L - hk)
        s = h.union(sh)
    else:
        h = cq.Workplane("XY").circle(hd / 2).extrude(hk)
        sh = cq.Workplane("XY").workplane(offset=-L).circle(d / 2).extrude(L)
        s = h.union(sh)
        s = s.cut(cq.Workplane("XY").workplane(offset=hk - 1.5).polygon(6, hs / math.cos(math.radians(30))).extrude(1.5))
    return s
sc_list = [(2, 10, None), (3, 6, None), (3, 8, None), (3, 8, "low"), (3, 12, None), (3, 14, None), (3, 15, "csk"), (3, 16, None), (3, 25, None), (3, 35, None),
           (4, 10, None), (4, 14, None), (4, 16, None), (4, 50, None)]
for d, L, h in sc_list:
    nm = f"screw_M{d}x{L}" + ("_" + h if h else "")
    save(nm, screw(d, L, h), "screw", f"Винт M{d}×{L} ISO 4762" + (", головка " + h if h else "") + ". Резьба не моделируется.", "Z вдоль винта; низ головки z=0, стержень в -Z")

json.dump(catalog, open(BASE + "/hardware_catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("components:", len(catalog))
