# Поворотно-наклонный стол с моторными тисками, версия 2 (жёсткая): все три оси через самотормозящиеся червячные пары (yaw, наклон, вращение),
# тиски центрирующие: ОДИН мотор NEMA17, два винта M8 (шпильки), шестерни разворачивают винты навстречу, губки с самоустанавливающимися качалками и накладками TPU.
# Система координат: начало на оси yaw, верх основания z=0, робот со стороны -Y. Все детали в позе покоя (yaw 0, наклон 0, вращение 0, тиски раскрыты на 0).
# Размеры покупных деталей типовые, ПРОВЕРИТЬ. Червяки и зубья условные (кольцевые канавки и трапеции), настоящие профили добавим при заказе.
import os, math, json
import cadquery as cq

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP/work_table"
STL_P = BASE + "/STL/printed_parts/14_Стол_с_тисками"
STL_H = BASE + "/STL/hardware"
for d in (STEPD, STL_P, STL_H):
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.startswith("wt_"): os.remove(os.path.join(d, f))
parts = []; motors = []
def add(name, shape, kind, group, rgba, note=""): parts.append(dict(name=name, shape=shape, kind=kind, group=group, rgba=rgba, note=note))
def box(x0, x1, y0, y1, z0, z1): return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def cyl(x, y, z0, z1, d): return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)
def cylx(x0, x1, y, z, d): return cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(d / 2).extrude(x1 - x0)
def pol(r, a_deg): return (r * math.cos(math.radians(a_deg)), r * math.sin(math.radians(a_deg)))
def arc_pts(r, a0, a1, n=40): return [pol(r, a0 + (a1 - a0) * i / n) for i in range(n + 1)]
def toothed(r_root, r_tip, a0, a1, n):
    s = (a1 - a0) / n; pts = [pol(r_root, a0)]
    for i in range(n):
        c = a0 + (i + 0.5) * s
        pts += [pol(r_root, c - 0.34 * s), pol(r_tip, c - 0.19 * s), pol(r_tip, c + 0.19 * s), pol(r_root, c + 0.34 * s)]
    pts.append(pol(r_root, a1)); return pts
def rot_z(shape, ang, origin): return shape.rotate((0, 0, 0), (0, 0, 1), ang).translate(origin)
def hull(points):
    pts = sorted(set((round(p[0], 4), round(p[1], 4)) for p in points))
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    up = []
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]
def belt_yz(c1, r1, c2, r2, t, x0, x1):   # ремень в плоскости YZ (по оси X толщина x0…x1), круги (y,z)
    def pts(rr1, rr2): return hull([(c1[0] + rr1 * math.cos(math.radians(a)), c1[1] + rr1 * math.sin(math.radians(a))) for a in range(0, 360, 6)] + [(c2[0] + rr2 * math.cos(math.radians(a)), c2[1] + rr2 * math.sin(math.radians(a))) for a in range(0, 360, 6)])
    o = cq.Workplane("YZ").workplane(offset=x0).polyline(pts(r1 + t, r2 + t)).close().extrude(x1 - x0)
    i = cq.Workplane("YZ").workplane(offset=x0 - 0.1).polyline(pts(r1, r2)).close().extrude(x1 - x0 + 0.2)
    return o.cut(i)

# ---------------- параметры ----------------
WORK_W, WORK_L, WORK_H = 150.0, 150.0, 100.0
ZA = 210.0                                         # плоскость платформы (ось наклона) над основанием
BB = (-260.0, 260.0, -265.0, 265.0)
YAW_R, YAW_T = 225.0, 12.0
ARM_X, ARM_T = 175.0, 6.0                          # плита наклона ±175, рычаги x ±(175…181)
SEC_X0, SEC_X1 = 183.0, 189.0                      # червячный сектор наклона между рычагом и стойкой (+X)
UP_X0, UP_T = 198.0, 16.0                          # стойки x ±(198…214)
TP_Y = 150.0
PLATE_TOP = ZA - 20.0; PLATE_BOT = ZA - 30.0
PLATTER_D = 260.0
steel = (0.72, 0.74, 0.78, 1); blue = (0.15, 0.45, 0.9, 1); orange = (0.95, 0.5, 0.1, 1); teal = (0.1, 0.62, 0.58, 1); stock = (0.8, 0.8, 0.82, 1); wood = (0.62, 0.52, 0.38, 1); blk = (0.1, 0.1, 0.1, 1)

# ---- червячная пара (локально: ось червяка +X, центр червяка в начале, лицо мотора на x=+40, вал мотора к -X) ----
def worm_local(rw, plate_zlo, plate_zhi, block_zlo, block_zhi, plate_w=60.0, foot=None, bear_d=22.0):
    d = {}
    w = cylx(-25, 5, 0, 0, 2 * rw)
    for k in range(4): w = w.cut(cq.Workplane("YZ").workplane(offset=-22 + 7.0 * k).circle(rw + 1).circle(rw - 2.2).extrude(3.0))
    d["worm"] = w.union(cylx(-34, 14, 0, 0, 8))
    d["coupler"] = cylx(8, 33, 0, 0, 19)
    d["bearing"] = cylx(-36, -29, 0, 0, bear_d).cut(cylx(-37, -28, 0, 0, 8))
    plate = box(32, 40, -plate_w / 2, plate_w / 2, plate_zlo, plate_zhi).cut(cylx(31, 41, 0, 0, 23))
    for a in (-15.5, 15.5):
        for b in (-15.5, 15.5): plate = plate.cut(cylx(31, 41, a, b, 3.2))
    blk = box(-38, -28, -10, 10, block_zlo, block_zhi).cut(cylx(-39, -29.5, 0, 0, bear_d + 0.1))
    if foot == "base":   # опоры на основание
        plate = plate.union(box(32, 70, -plate_w / 2, plate_w / 2, plate_zlo, plate_zlo + 4))
        blk = blk.union(box(-44, -22, -14, 14, block_zlo, block_zlo + 4))
    if foot == "top":    # подвес к плите наклона (z=plate_zhi)
        plate = plate.union(box(32, 70, -plate_w / 2, plate_w / 2, plate_zhi - 4, plate_zhi))
        blk = blk.union(box(-44, -22, -14, 14, block_zhi - 4, block_zhi))
    d["plate"] = plate; d["block"] = blk
    return d
def place_set(d, origin, ang, nm, group, motor_name):
    o = origin
    add("wt_worm_" + nm, rot_z(d["worm"], ang, o), "hardware", group, steel, "Червяк (условно: канавки): стальной, вал Ø8; пара червяк-колесо самотормозящаяся.")
    add("wt_coupler_5x8_" + nm, rot_z(d["coupler"], ang, o), "hardware", group, (0.65, 0.65, 0.7, 1), "Муфта 5×8 (Ø19×25) вал мотора - вал червяка.")
    add("wt_bearing_608_" + nm, rot_z(d["bearing"], ang, o), "hardware", group, steel, "Подшипник 608 на конце червяка.")
    add("wt_motor_plate_" + nm, rot_z(d["plate"], ang, o), "printed", group, blue, "Пластина мотора (NEMA17, 4×M3×14) и подвес.")
    add("wt_worm_block_" + nm, rot_z(d["block"], ang, o), "printed", group, blue, "Опорный блок червяка с подшипником 608.")
    a = math.radians(ang)
    pos = (o[0] + 40 * math.cos(a), o[1] + 40 * math.sin(a), o[2]); shaft = (-math.cos(a), -math.sin(a), 0.0)
    motors.append(dict(name=motor_name, pos=pos, shaft=shaft, group=group, plate_t=8.0))

# ---- основание, yaw ----
add("wt_base_board", box(*BB[:2], *BB[2:], -15, 0), "stock", "static", wood, "Основание 520×530×15: фанера или алюминиевая плита.")
add("wt_lazy_susan", cq.Workplane("XY").circle(150).circle(125).extrude(8), "hardware", "static", (0.7, 0.7, 0.75, 1), "Опорный подшипник yaw Ø300×8: для жёсткости лучше кроссроликовый или тяжёлая карусель.")
add("wt_yaw_disc", cyl(0, 0, 8, 20, 2 * YAW_R), "stock", "yaw", wood, "Диск yaw Ø450×12: алюминий 12 мм (жёстче фанеры).")
sec_pts = toothed(221.0, 225.0, -150, -30, 48) + arc_pts(200.0, -30, -150)
add("wt_yaw_wheel", cq.Workplane("XY").workplane(offset=20).polyline(sec_pts).close().extrude(12), "printed", "yaw", orange, "Червячный сектор yaw (±60°, 48 зубьев m3): крепится к диску, лучше латунь или литой.")
Y_WORM = -(223.0 + 9.0)
d = worm_local(9.0, -26, 32, -26, 12, foot="base")
place_set(d, (0, Y_WORM, 26.0), 0.0, "yaw", "static", "wtx_мотор_yaw")
# ---- стойки и цапфы ----
def upright(sign):
    x0, x1 = (UP_X0, UP_X0 + UP_T) if sign > 0 else (-UP_X0 - UP_T, -UP_X0)
    u = box(x0, x1, -40, 40, 20, ZA + 30).union(box(x0 - 6 if sign > 0 else x0, x1 if sign > 0 else x1 + 6, -40, 40, 20, 28))
    u = u.cut(cylx(x0 - 1, x1 + 1, 0, ZA, 12.4)).cut(cylx(x0 if sign > 0 else x1 - 8, (x0 + 8) if sign > 0 else x1, 0, ZA, 28.1))
    for sy in (-30, 30):
        for xx in (x0 + 4, x1 - 4): u = u.cut(cyl(xx, sy, 19, 29, 4.3))
    return u
add("wt_upright_R", upright(1), "printed", "yaw", blue, "Стойка цапфы (+X) 16×80: подшипник 6001, 4×M4 в диск. Для жёсткости лучше алюминиевая плита.")
add("wt_upright_L", upright(-1), "printed", "yaw", blue, "Стойка цапфы (−X).")
add("wt_bearing_6001", cylx(0, 8, 0, 0, 28).cut(cylx(-1, 9, 0, 0, 12)), "hardware", "yaw", steel, "Подшипник 6001 (12×28×8), ось вдоль X.")
add("wt_stub_R", cylx(176, 218, 0, ZA, 12), "hardware", "tilt", steel, "Цапфа наклона Ø12 (+X): зажата в рычаге, вращается в 6001 стойки.")
add("wt_stub_L", cylx(-218, -176, 0, ZA, 12), "hardware", "tilt", steel, "Цапфа наклона Ø12 (−X).")
# ---- плита наклона и рычаги ----
tp = box(-ARM_X, ARM_X, -TP_Y, TP_Y, PLATE_BOT, PLATE_TOP).cut(cyl(0, 0, PLATE_BOT - 1, PLATE_TOP + 1, 42.1))
for sx in (-1, 1):
    for xx in (150, 160):
        for sy in (-20, 20): tp = tp.cut(cyl(sx * xx, sy, PLATE_BOT - 1, PLATE_TOP + 1, 4.5))
add("wt_tilt_plate", tp, "stock", "tilt", stock, "Плита наклона 350×300×10, алюминий: отверстие под 6806, рычаги, подвесы червяков.")
def arm(sign):
    x0, x1 = (ARM_X, ARM_X + ARM_T) if sign > 0 else (-ARM_X - ARM_T, -ARM_X)
    a = box(x0, x1, -30, 30, PLATE_BOT - 8, ZA + 30)
    a = a.union(box(sign * 135 if sign > 0 else -ARM_X - ARM_T, ARM_X + ARM_T if sign > 0 else -135, -30, 30, PLATE_BOT - 8, PLATE_BOT))
    a = a.cut(cylx(x0 - 1, x1 + 1, 0, ZA, 12.2))
    for xx in (150, 160):
        for sy in (-20, 20): a = a.cut(cyl(sign * xx, sy, PLATE_BOT - 9, PLATE_BOT + 0.1, 3.3))
    return a
add("wt_tilt_arm_R", arm(1), "printed", "tilt", teal, "Рычаг наклона (+X) 6×60: фиксирует цапфу и несёт плиту, лапа 4×M4.")
add("wt_tilt_arm_L", arm(-1), "printed", "tilt", teal, "Рычаг наклона (−X).")
rest_h = PLATE_BOT - 20
for sx in (-1, 1): add("wt_rest_post_%s" % ("R" if sx > 0 else "L"), box(sx * 120 - 15, sx * 120 + 15, 95, 125, 20, PLATE_BOT), "stock", "yaw", stock, "Упор-стойка 30×30 (алюминиевый профиль): плита садится на неё при наклоне 0° (защита от продавливания).")
# червячный сектор наклона (YZ), центр (y=0, z=ZA), углы φ от +Y к +Z
tp_pts = [(0.0, ZA)]
ts = toothed(71.0, 75.0, -190, -55, 18)
sec = cq.Workplane("YZ").workplane(offset=SEC_X0).polyline([(0.0 + p[0], ZA + p[1]) for p in ts] + [(0.0, ZA)]).close().extrude(SEC_X1 - SEC_X0)
sec = sec.union(cylx(SEC_X0, SEC_X1, 0, ZA, 40)).cut(cylx(SEC_X0 - 1, SEC_X1 + 1, 0, ZA, 12.2))
add("wt_tilt_wheel", sec, "printed", "tilt", orange, "Червячный сектор наклона R75 (18 зубьев m3), зажат на цапфе; лучше латунь.")
d = worm_local(8.0, -26, 11, -109, 8, bear_d=12.0)
d["plate"] = d["plate"].union(box(32, 40, -30, 30, -109, -26)).union(box(32, 70, -30, 30, -109, -105))   # опорная плита до диска
d["block"] = d["block"].union(box(-44, -22, -14, 14, -109, -105))
for k in ("coupler", "bearing", "worm"): pass
ox, oy, oz = 186.0, 12.0, ZA - 81.0
place_set(d, (ox, oy, oz), 90.0, "tilt", "yaw", "wtx_мотор_наклона")
add("wt_worm_tie", box(UP_X0, UP_X0 + UP_T, 40, 52, oz - 20, oz + 11), "printed", "yaw", blue, "Стяжка пластины мотора наклона со стойкой.")
# ---- платформа вращения ----
add("wt_spin_platter", cyl(0, 0, ZA - 8, ZA, PLATTER_D).cut(cyl(0, 0, ZA - 9, ZA + 1, 30.2)), "stock", "spin", stock, "Платформа вращения Ø260×8, алюминий: под тиски 4 вставки M4.")
add("wt_spin_hub", cyl(0, 0, ZA - 62, ZA - 8, 30).union(cyl(0, 0, ZA - 62, ZA - 54, 50)), "printed", "spin", teal, "Ступица Ø30 с фланцем под червячное колесо.")
spin_pts = toothed(41.5, 45.0, 0, 360, 30)[:-1]
add("wt_spin_wheel", cq.Workplane("XY").workplane(offset=ZA - 62).polyline(spin_pts).close().extrude(8).cut(cyl(0, 0, ZA - 63, ZA - 53, 30)), "printed", "spin", orange, "Червячное колесо вращения Ø90 (30 зубьев m3), лучше латунь.")
add("wt_bearing_6806", cyl(0, 0, ZA - 28, ZA - 21, 42).cut(cyl(0, 0, ZA - 29, ZA - 20, 30)), "hardware", "tilt", steel, "Подшипник 6806 (30×42×7) в плите наклона.")
add("wt_thrust_51107", cyl(0, 0, ZA - 20, ZA - 8, 52).cut(cyl(0, 0, ZA - 21, ZA - 7, 35)), "hardware", "tilt", steel, "Упорный подшипник 51107 (35×52×12).")
d = worm_local(7.0, -26, 28, -26, 28, foot="top")
place_set(d, (0.0, -50.5, ZA - 58.0), 0.0, "spin", "tilt", "wtx_мотор_вращения")

# ---- тиски: центрирующие, один мотор ----
def V(shape): return shape.translate((0, 0, ZA))
ROD_Y, GUIDE_Y, ZS = 18.0, 34.0, 30.0              # винты M8 на y=±18, валы Ø8 на y=±34, ось на z=30 над рамкой
JT = 75.0                                          # ход каждой губки
NP = (-118.0, -114.0); PP = (114.0, 118.0)         # торцевые пластины
MOT_Y = -75.0
BASE_X0, BASE_X1, BASE_Y0, BASE_Y1 = -130.0, 122.0, -100.0, 60.0
vb = box(BASE_X0, BASE_X1, BASE_Y0, BASE_Y1, 0, 8)
for sx in (-1, 1):
    for sy in (-1, 1): vb = vb.cut(cyl(sx * 80, sy * 40 - 20, -1, 9, 4.5))
for yy in (-45, 45):
    for xx in (-104, 100): vb = vb.cut(cyl(xx, yy, -1, 9, 3.3))
add("wt_vise_base", V(vb), "stock", "spin", stock, "Основа тисков 252×160×8, алюминий: 4 отверстия M4 в платформу, резьба M4 под лапы пластин.")
def end_plate(x0, x1, motor):
    y0, y1 = (-100.0, 60.0) if motor else (-60.0, 60.0)
    p = box(x0, x1, y0, y1, 8, 58).union(box(x0 - (0 if motor else 0), x1 + 0, y0, y1, 8, 12)).union(box(x0 if motor else x0 - 28, x1 + 28 if motor else x1, y0 + 4, y1 - 4, 8, 12))
    for sy in (-ROD_Y, ROD_Y): p = p.cut(cylx(x0 - 1, x1 + 1, sy, ZS, 8.4)).cut(cylx(x0 - 1, x0 + 7, sy, ZS, 22.2) if motor else cylx(x1 - 7, x1 + 1, sy, ZS, 22.2))
    for sy in (-GUIDE_Y, GUIDE_Y): p = p.cut(cylx(x0 - 1, x1 + 1, sy, ZS, 8.2))
    if motor:
        p = p.cut(cylx(x0 - 1, x1 + 1, MOT_Y, ZS, 23))
        for a in (-15.5, 15.5):
            for b in (-15.5, 15.5): p = p.cut(cylx(x0 - 1, x1 + 1, MOT_Y + a, ZS + b, 3.2))
    for yy in (-45, 45): p = p.cut(cyl(x0 + (14 if motor else -14), yy, 7, 13, 4.3))
    return p
add("wt_vise_plate_N", V(end_plate(NP[0], NP[1], True)), "printed", "spin", blue, "Моторная пластина тисков: подшипники 608 под винты M8, валы Ø8, NEMA17 (4×M3×10).")
add("wt_vise_plate_P", V(end_plate(PP[0], PP[1], False)), "printed", "spin", blue, "Торцевая пластина тисков: подшипники 608, валы Ø8.")
for sy, nm in ((-GUIDE_Y, "1"), (GUIDE_Y, "2")): add("wt_shaft_d8_" + nm, V(cylx(NP[0], PP[1], sy, ZS, 8)), "hardware", "spin", steel, "Вал Ø8×236 шлифованный.")
add("wt_rod_M8_A", V(cylx(-140, 118, -ROD_Y, ZS, 8)), "hardware", "spin", (0.55, 0.57, 0.6, 1), "Шпилька M8 (шаг 1,25, самотормозящая) 258 мм, винт губки A.")
add("wt_rod_M8_B", V(cylx(-126, 118, ROD_Y, ZS, 8)), "hardware", "spin", (0.55, 0.57, 0.6, 1), "Шпилька M8 244 мм, винт губки B (вращается навстречу через шестерни).")
GEAR = cq.Workplane("XY").polyline(toothed(16.5, 19.5, 0, 360, 24)[:-1]).close().extrude(12).cut(cyl(0, 0, -1, 13, 8))
def gear_at(y): return cq.Workplane("YZ").workplane(offset=-126).center(y, ZS).polyline([(p[0], p[1]) for p in toothed(16.5, 19.5, 0, 360, 24)[:-1]]).close().extrude(12)
add("wt_gear_A", V(gear_at(-ROD_Y).cut(cylx(-127, -113, -ROD_Y, ZS, 8))), "printed", "spin", orange, "Шестерня 24T m1,5 на шпильке A.")
add("wt_gear_B", V(gear_at(ROD_Y).cut(cylx(-127, -113, ROD_Y, ZS, 8))), "printed", "spin", orange, "Шестерня 24T m1,5 на шпильке B (шпильки вращаются навстречу).")
add("wt_pulley_20t_M", V(cylx(-138, -128, MOT_Y, ZS, 16)), "hardware", "spin", (0.75, 0.75, 0.8, 1), "Шкив GT2 20T на валу мотора.")
add("wt_pulley_40t_A", V(cylx(-138, -128, -ROD_Y, ZS, 28)), "hardware", "spin", (0.75, 0.75, 0.8, 1), "Шкив GT2 40T на шпильке A.")
add("wt_belt_vise", V(belt_yz((MOT_Y, ZS), 6.4, (-ROD_Y, ZS), 12.8, 1.2, -136, -130)), "hardware", "spin", blk, "Ремень GT2 6 мм (мотор - шпилька A), замкнутый ~ 200 мм.")
motors.append(dict(name="wtx_мотор_тисков", pos=(NP[1] + 0.0, MOT_Y, ZA + ZS), shaft=(-1.0, 0.0, 0.0), group="spin", plate_t=4.0, local=True))
def jaw(sign):
    x_far, x_near = (-37.0, -9.0) if sign < 0 else (9.0, 37.0)
    j = box(x_far, x_near, -44, 44, 14, 64)
    for sy in (-GUIDE_Y, GUIDE_Y): j = j.cut(cylx(x_far - 1, x_near + 1, sy, ZS, 15.2))
    ny = -ROD_Y if sign < 0 else ROD_Y
    j = j.cut(cylx(x_far - 1, x_near + 1, ny, ZS, 8.6)).cut(cylx(x_far - 1, x_near + 1, -ny, ZS, 10.5))
    nx = x_far if sign < 0 else x_near - 6.5
    j = j.cut(cq.Workplane("YZ").workplane(offset=(x_far - 1) if sign < 0 else (x_near - 6.5)).center(ny, ZS).polygon(6, 15.0).extrude(7.5))
    fx = x_near if sign < 0 else x_far
    j = j.cut(cyl(fx, 0, 13, 65, 4.2))          # вертикальная ось качалки
    return j
add("wt_jaw_A", V(jaw(-1)), "printed", "jawA", blue, "Губка A (центрирующая): 2×LM8UU, гайка M8 в шестигранном кармане, ось качалки.")
add("wt_jaw_B", V(jaw(1)), "printed", "jawB", blue, "Губка B.")
for nm, sg, g in (("A", -1, "jawA"), ("B", 1, "jawB")):
    x0, x1 = (-9.0, -3.0) if sg < 0 else (3.0, 9.0)
    rk = box(x0, x1, -36, 36, 20, 58).edges("|X").fillet(3.0).cut(cyl(-9.0 if sg < 0 else 9.0, 0, 19, 59, 4.2))
    add("wt_rocker_" + nm, V(rk), "printed", g, teal, "Качалка губки: качается ±8° вокруг вертикальной оси, подстраивается под непараллельные грани и цилиндры.")
    pad = box(-3.0, 0.0, -34, 34, 22, 56) if sg < 0 else box(0.0, 3.0, -34, 34, 22, 56)
    add("wt_pin_" + nm, V(cyl(-9.0 if sg < 0 else 9.0, 0, 16, 62, 4.0)), "hardware", g, steel, "Ось качалки Ø4 (штифт).")
    add("wt_pad_" + nm, V(pad), "printed", g, blk, "Накладка TPU 95A (мягкая): сменная, с гребёнкой или V-пазом под круглые заготовки.")
    nxx = -37.0 if sg < 0 else 30.5; nyy = -ROD_Y if sg < 0 else ROD_Y
    nut = cq.Workplane("YZ").workplane(offset=nxx).center(nyy, ZS).polygon(6, 14.5).extrude(6.5).cut(cylx(nxx - 1, nxx + 8, nyy, ZS, 8))
    add("wt_nut_M8_" + nm, V(nut), "hardware", g, nutc if False else (0.7, 0.7, 0.72, 1), "Гайка M8 (13 мм под ключ).")
    for k, yy in enumerate((-GUIDE_Y, GUIDE_Y)):
        lx = (-33.0 if sg < 0 else 13.0)
        add("wt_lm8uu_%s%d" % (nm, k + 1), V(cylx(lx, lx + 24, yy, ZS, 15)), "hardware", g, (0.6, 0.62, 0.66, 1), "Линейный подшипник LM8UU.")
# --- дуга с камерой и ToF ---
AX0 = -30.0; AX1 = PP[1] + 14.0
arch = box(PP[1], AX1, -15, 15, 8, 112).union(box(AX0, AX1, -15, 15, 104, 112))
for z_ in (20, 45): arch = arch.cut(cylx(PP[1] - 1, AX1 + 1, -8, z_, 4.3)).cut(cylx(PP[1] - 1, AX1 + 1, 8, z_, 4.3))
add("wt_sensor_arch", V(arch), "printed", "spin", teal, "Дуга над тисками: камера ESP32-CAM смотрит в центр, 3 ToF вниз. 4×M4 к торцевой пластине.")
cam_pos = (50.0, 0.0, 98.0)
cam = box(-13.5, 13.5, -20, 20, -2.25, 2.25).union(cyl(0, 6, -9, -2, 8)).union(box(-6, 6, 14, 20, 2.25, 7))
tilt = math.degrees(math.atan2(50.0, 98.0 - 40.0))
cam = cam.rotate((0, 0, 0), (0, 1, 0), tilt).translate(cam_pos)
add("wt_cam_esp32", V(cam), "hardware", "spin", (0.05, 0.2, 0.12, 1), "ESP32-CAM (27×40,5×4,5), наклон %.0f° вниз к центру." % tilt)
for k, yy in enumerate((-30.0, 0.0, 30.0)):
    add("wt_tof_%d" % (k + 1), V(box(-6.25, 6.25, yy - 12.5, yy + 12.5, 101.8, 103.0)), "hardware", "spin", (0.4, 0.2, 0.6, 1), "ToF VL53L0X (GY-530), смотрит вниз.")

def save_all():
    cat = []
    for p in parts:
        folder = STL_P if p["kind"] == "printed" else STL_H
        cq.exporters.export(p["shape"], f"{STEPD}/{p['name']}.step")
        cq.exporters.export(p["shape"], f"{folder}/{p['name']}.stl", tolerance=0.05, angularTolerance=0.15)
        cat.append(dict(name=p["name"], kind=p["kind"], group=p["group"], rgba=p["rgba"], note=p["note"]))
        print("saved", p["name"])
    json.dump(dict(parts=cat, motors=motors, ZA=ZA, WORK=[WORK_W, WORK_L, WORK_H], TRAVEL=JT, BB=BB, UP_X0=UP_X0, UP_T=UP_T, ARM_X=ARM_X, PLATE_TOP=PLATE_TOP, PLATE_BOT=PLATE_BOT, ROD_Y=ROD_Y, ZS=ZS, MOT_Y=MOT_Y, NP=NP), open(BASE + "/work_table_catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    save_all()
