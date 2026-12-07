# Универсальный интерфейс смены насадок «ТИ-64» (Ø64): кинематическая муфта 3 шара / 3 V-паза + магниты, 12 pogo-контактов,
# плавающая часть мастера с датчиком касания (Холл), приёмный паз стойки с подпружиненным шариком-фиксатором.
# Система координат: ось Z вдоль оси инструмента к рабочей зоне, z=0 плоскость стыка; мастер (на J6) z<0, плита насадки z>0.
import os, math, json
import cadquery as cq

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP/tool_interface"
STL_P = BASE + "/STL/printed_parts/13_Интерфейс_смены_насадок"
STL_H = BASE + "/STL/hardware"
for d in (STEPD, STL_P, STL_H): os.makedirs(d, exist_ok=True)
catalog = []
def save(name, shape, kind, note, printed):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{(STL_P if printed else STL_H)}/{name}.stl", tolerance=0.03, angularTolerance=0.1)
    catalog.append(dict(name=name, kind=kind, note=note, printed=printed)); print("saved", name)
def box(x0, x1, y0, y1, z0, z1): return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def cyl(x, y, z0, z1, d): return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)

D = 64.0                                  # диаметр плиты насадки и мастера
TP_T = 8.0                                # плита насадки z 0…8
R_BALL, BALL_D = 22.0, 8.0                # 3 шара Ø8 на R22 под 90°, 210°, 330°
BALL_A = (90.0, 210.0, 330.0)
MAG_A = (30.0, 150.0, 270.0); R_MAG = 22.0; MAG_D, MAG_T = 10.0, 4.0
PIN_D, PIN_L, PIN_DY = 5.0, 14.0, 3.0     # штифты V-паза Ø5, оси на расстоянии 6 мм
PIN_Z = -math.sqrt((BALL_D / 2 + PIN_D / 2) ** 2 - PIN_DY ** 2)   # центр штифтов по Z (центр шара на z=0)
POGO = [(i * 2.54 - 6.35, j * 2.54 - 1.27) for j in range(2) for i in range(6)]   # 12 контактов 2×6, шаг 2,54
MT_Z0, MT_Z1 = -14.0, 0.0                 # плавающая часть мастера (у стыка)
MB_Z0, MB_Z1 = -30.0, -16.0               # неподвижная часть мастера (на J6), зазор 2 мм
R_SPR = 26.0; SPR_A = (90.0, 210.0, 330.0); LIM_A = (30.0, 150.0, 270.0)
HALL_R, HALL_A = 26.0, 270.0
GROOVE_Z0, GROOVE_Z1, GROOVE_D = 1.5, 6.5, 58.0   # канавка на ободе плиты под паз стойки
BOLT_PCD = 50.0
def rot(r, a): return (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))

def tool_plate():
    p = cyl(0, 0, 0, TP_T, D).faces(">Z").edges().chamfer(0.8)
    p = p.cut(cq.Workplane("XY").workplane(offset=GROOVE_Z0).circle(D / 2 + 1).circle(GROOVE_D / 2).extrude(GROOVE_Z1 - GROOVE_Z0))
    for a in BALL_A:
        x, y = rot(R_BALL, a); p = p.cut(cyl(x, y, -0.1, 4.0, BALL_D - 0.1))
    for a in MAG_A:
        x, y = rot(R_MAG, a); p = p.cut(cyl(x, y, -0.1, MAG_T + 0.1, MAG_D + 0.2))
    p = p.cut(box(-8.5, 8.5, -3.5, 3.5, -0.1, 1.9))
    for k in range(4):
        x, y = rot(BOLT_PCD / 2, 45 + 90 * k); p = p.cut(cyl(x, y, -0.1, TP_T + 0.1, 4.3))
    return p

def master_float():
    m = cyl(0, 0, MT_Z0, MT_Z1, D).faces("<Z").edges().chamfer(0.5)
    for a in BALL_A:
        x, y = rot(R_BALL, a)
        cut = cq.Workplane("XY").box(PIN_L + 0.4, 2 * PIN_DY + PIN_D + 0.4, 6.5, centered=(True, True, False)).translate((0, 0, PIN_Z - 3.25))
        m = m.cut(cut.rotate((0, 0, 0), (0, 0, 1), a).translate((x, y, 0)))
    for a in MAG_A:
        x, y = rot(R_MAG, a); m = m.cut(cyl(x, y, -MAG_T, 0.1, MAG_D + 0.2))
    m = m.cut(box(-8.5, 8.5, -3.5, 3.5, -4.0, 0.1))
    for a in SPR_A:
        x, y = rot(R_SPR, a); m = m.cut(cyl(x, y, MT_Z0 - 0.1, MT_Z0 + 6.0, 7.0))
    x, y = rot(HALL_R, HALL_A); m = m.cut(cyl(x, y, MT_Z0 - 0.1, MT_Z0 + 3.0, 5.2))
    for a in LIM_A:
        x, y = rot(R_SPR, a); m = m.cut(cyl(x, y, MT_Z0 - 0.1, MT_Z1 + 0.1, 3.4))
    for k in range(4):
        x, y = rot(BOLT_PCD / 2, 45 + 90 * k); m = m.cut(cyl(x, y, MT_Z0 - 0.1, MT_Z1 + 0.1, 4.3))
    return m

def master_base():
    b = cyl(0, 0, MB_Z0, MB_Z1, D).faces("<Z").edges().chamfer(0.5)
    for a in SPR_A:
        x, y = rot(R_SPR, a); b = b.cut(cyl(x, y, MB_Z1 - 4.0, MB_Z1 + 0.1, 7.0))
    x, y = rot(HALL_R, HALL_A); b = b.cut(cyl(x, y, MB_Z1 - 4.0, MB_Z1 + 0.1, 5.5))
    for a in LIM_A:
        x, y = rot(R_SPR, a); b = b.cut(cyl(x, y, MB_Z0 - 0.1, MB_Z1 + 0.1, 2.9))
    for k in range(4):
        x, y = rot(BOLT_PCD / 2, 45 + 90 * k); b = b.cut(cyl(x, y, MB_Z0 - 0.1, MB_Z1 + 0.1, 4.3))
    return b.cut(box(-12, 12, -12, 12, MB_Z0 - 0.1, MB_Z1 + 0.1))

def ball(): return cq.Workplane("XY").sphere(BALL_D / 2)
def pin(): return cq.Workplane("YZ").circle(PIN_D / 2).extrude(PIN_L).translate((-PIN_L / 2, 0, 0))
def magnet(): return cyl(0, 0, 0, MAG_T, MAG_D)
def pogo_block():
    b = box(-8.0, 8.0, -3.0, 3.0, -4.0, -0.5)
    for (x, y) in POGO: b = b.union(cyl(x, y, -0.5, 1.5, 1.5))
    return b
def pad_board():
    b = box(-8.0, 8.0, -3.0, 3.0, 0.0, 1.6)
    for (x, y) in POGO: b = b.union(cyl(x, y, 1.6, 1.7, 1.8))
    return b
def spring_fl():
    r = 2.6; h = 10.0
    helix = cq.Wire.makeHelix(pitch=(h - 0.8) / 6.0, height=h - 0.8, radius=r)
    return cq.Workplane("XZ").center(r, 0).circle(0.4).sweep(cq.Workplane(obj=helix), isFrenet=True).translate((0, 0, 0.4))
def hall(): return box(-2.0, 2.0, -0.8, 0.8, 0, 3.0)

def dock_slot():
    # приёмная плита 100×90: тонкая вилка (z 1,9…6,1) входит в канавку плиты насадки; U-паз Ø58,6, горловина 55 мм: насадка защёлкивается, пружинят лапки вилки (прорези)
    CX = -4.0
    thick = box(-50, 50, -45, 45, 0, 10).cut(cyl(CX, 0, -0.1, 10.1, 68.0)).cut(box(CX, 51, -34.0, 34.0, -0.1, 10.1))
    thin = box(-50, 50, -45, 45, 1.9, 6.1).cut(cyl(CX, 0, 1.8, 6.2, 58.6)).cut(box(CX, 51, -27.5, 27.5, 1.8, 6.2))
    for s in (-1, 1):
        thin = thin.cut(box(-10.0, 45.0, s * 36.0 - 1.0, s * 36.0 + 1.0, 1.8, 6.2))      # прорези: лапки вилки пружинят в стороны
    t = thick.union(thin)
    for (x, y) in ((-40, -39), (-40, 39), (40, -39), (40, 39)): t = t.cut(cyl(x, y, -0.1, 10.1, 4.5))
    return t

if __name__ == "__main__":
    save("ti_tool_plate", tool_plate(), "printed", "Плита насадки Ø64×8: 3 шара Ø8, 3 магнита Ø10×4, карман контактных площадок, канавка под стойку, 4×M4 в насадку.", True)
    save("ti_master_float", master_float(), "printed", "Мастер, плавающая часть Ø64×14: V-пазы под штифты Ø5, магниты, окно pogo, 3 пружины, магнит датчика касания.", True)
    save("ti_master_base", master_base(), "printed", "Мастер, неподвижная часть Ø64×14: 4×M4 на фланец J6 (Ø50), карман датчика Холла SS49E, 3 пружины, центральное окно под жгут.", True)
    save("ti_dock_slot", dock_slot(), "printed", "Приёмный паз стойки для плиты насадки: тонкая вилка с горловиной 55 мм (защёлка, пружинят лапки), толстая рама с 4 отверстиями.", True)
    save("ti_ball_d8", ball(), "ball", "Стальной шарик Ø8 (3 шт на плиту насадки).", False)
    save("ti_pin_d5", pin(), "pin", "Штифт Ø5×14 (6 шт в мастере, V-паз).", False)
    save("ti_magnet_10x4", magnet(), "magnet", "Неодимовый магнит Ø10×4 (6 шт: 3 в мастере и 3 в плите, полярность навстречу).", False)
    save("ti_pogo_block", pogo_block(), "pogo", "Блок 12 пружинных контактов pogo (2×6, шаг 2,54), в мастере.", False)
    save("ti_pad_board", pad_board(), "pcb", "Плата контактных площадок 12 шт на плите насадки.", False)
    save("ti_spring_d6x10", spring_fl(), "spring", "Пружина Ø6×10 (3 шт, плавающая часть).", False)
    save("ti_hall_SS49E", hall(), "sensor", "Датчик Холла SS49E (датчик касания).", False)
    json.dump(catalog, open(BASE + "/tool_interface_catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(dict(D=D, TP_T=TP_T, R_BALL=R_BALL, BALL_A=BALL_A, MAG_A=MAG_A, R_MAG=R_MAG, PIN_Z=PIN_Z, PIN_DY=PIN_DY, POGO=POGO, MT=[MT_Z0, MT_Z1], MB=[MB_Z0, MB_Z1], R_SPR=R_SPR, SPR_A=SPR_A, HALL_R=HALL_R, HALL_A=HALL_A, BOLT_PCD=BOLT_PCD), open(BASE + "/tool_interface_params.json", "w"), indent=1)
