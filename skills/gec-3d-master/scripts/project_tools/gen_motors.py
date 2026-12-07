# NEMA17 с гнездом разъёма (по фото владельца 23.11.2026, US-17HS4401 и др.).
# Система: Z вдоль вала, начало на фронтальной (монтажной) плоскости, корпус в -Z.
# Гнездо (JST-PH, 4 провода) на стороне +Y в задней части корпуса, ответный штекер надевается наружу (+Y), провода уходят вверх и загибаются к задней крышке (-Z).
# Размеры гнезда ОЦЕНОЧНЫЕ (линейка на фото): ПРОВЕРИТЬ штангенциркулем.
import os, math, json
import cadquery as cq

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP"
STLD = BASE + "/STL/hardware"
S = 42.3                      # сторона корпуса
HALF = S / 2

# ---- размеры гнезда и штекера (оценка по фото с линейкой) ----
CN_W = 14.0                   # ширина гнезда вдоль стороны
CN_H = 6.0                    # размер по оси мотора
CN_OUT = 5.0                  # выступ гнезда над боковой плоскостью корпуса
CN_Z_FROM_REAR = 1.5          # начало гнезда от задней плоскости (по оси)
TAB_OUT = 3.0                 # выступ задней крышки-«ушка» под гнездо
TAB_W = 15.0
TAB_T = 3.0
PLUG_W = 14.5
PLUG_H = 6.5
PLUG_OUT = 8.5                # корпус штекера над гнездом
WIRE_D = 1.3
WIRE_OUT = 6.0                # провод выходит вверх от штекера
WIRE_BACK = 30.0              # затем загиб к задней стороне
KEEP_OUT = 22.0               # зона свободного места от боковой плоскости корпуса (15-20 мм по требованию владельца + запас)
KEEP_W = 17.0                 # ширина зоны
KEEP_Z_BACK = 18.0            # зона изгиба провода позади мотора (предупреждение)

def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))

def nema17(L, shaft_len=24.0):
    body = cq.Workplane("XY").workplane(offset=-L).rect(S, S).extrude(L).edges("|Z").chamfer(3.0)
    pilot = cq.Workplane("XY").circle(11.0).extrude(2.0)
    shaft = cq.Workplane("XY").circle(2.5).extrude(shaft_len)
    shaft = shaft.cut(cq.Workplane("XY").workplane(offset=shaft_len - 14).center(2.5, 0).rect(1.0, 6.0).extrude(14))
    m = body.union(pilot).union(shaft)
    holes = cq.Workplane("XY").workplane(offset=-4.5).pushPoints([(15.5, 15.5), (-15.5, 15.5), (15.5, -15.5), (-15.5, -15.5)]).circle(1.5).extrude(4.5)
    m = m.cut(holes)
    zr = -L                                              # задняя плоскость
    tab = box(-TAB_W / 2, TAB_W / 2, HALF - 1.0, HALF + TAB_OUT, zr, zr + TAB_T)           # ушко задней крышки
    hdr = box(-CN_W / 2, CN_W / 2, HALF - 1.0, HALF + CN_OUT, zr + CN_Z_FROM_REAR, zr + CN_Z_FROM_REAR + CN_H)  # гнездо
    hdr = hdr.cut(box(-CN_W / 2 + 1.2, CN_W / 2 - 1.2, HALF + CN_OUT - 3.0, HALF + CN_OUT + 0.1, zr + CN_Z_FROM_REAR + 1.2, zr + CN_Z_FROM_REAR + CN_H - 1.2))  # колодец гнезда
    return m.union(tab).union(hdr)

def plug(L):
    zr = -L
    z0 = zr + CN_Z_FROM_REAR + (CN_H - PLUG_H) / 2
    y0 = HALF + CN_OUT - 3.0                                     # штекер входит в колодец на 3 мм
    p = box(-PLUG_W / 2, PLUG_W / 2, y0, y0 + PLUG_OUT + 3.0, z0, z0 + PLUG_H)
    zc = z0 + PLUG_H / 2
    ytop = y0 + PLUG_OUT + 3.0
    wires = None
    for i in range(4):
        x = (i - 1.5) * 3.0
        w = (cq.Workplane("XZ").workplane(offset=-ytop).center(x, zc).circle(WIRE_D / 2).extrude(-WIRE_OUT))   # вверх по +Y
        yb = ytop + WIRE_OUT
        w = w.union(cq.Workplane("XY").workplane(offset=zc).center(x, yb).circle(WIRE_D / 2).extrude(0.01))
        back = cq.Workplane("XY").workplane(offset=zc - WIRE_BACK).center(x, yb).circle(WIRE_D / 2).extrude(WIRE_BACK)
        corner = cq.Workplane("XY").sphere(WIRE_D / 2).translate((x, yb, zc))
        w = w.union(back).union(corner)
        wires = w if wires is None else wires.union(w)
    return p, wires

catalog_notes = {}
def save(name, shape):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{STLD}/{name}.stl", tolerance=0.05, angularTolerance=0.1)
    print("saved", name)

MOTORS = [(60, "motor_NEMA17_L60_42BYGH60-401S", "Мотор J1 и J2. Корпус 60 мм, вал Ø5×24 с лыской, пилот Ø22, 4×M3 на 31×31. С гнездом разъёма (JST-PH 4P, 14×6, выступ 5 мм) на стороне +Y сзади и ушком крышки."),
          (40, "motor_NEMA17_L40_17HS44-01", "Моторы J3, J4, J5 (US-17HS4401). Корпус 40 мм. С гнездом разъёма сзади на стороне +Y."),
          (23, "motor_NEMA17_L23_17HS4023", "Мотор J6. Корпус 23 мм. С гнездом разъёма сзади на стороне +Y.")]
for L, nm, note in MOTORS:
    save(nm, nema17(L))
    p, w = plug(L)
    save(f"motor_plug_JST_L{L}", p.union(w))
    catalog_notes[nm] = note

# обновить описания в каталоге (остальное не трогаем)
cp = BASE + "/hardware_catalog.json"
try:
    cat = json.load(open(cp, encoding="utf-8"))
    for c in cat:
        if c.get("name") in catalog_notes:
            c["note"] = catalog_notes[c["name"]] + " ГНЕЗДО: размеры оценочные по фото с линейкой, ПРОВЕРИТЬ."
    names = {c.get("name") for c in cat}
    for L, nm, _ in MOTORS:
        if f"motor_plug_JST_L{L}" not in names:
            cat.append(dict(name=f"motor_plug_JST_L{L}", kind="connector", note="Ответный штекер JST-PH 4P с 4 проводами, загиб к задней крышке. Оценка по фото, ПРОВЕРИТЬ.", frame="как у мотора"))
    json.dump(cat, open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
except Exception as e:
    print("catalog skip", e)

json.dump(dict(S=S, CN_W=CN_W, CN_H=CN_H, CN_OUT=CN_OUT, CN_Z_FROM_REAR=CN_Z_FROM_REAR, TAB_OUT=TAB_OUT, PLUG_OUT=PLUG_OUT,
               KEEP_OUT=KEEP_OUT, KEEP_W=KEEP_W, KEEP_Z_BACK=KEEP_Z_BACK, lengths=[m[0] for m in MOTORS]),
          open(BASE + "/motor_params.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
