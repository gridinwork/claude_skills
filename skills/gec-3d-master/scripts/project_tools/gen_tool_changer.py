# Автоматическая смена инструмента (ER11): лоток на плите Б каретки с тремя подпружиненными гнёздами (принцип «плавающей чашки» на 4 пружинах) + шпиндель 300 Вт с ER11.
# Координаты мировые, каретка в нуле, верх плиты z=0. Размеры покупных деталей типовые (ПРОВЕРИТЬ по купленным).
import os, math, json
import cadquery as cq
BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP/tool_changer"
STL_P = BASE + "/STL/printed_parts/12_Смена_инструмента"
STL_H = BASE + "/STL/hardware"
for d in (STEPD, STL_P, STL_H): os.makedirs(d, exist_ok=True)
rail = json.load(open(BASE + "/rail_axis_params.json"))
catalog = []
def save(name, shape, kind, note, printed):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{(STL_P if printed else STL_H)}/{name}.stl", tolerance=0.03, angularTolerance=0.1)
    catalog.append(dict(name=name, kind=kind, note=note, printed=printed)); print("saved", name)
def box(x0, x1, y0, y1, z0, z1): return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def cyl(x, y, z0, z1, d): return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)

PL_T = rail["PL_T"]; PL_X0 = rail["PL_X"][0]; PL_Y = 76.0
LAP = 20.0
TR_X0 = -270.0                                    # дальний край лотка
PX = -232.0; PYS = (-52.0, 0.0, 52.0)             # центры гнёзд
SC = 17.5                                         # винты M3 по углам на ±17,5
CUP_W, CUP_Z0, CUP_Z1 = 42.0, 12.0, 26.0          # плавающая чашка (оранжевая)
PLT_W, PLT_Z0, PLT_Z1 = 46.0, 26.0, 30.0          # верхняя пластина (синяя)
LIP_Z = 14.0                                      # опорный буртик чашки под гайку ER11 (низ гайки)
NUT_D, NUT_L = 19.0, 17.0                         # гайка ER11
SP_FREE, SP_OD, SP_WIRE = 16.0, 6.0, 0.8
TC_BOLTS = [(PL_X0 + 10.0, -62.0), (PL_X0 + 10.0, 62.0)]

def tray():
    t = box(TR_X0, PL_X0 - 0.2, -PL_Y, PL_Y, -PL_T, 0.0)
    t = t.union(box(PL_X0 - 0.2, PL_X0 + LAP - 0.4, -PL_Y, PL_Y, -PL_T, -PL_T / 2 - 0.2 + 0.0))   # язык нахлёста (нижняя половина)
    for (x, y) in TC_BOLTS:
        t = t.cut(cyl(x, y, -PL_T - 0.1, 0.1, 4.5))
        t = t.cut(cq.Workplane("XY").workplane(offset=-PL_T - 0.1).center(x, y).polygon(6, 8.4).extrude(3.4))
    for py in PYS_ALL:
        t = t.cut(cyl(PX, py, -PL_T - 0.1, 0.1, 17.0))                      # окно под вылет фрезы
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = PX + sx * SC, py + sy * SC
                t = t.cut(cyl(x, y, -PL_T - 0.1, 0.1, 3.3))
                t = t.cut(cq.Workplane("XY").workplane(offset=-PL_T - 0.1).center(x, y).polygon(6, 6.4).extrude(5.1))   # ловушка гайки M3
    return t
PYS_ALL = PYS

def cup():
    c = box(-CUP_W / 2, CUP_W / 2, -CUP_W / 2, CUP_W / 2, CUP_Z0, CUP_Z1).edges("|Z").fillet(3.0)
    c = c.cut(cyl(0, 0, CUP_Z0 - 0.1, CUP_Z1 + 0.1, 21.0))                  # гнездо под гайку ER11
    # буртик: нижний диск с отверстием Ø14, на нём стоит гайка
    c = c.union(cyl(0, 0, CUP_Z0, LIP_Z, 21.0 + 0.0).cut(cyl(0, 0, CUP_Z0 - 0.1, LIP_Z + 0.1, 14.0)))
    for sx in (-1, 1):
        for sy in (-1, 1): c = c.cut(cyl(sx * SC, sy * SC, CUP_Z0 - 0.1, CUP_Z1 + 0.1, 3.5))
    return c

def top_plate():
    p = box(-PLT_W / 2, PLT_W / 2, -PLT_W / 2, PLT_W / 2, PLT_Z0, PLT_Z1).edges("|Z").fillet(3.0)
    p = p.cut(cyl(0, 0, PLT_Z0 - 0.1, PLT_Z1 + 0.1, 22.5))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * SC, sy * SC
            p = p.cut(cyl(x, y, PLT_Z0 - 0.1, PLT_Z1 + 0.1, 3.4)).cut(cyl(x, y, PLT_Z1 - 3.1, PLT_Z1 + 0.1, 6.0))
    return p

def spring():
    r = (SP_OD - SP_WIRE) / 2
    helix = cq.Wire.makeHelix(pitch=(SP_FREE - SP_WIRE) / 7.0, height=SP_FREE - SP_WIRE, radius=r)
    prof = cq.Workplane("XZ").center(r, 0).circle(SP_WIRE / 2)
    return prof.sweep(cq.Workplane(obj=helix), isFrenet=True).translate((0, 0, SP_WIRE / 2))

def nut_M3():
    return cq.Workplane("XY").polygon(6, 6.35).extrude(2.4).cut(cq.Workplane("XY").circle(1.5).extrude(2.4))

def er11_nut():
    # гайка ER11 открытой стороной вверх: низ на z=LIP_Z, цанга внутри
    n = cyl(0, 0, LIP_Z, LIP_Z + NUT_L, NUT_D).faces(">Z").edges().chamfer(0.8)
    n = n.cut(cyl(0, 0, LIP_Z + 3.0, LIP_Z + NUT_L + 0.1, 16.0)).cut(cyl(0, 0, LIP_Z - 0.1, LIP_Z + 3.1, 6.0))
    col = cyl(0, 0, LIP_Z + 3.0, LIP_Z + NUT_L, 11.5).cut(cyl(0, 0, LIP_Z + 2.9, LIP_Z + NUT_L + 0.1, 3.2))
    return n.union(col)

def cutter(kind):
    z_top = LIP_Z + NUT_L - 4.0                                              # хвостовик уходит в цангу
    sh = cyl(0, 0, LIP_Z - 8.0, z_top, 3.175)
    if kind == "A":                                                          # концевая Ø3,175, рабочая часть 8 мм
        sh = sh.union(cyl(0, 0, LIP_Z - 13.0, LIP_Z - 8.0, 3.175))
    elif kind == "B":                                                        # шаровая Ø2 на шейке
        sh = sh.union(cyl(0, 0, LIP_Z - 12.0, LIP_Z - 8.0, 2.0)).union(cq.Workplane("XY").sphere(1.0).translate((0, 0, LIP_Z - 12.0)))
    else:                                                                    # гравёр V 30°, конус
        cone = cq.Solid.makeCone(0.15, 1.6, 5.0, pnt=cq.Vector(0, 0, LIP_Z - 13.0), dir=cq.Vector(0, 0, 1))
        sh = sh.union(cq.Workplane(obj=cone)).union(cyl(0, 0, LIP_Z - 8.0, LIP_Z - 8.0 + 0.1, 3.175))
    return sh

def spindle():
    # ось вертикальная, z=0 — низ носика (шип Ø17 под гайку ER11 на 14 мм), выше корпус-шейка Ø30 и тело Ø52
    b = cyl(0, 0, 0, 14.0, 17.0)
    b = b.union(cyl(0, 0, 14.0, 28.0, 30.0)).union(cyl(0, 0, 28.0, 128.0, 52.0).faces(">Z").edges().chamfer(1.5))
    b = b.union(cyl(0, 0, 128.0, 148.0, 40.0))                               # крышка вентилятора/разъём
    return b

if __name__ == "__main__":
    save("tc_tray", tray(), "printed", "Лоток смены инструмента: 3 гнезда с окнами под вылет фрезы, 4×ловушки гаек M3 на гнездо, язык нахлёста под плиту Б (2×M4×12).", True)
    save("tc_cup", cup(), "printed", "Плавающая чашка гнезда (оранжевая, 3 шт): гнездо Ø21 под гайку ER11, буртик, 4 отверстия под M3.", True)
    save("tc_top_plate", top_plate(), "printed", "Верхняя пластина гнезда (синяя, 3 шт): ограничивает ход чашки, 4×M3 под цилиндрические головки.", True)
    save("tc_spring", spring(), "spring", "Пружина сжатия Ø6×16, проволока 0,8 мм, 4 шт на гнездо (12 шт).", False)
    save("tc_nut_M3", nut_M3(), "nut", "Гайка M3 (низ на z=0).", False)
    for k in "ABC": save("tc_er11_tool_" + k, er11_nut().union(cutter(k)), "tool", {"A": "Гайка ER11 с цангой и концевой фрезой Ø3,175.", "B": "Гайка ER11 с цангой и шаровой фрезой Ø2.", "C": "Гайка ER11 с цангой и гравёром V 30°."}[k], False)
    save("tc_spindle_ER11_300W", spindle(), "spindle", "Шпиндель 300 Вт Ø52 с ER11 (типовой): шип Ø17×14 под гайку, корпус Ø52×100. ПРОВЕРИТЬ по купленному.", False)
    json.dump(dict(PX=PX, PYS=list(PYS), SC=SC, CUP=[CUP_Z0, CUP_Z1], PLT=[PLT_Z0, PLT_Z1], LIP_Z=LIP_Z, TR_X0=TR_X0, TC_BOLTS=TC_BOLTS, SP_FREE=SP_FREE, NUT_L=NUT_L), open(BASE + "/tool_changer_params.json", "w"), indent=1)
    json.dump(catalog, open(BASE + "/tool_changer_catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
