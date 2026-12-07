# Концевой узел PAROL6: параллельный захват на серво MG90 (с обратной связью) + камера ESP32-CAM + лазерный дальномер VL53L1X.
# Все детали строятся в системе G: начало на центре посадочной плоскости держателя захвата (дно держателя J6),
# ось Z уходит от робота к рабочей зоне, X вдоль хода губок, Y вверх к камере.
# Из G в систему J6: перенос (0, 0, -74.5) и поворот 180° вокруг X.
import os, math, json
import cadquery as cq

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP/end_effector"
STL_P = BASE + "/STL/printed_parts/10_Концевой_узел_(новый)"
STL_H = BASE + "/STL/hardware"
for d in (STEPD, STL_P, STL_H):
    os.makedirs(d, exist_ok=True)

catalog = []
def save(name, shape, kind, note, printed):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{(STL_P if printed else STL_H)}/{name}.stl", tolerance=0.03, angularTolerance=0.1)
    catalog.append(dict(name=name, kind=kind, note=note, printed=printed))
    print("saved", name)

def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))

def cyl(x, y, z0, z1, d):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)

# ---------------- параметры ----------------
PL_Z = 5.0                      # толщина плиты
SERVO_Z0 = PL_Z                 # дно серво
DZ = 3.0                        # подъём плоскости шестерни и реек (реальный MG90S выше модельного)
SERVO = dict(x0=-16.9, x1=5.9, w=12.2, h=22.7 + DZ, tab_z0=16.0, tab_t=2.5, tab_x0=-21.75, tab_x1=10.75, hole_dx=13.9)  # ПРОВЕРИТЬ по вашему серво
RACK_Z0, RACK_Z1 = 29.9 + DZ, 35.4 + DZ   # плоскость шестерни и реек
PIN_Z0, PIN_Z1 = 29.9 + DZ, 35.0 + DZ
R_PITCH = 6.0                   # модуль 1, 12 зубьев
N_TEETH = 12
FINGER_TOP = 72.0
PAD_Z0, PAD_Z1 = 50.0, 70.0      # накладки: середина (60 мм) = TCP, кончик пальца на 12 мм дальше
OPEN_TRAVEL = 14.7              # ход каждой губки, мм (при повороте серво на 140°)
G0 = 4.0                        # зазор между губками (закрыто, без накладок)
PAD_T = 1.5
WALL_BOLTS = [(11.9, -3.8), (11.9, -19.8)]   # (x, z) двух отверстий Ø4,1 в стенке держателя, система G; стенка W1: y 15,3…19,3
WALL_Y0, WALL_Y1 = 15.3, 19.3
TAB_T = 5.0
CAM_C = (0.0, 25.5, 22.0)       # центр объектива на плате (ось камеры), мм
CAM_TILT = 18.0                 # наклон камеры вниз к оси захвата, градусы
LASER_Z0 = 30.5                  # низ платы VL53L1X
LASER_SENSOR_Y = -20.5           # окно датчика на оси X, напротив камеры (камера на +25,5)
LASER_TY = LASER_SENSOR_Y + 2.25  # (устарело)
# модуль GY-530 (VL53L0X V2, фиолетовая плата) 25×12,5: датчик у переднего края, 6 контактных площадок у заднего
BOARD_L, BOARD_W, BOARD_T = 25.0, 12.5, 1.2
BOARD_REAR = LASER_SENSOR_Y - 10.0       # задний край платы по Y (датчик в 10 мм от него)
BOARD_Z0 = LASER_Z0 + 2.0               # низ платы на стойках 2 мм
BOARD_TOP = BOARD_Z0 + BOARD_T
HOLE_DX, HOLE_V = 9.65, 6.25            # крепёжные отверстия Ø3,0
PAD_V = 1.3
PADS_X = [(i - 2.5) * 2.54 for i in range(6)]   # VIN GND SCL SDA GPIO1 XSHUT
CLAMP_Y = -40.0                         # скоба разгрузки проводов
BUNDLE_X = -2.5

COLL = (-33.0, 0.0)                 # ось сборщика кабелей (центр втулки для гофры), система G
BOSS_X0, BOSS_X1, BOSS_TOP = -36.0, -29.0, 16.0   # бобышка под стяжку на ухе плиты, система G
E_PT = (-32.5, 0.0, 2.5)  # провода входят в окно 8×8 мм в ухе плиты
SLEEVE_D = 9.0                      # гофротрубка Ø9 (внутр. 7)
MB_V = (8.0, 35.0)                  # плата питания/программатор ESP32-CAM-MB, длина вдоль платы камеры

def camg(u, v, w):
    t = math.radians(CAM_TILT)
    return (u + CAM_C[0], CAM_C[1] + v * math.cos(t) - w * math.sin(t), CAM_C[2] + v * math.sin(t) + w * math.cos(t))

ROUTES = dict(
    servo=[(18.9, 0, 8.5), (26.0, 0, 8.5), (27.0, -10.0, 8.5), (22.0, -19.0, 9.0), (0.0, -19.5, 9.0), (-22.0, -19.0, 9.5), (-24.0, -8.0, 12.0), (-27.0, -3.0, 8.0), E_PT],   # провод серво выходит через проём +X, обходит плиту по -Y и ложится на бобышку сверху
    laser_wires=[[(PADS_X[i], BOARD_REAR + PAD_V, BOARD_TOP + 0.6), (PADS_X[i], BOARD_REAR - 3.0, BOARD_TOP + 0.7), (BUNDLE_X + (i - 1.5) * 1.1, -37.5, 34.4), (BUNDLE_X + (i - 1.5) * 1.1, -44.0, 34.4)] for i in range(4)],
    laser=[(BUNDLE_X, -43.0, 34.4), (BUNDLE_X, -50.0, 33.0), (-12.0, -54.0, 29.0), (-24.0, -44.0, 20.0), (-24.0, -22.0, 14.0), (-24.0, -8.0, 12.0), (-24.0, -2.0, 12.0), E_PT],
    usb=[camg(0, 48.0, -7.0), camg(0, 56.0, -7.0), (-14.0, 70.0, 28.0), (-24.0, 45.0, 18.0), (-24.0, 12.0, 12.0), (-24.0, 2.0, 12.0), E_PT])

# ---------------- напечатанные детали ----------------
def tray_local():
    """Лоток ESP32-CAM в системе платы: начало на объективе (на верхней стороне платы), u=X, v=Y вдоль длины платы, w=Z нормаль."""
    t = box(-15.5, 15.5, -9.0, -2.0, -3.6, -1.6)                  # ближняя поперечина под платой
    t = t.union(box(-15.5, 15.5, 32.6, 34.5, -3.6, -1.6))          # дальняя поперечина
    t = t.union(box(13.9, 15.5, -9.0, 34.5, -3.6, 1.6))            # боковые стенки
    t = t.union(box(-15.5, -13.9, -9.0, 34.5, -3.6, 1.6))
    t = t.union(box(-15.5, 15.5, -9.0, -7.2, -3.6, 3.0))           # упор торца платы
    # стопка: под платой камеры вставляется плата питания ESP32-CAM-MB; боковые стенки и дно ложемента ниже
    t = t.union(box(13.9, 15.5, -9.0, 34.5, -11.0, -3.6)).union(box(-15.5, -13.9, -9.0, 34.5, -11.0, -3.6))
    t = t.union(box(-15.5, 15.5, MB_V[0] - 2.0, MB_V[1] + 2.0, -11.0, -9.4))        # дно под платой MB
    t = t.union(box(-15.5, 15.5, -9.0, MB_V[0] - 2.0, -11.0, -3.6))
    t = t.cut(box(-5.0, 5.0, MB_V[0] + 1.0, MB_V[1] + 1.0, -11.2, -9.3))             # окно под компоненты MB
    for sx in (1, -1):
        for v0 in (8.0, 28.0):                                     # прижимные лапки
            x0, x1 = (12.2, 15.5) if sx > 0 else (-15.5, -12.2)
            t = t.union(box(x0, x1, v0, v0 + 2.0, 1.6, 3.2))
    return t

def base():
    p = box(-24, 24, -16, 20, 0, PL_Z).edges("|Z").fillet(3.0)
    # ложемент серво
    cr = box(-11.2, 22, -8.3, 8.3, PL_Z, 21.0)
    cr = cr.cut(box(-SERVO["x1"] - 0.2, -SERVO["x0"] + 0.2, -6.3, 6.3, PL_Z, 21.0))
    for hx in (5.5 - SERVO["hole_dx"], 5.5 + SERVO["hole_dx"]):
        cr = cr.cut(cyl(hx, 0, 11.0, 21.0, 1.8))                    # под самонарез M2
    cr = cr.cut(box(-SERVO["x0"], 23.0, -5.0, 5.0, PL_Z, PL_Z + 4.0))  # прямоугольный выход проводов серво 10×4 мм с противоположной (+X) стороны
    p = p.union(cr)
    for s in (1, -1):
        y0, y1 = (9.8, 12.8) if s > 0 else (-12.8, -9.8)
        p = p.union(box(-24, 24, y0, y1, PL_Z, 37.7 + DZ))               # направляющие-стенки
        ys0, ys1 = (7.0, 9.8) if s > 0 else (-9.8, -7.0)
        p = p.union(box(-24, 24, ys0, ys1, 27.4 + DZ, 29.6 + DZ))             # полка под рейкой
        yl0, yl1 = (8.3, 9.8) if s > 0 else (-9.8, -8.3)
        p = p.union(box(-24, 24, yl0, yl1, 35.7 + DZ, 37.7 + DZ))             # губа, держит рейку сверху
    # стойка камеры и лазера
    p = p.union(box(-15, 15, 14.5, 17.5, PL_Z, 31.0))
    # полка VL53L1X на наружной стенке направляющей -Y, напротив камеры
    p = p.union(box(-14.0, 14.0, BOARD_REAR - 2.5, -12.0, LASER_Z0 - 4.0, LASER_Z0))
    p = p.union(box(-9.0, 5.0, -46.0, BOARD_REAR - 2.4, LASER_Z0 - 4.0, LASER_Z0))
    p = p.union(box(-1.5, 1.5, -46.0, -12.0, 18.0, LASER_Z0 - 4.0))      # ребро под полкой
    for sx in (HOLE_DX, -HOLE_DX):
        p = p.union(cyl(sx, BOARD_REAR + HOLE_V, LASER_Z0, BOARD_Z0, 6.0))              # стойки 2 мм под плату
        p = p.cut(cyl(sx, BOARD_REAR + HOLE_V, LASER_Z0 - 4.0, BOARD_Z0, 2.6))            # M3 самонарез
    for fx in (-6.5, 1.5):
        p = p.cut(cyl(fx, CLAMP_Y, LASER_Z0 - 4.0, LASER_Z0, 1.7))                        # M2 под скобу проводов
    # ухо под сборщик кабелей (-X), гнездо втулки и гайки M3
    ear = box(-41.0, -24.0, -10.0, 10.0, 0.0, PL_Z).edges("|Z").fillet(3.0)
    p = p.union(ear)
    # бобышка под стяжку убрана; в ухе плиты по центру сквозное окно 8×8 мм для жгута проводов (серво, камера, лазер)
    p = p.cut(box(-36.5, -28.5, -4.0, 4.0, -0.1, PL_Z + 0.1))
    # скоба под стяжку на стойке камеры: кабельная сумка проходит вдоль неё
    p = p.union(box(-19.0, -15.0, 13.2, 20.0, PL_Z, 14.0))
    p = p.cut(box(-19.0, -15.0, 15.4, 17.6, 7.0, 12.0))
    # лоток камеры с наклоном
    tr = tray_local().rotate((0, 0, 0), (1, 0, 0), CAM_TILT).translate(CAM_C)
    p = p.union(tr)
    # крепление: лапа с внешней стороны стенки W1 держателя J6 и две болта M4 через стенку в накладную планку с гайками
    tab = box(2.0, 22.0, WALL_Y1 + 0.1, WALL_Y1 + 0.1 + TAB_T, -23.0, PL_Z)
    p = p.union(tab)
    for (bx, bz) in WALL_BOLTS:
        yo = WALL_Y1 + 0.1 + TAB_T
        p = p.cut(cq.Workplane("XZ").workplane(offset=-(WALL_Y1 - 1.0)).center(bx, bz).circle(2.2).extrude(-(TAB_T + 2.0)))
        p = p.cut(cq.Workplane("XZ").workplane(offset=-(yo - 3.3)).center(bx, bz).circle(4.0).extrude(-4.0))
    return p

def rack(side, finger=True):
    """Рейка + стойка + губка. side=+1: рейка со стороны +Y (губка А, ход в +X). Для губки Б повернуть на 180° вокруг Z."""
    x_in, x_out = G0 / 2, G0 / 2 + 4.0                 # внутренняя и наружная грань стойки губки (в закрытом положении)
    x0 = x_in - 22.0
    pts = [(x0, 9.3), (x0, 7.25)]
    k0 = math.ceil((x0 + 0.5) / math.pi)
    xk = k0 * math.pi
    # зубья: впадины в точках k*pi, зуб посередине между ними
    x = x0
    poly = [(x0, 9.3), (x0, 7.25)]
    k = math.floor(x0 / math.pi)
    while True:
        tc = (k + 0.5) * math.pi                       # центр зуба
        wr, wt = 2.3, 0.6                              # ширина у корня и у вершины
        if tc - wr / 2 > x_out:
            break
        if tc + wr / 2 >= x0 and tc - wr / 2 <= x_out:
            poly += [(max(tc - wr / 2, x0), 7.25), (tc - wt / 2, 5.0), (tc + wt / 2, 5.0), (tc + wr / 2, 7.25)]
        k += 1
    poly = [(min(max(px, x0), x_out), py) for (px, py) in poly]
    poly += [(x_out, 7.25), (x_out, 9.3)]
    # очистка дублей подряд
    clean = [poly[0]]
    for q in poly[1:]:
        if abs(q[0] - clean[-1][0]) > 1e-6 or abs(q[1] - clean[-1][1]) > 1e-6:
            clean.append(q)
    r = cq.Workplane("XY").workplane(offset=RACK_Z0).polyline(clean).close().extrude(RACK_Z1 - RACK_Z0)
    bar = box(x_in, x_out, -4.0, 8.0, RACK_Z1, FINGER_TOP)
    if not finger:
        bar = box(x_in, x_out, 7.25, 9.3, RACK_Z0, RACK_Z1)
    # гнездо накладки на внутренней грани
    bar = bar.cut(box(x_in, x_in + 0.6, -3.0, 7.0, PAD_Z0, PAD_Z1))
    j = r.union(bar)
    # ребро жёсткости у основания пальца
    j = j.union(box(x_in, x_out, 7.0, 9.3, RACK_Z0, RACK_Z1))
    # два отверстия под саморезы для крепления накладки
    for zz in (PAD_Z0 + 5.0, PAD_Z1 - 5.0):
        j = j.cut(cq.Workplane("YZ").workplane(offset=x_in).center(2.0, zz).circle(0.9).extrude(3.0))
    return j

def pinion():
    pts = []
    for k in range(N_TEETH):
        a0 = 2 * math.pi * k / N_TEETH + math.pi / 2     # центр зуба ориентирован на +Y при k=0
        for (r, w) in ((4.75, 1.7), (R_PITCH, 1.36), (7.0, 0.6)):
            pass
        def pol(r, dang):
            return (r * math.cos(a0 + dang), r * math.sin(a0 + dang))
        wroot, wpitch, wtip = 1.7, 1.36, 0.6
        da = lambda r, w: (w / 2) / r
        seq = [pol(4.75, -da(4.75, wroot)), pol(R_PITCH, -da(R_PITCH, wpitch)), pol(7.0, -da(7.0, wtip)),
               pol(7.0, da(7.0, wtip)), pol(R_PITCH, da(R_PITCH, wpitch)), pol(4.75, da(4.75, wroot))]
        pts += seq
    g = cq.Workplane("XY").workplane(offset=PIN_Z0).polyline(pts).close().extrude(PIN_Z1 - PIN_Z0)
    g = g.cut(cyl(0, 0, PIN_Z0, PIN_Z1, 4.9))               # посадка на шлицевой вал серво (под уточнение: сверху рожок с винтом M2)
    g = g.union(cyl(0, 0, PIN_Z1, PIN_Z1 + 0.0, 0.1)) if False else g
    return g

def pad():
    p = box(1.0, 2.6, -3.0, 7.0, PAD_Z0, PAD_Z1)               # TPU 95A накладка 1,6 мм: 0,6 мм в гнезде пальца, 1,0 мм выступает
    for zz in (PAD_Z0 + 5.0, PAD_Z1 - 5.0):
        p = p.cut(cq.Workplane("YZ").workplane(offset=0.9).center(2.0, zz).circle(1.15).extrude(1.8))   # под винты M2×4
    return p


# ---------------- подпружиненная губка А: каретка на рейке + плавающий палец + пружина + регулировочный винт ----------------
SP_FREE, SP_SEAT0 = 12.0, 23.5      # свободная длина пружины; передняя грань упора при настройке по умолчанию
SHOULDER_BACK = 15.0
DEFL_MAX = 4.0                       # ход пальца, мм
CY, CZ = 2.0, 40.0                   # ось канала пружины (в системе губки А)

def carrier_A():
    """Рейка губки А с удлинением и кареткой-каналом (закрытое положение)."""
    j = rack(+1, finger=False)
    j = j.union(box(6.0, 33.0, 7.25, 9.3, RACK_Z0, RACK_Z1))                # продолжение тела рейки под каретку
    car = box(10.0, 33.0, -4.0, 8.0, RACK_Z0, 47.5)
    car = car.cut(box(10.0, 12.0, CY - 3.0, CY + 3.0, CZ - 3.5, CZ + 3.5))   # горловина под шток
    car = car.cut(box(12.0, 28.0, CY - 3.5, CY + 3.5, CZ - 4.0, CZ + 4.0))   # камера пружины
    car = car.cut(cq.Workplane("YZ").workplane(offset=28.0).center(CY, CZ).circle(1.3).extrude(5.0))   # резьба M3 под регулировочный винт
    return j.union(car)

def finger_A():
    x_in = G0 / 2
    plate = box(x_in, x_in + 4.0, -4.0, 8.0, RACK_Z1 + 0.2, FINGER_TOP)
    plate = plate.cut(box(x_in, x_in + 0.6, -3.0, 7.0, PAD_Z0, PAD_Z1))
    for zz in (PAD_Z0 + 5.0, PAD_Z1 - 5.0):
        plate = plate.cut(cq.Workplane("YZ").workplane(offset=x_in).center(2.0, zz).circle(0.9).extrude(3.0))
    stem = box(x_in + 4.0, 15.0, CY - 3.0 + 0.5, CY + 3.0 - 0.5, CZ - 3.5 + 0.5, CZ + 3.5 - 0.5)
    stem = stem.union(box(12.0, SHOULDER_BACK, CY - 3.4, CY + 3.4, CZ - 3.9, CZ + 3.9))      # буртик-упор
    stem = stem.union(cq.Workplane("YZ").workplane(offset=SHOULDER_BACK).center(CY, CZ).circle(1.5).extrude(2.0))   # центрирует пружину
    return plate.union(stem)

def spring_A():
    """Винтовая пружина сжатия: OD 5,6, проволока 0,6, 8,5 мм в рабочем положении, 5 витков."""
    L = SP_SEAT0 - SHOULDER_BACK
    r = 2.5
    helix = cq.Wire.makeHelix(pitch=L / 5.0, height=L, radius=r)
    prof = cq.Workplane("XZ").center(r, 0).circle(0.3)
    sp = prof.sweep(cq.Workplane(obj=helix), isFrenet=True)
    sp = sp.rotate((0, 0, 0), (0, 1, 0), 90)             # ось вдоль +X
    return sp.translate((SHOULDER_BACK, CY, CZ))

def seat_A():
    d = cq.Workplane("YZ").workplane(offset=SP_SEAT0).center(CY, CZ).circle(2.9).extrude(1.5)
    return d.translate((0, 0, 0))

def grub_M3x8():
    """Регулировочный винт M3×8 с плоским торцом: головки нет, шлиц под отвёртку."""
    sh = cq.Workplane("YZ").workplane(offset=25.0).center(CY, CZ).circle(1.5).extrude(8.0)
    return sh.cut(cq.Workplane("XY").box(1.5, 0.5, 2.5).translate((32.2, CY, CZ)))

# ---------------- покупные детали (в системе G) ----------------
def servo():
    s = SERVO
    z0 = SERVO_Z0
    b = box(s["x0"], s["x1"], -s["w"] / 2, s["w"] / 2, z0, z0 + s["h"])
    t = box(s["tab_x0"], s["tab_x1"], -s["w"] / 2, s["w"] / 2, z0 + s["tab_z0"], z0 + s["tab_z0"] + s["tab_t"])
    for hx in (-5.5 - s["hole_dx"], -5.5 + s["hole_dx"]):
        t = t.cut(cyl(hx, 0, z0, z0 + 30, 2.0))
    m = b.union(t)
    m = m.union(cyl(0, 0, z0 + s["h"], z0 + s["h"] + 2.0, 9.8))        # бобышка вала
    m = m.union(cyl(0, 0, z0 + s["h"] + 2.0, z0 + s["h"] + 5.3, 4.8))   # шлицы вала
    m = m.union(cyl(s["x0"] - 2.0, 0, z0 + 2, z0 + 5, 3.0))               # выходной жгут (заглушка-имитация)
    return m.rotate((0, 0, 0), (0, 0, 1), 180)                           # серво развёрнуто: провода на +X, вал остаётся в начале координат

def esp32cam():
    pcb = box(-13.5, 13.5, -7.0, 33.5, -1.6, 0.0)
    cam = box(-4.25, 4.25, -4.25, 4.25, 0.0, 5.5).union(cyl(0, 0, 5.5, 8.8, 7.2))
    mod = box(-9.0, 9.0, 10.0, 26.0, 0.0, 3.1)                    # модуль ESP32-S
    sd = box(-7.5, 7.5, 12.0, 26.5, -4.1, -1.6)                   # слот microSD (снизу)
    hdr = box(-13.5 + 0.6, -13.5 + 3.1, 12.0, 32.3, -4.1, -1.6).union(box(13.5 - 3.1, 13.5 - 0.6, 12.0, 32.3, -4.1, -1.6))
    ant = box(-3, 3, 31.0, 33.5, 0.0, 2.0)
    m = pcb.union(cam).union(mod).union(sd).union(hdr).union(ant)
    return m.rotate((0, 0, 0), (1, 0, 0), CAM_TILT).translate(CAM_C)

def vl53l0x_gy530():
    """Модуль GY-530 (VL53L0X V2), фиолетовая плата 25×12,5×1,2: датчик у переднего края, 6 площадок у заднего. Размеры по фото и описаниям продавцов, ПРОВЕРИТЬ штангенциркулем."""
    r = BOARD_REAR
    pcb = box(-BOARD_L / 2, BOARD_L / 2, r, r + BOARD_W, BOARD_Z0, BOARD_TOP).edges("|Z").fillet(0.8)
    t = BOARD_TOP
    sens = box(-2.2, 2.2, r + 10.0 - 1.2, r + 10.0 + 1.2, t, t + 1.0)
    reg = box(-6.5, -3.5, r + 6.3, r + 8.0, t, t + 1.0)
    parts = [box(3.5, 5.5, r + 6.8, r + 8.0, t, t + 0.8), box(6.5, 8.5, r + 6.8, r + 8.0, t, t + 0.8), box(-9.5, -8.0, r + 3.6, r + 4.8, t, t + 0.6), box(8.0, 9.5, r + 3.6, r + 4.8, t, t + 0.6)]
    m = pcb.union(sens).union(reg)
    for q in parts: m = m.union(q)
    for i, x in enumerate(PADS_X):
        m = m.union(cyl(x, r + PAD_V, t, t + 0.08, 2.0))
        if i < 4:
            m = m.union(cyl(x, r + PAD_V, t, t + 0.9, 1.9))      # пайка проводов к первым четырём площадкам
    for x in (HOLE_DX, -HOLE_DX):
        m = m.cut(cyl(x, r + HOLE_V, BOARD_Z0 - 0.1, t + 0.1, 3.0))
    for x in PADS_X:
        m = m.cut(cyl(x, r + PAD_V, BOARD_Z0 - 0.1, t + 0.05, 1.0)) if False else m
    return m

def wire_clamp():
    """Скоба разгрузки проводов: перемычка над жгутом из 4 проводов, ножки на полке, 2×M2×10."""
    c = box(-8.0, 3.0, CLAMP_Y - 1.5, CLAMP_Y + 1.5, 35.0, 37.5)
    for fx in (-6.5, 1.5):
        c = c.union(box(fx - 1.5, fx + 1.5, CLAMP_Y - 1.5, CLAMP_Y + 1.5, LASER_Z0, 35.0))
        c = c.cut(cyl(fx, CLAMP_Y, LASER_Z0 - 0.1, 37.6, 2.2))
    c = c.cut(box(-5.0, 0.0, CLAMP_Y - 1.6, CLAMP_Y + 1.6, LASER_Z0, 35.0))    # канал под жгут
    return c

def mb_module():
    pcb = box(-13.5, 13.5, MB_V[0], MB_V[1], -5.7, -4.1)
    usb = box(-4.0, 4.0, MB_V[1] - 2.0, MB_V[1] + 3.4, -8.3, -5.7)
    chip = box(-3.0, 3.0, 16.0, 23.0, -7.0, -5.7)
    btn = box(-9.0, -6.0, 11.0, 14.0, -7.2, -5.7).union(box(6.0, 9.0, 11.0, 14.0, -7.2, -5.7))
    m = pcb.union(usb).union(chip).union(btn)
    return m.rotate((0, 0, 0), (1, 0, 0), CAM_TILT).translate(CAM_C)

def microusb_plug():
    body = box(-3.6, 3.6, MB_V[1] + 3.4, MB_V[1] + 13.0, -9.2, -4.8)
    return body.rotate((0, 0, 0), (1, 0, 0), CAM_TILT).translate(CAM_C)


# ---------------- гибкий кабелеукладчик 18×37 (предположение: внутри 18 в высоту × 37 в ширину, снаружи 27×46, шаг 30, R≥48) ----------------
CH = dict(IW=37.0, IH=18.0, OW=46.0, OH=27.0, P=30.0, LEN=28.5, R=48.0, PAD_T=3.0)

def chain_link():
    """Звено цепи вдоль X, начало у x=0, ось по центру сечения. Размеры ПРЕДПОЛОЖЕНЫ, сверить с вашей цепью."""
    L = CH["LEN"]
    b = box(0, L, -CH["OW"] / 2, CH["OW"] / 2, -CH["OH"] / 2, CH["OH"] / 2).edges("|X").fillet(3.0)
    b = b.cut(box(-1, L + 1, -CH["IW"] / 2, CH["IW"] / 2, -CH["IH"] / 2, CH["IH"] / 2))
    for y in (CH["OW"] / 2, -CH["OW"] / 2):
        for x in (4.0, L - 4.0):
            b = b.union(cq.Workplane("XZ").workplane(offset=-y if y > 0 else y).center(x, 0).circle(3.0).extrude(0.8 if y > 0 else -0.8)) if False else b
    return b

def chain_clamp():
    """Хомут цепи на звено: основание 28×64 с 4 отверстиями M3, боковые стенки с защёлкой. Ось цепи вдоль X, низ z=0, ось цепи на z=16,5."""
    t = CH["PAD_T"]; oh = CH["OH"]; ow = CH["OW"]
    base = box(-14, 14, -32, 32, 0, t).edges("|Z").fillet(3.0)
    for s_ in (1, -1):
        y0, y1 = (ow / 2 + 0.3, ow / 2 + 3.3) if s_ > 0 else (-ow / 2 - 3.3, -ow / 2 - 0.3)
        base = base.union(box(-14, 14, y0, y1, 0, t + oh - 1.0))
        lip = (ow / 2 - 3.0, ow / 2 + 3.3) if s_ > 0 else (-ow / 2 - 3.3, -ow / 2 + 3.0)
        base = base.union(box(-14, 14, lip[0], lip[1], t + oh - 1.0, t + oh + 2.0))
    for sx in (-9.0, 9.0):
        for sy in (-29.3, 29.3):
            base = base.cut(cyl(sx, sy, -0.1, t + 0.1, 3.4))
    return base

def chain_adapter():
    """Переход: круглая гофра Ø9 (x=0) -> торец цепи 46×27 с окном 37×18 (x=30). Вдоль X."""
    outer = cq.Workplane("YZ").circle(7.0).workplane(offset=30.0).rect(CH["OW"], CH["OH"]).loft(combine=True)
    inner = cq.Workplane("YZ").circle(SLEEVE_D / 2 + 0.2).workplane(offset=30.0).rect(CH["IW"], CH["IH"]).loft(combine=True)
    m = outer.cut(inner).cut(cq.Workplane("YZ").workplane(offset=-1).circle(SLEEVE_D / 2 + 0.2).extrude(8.0))
    # фланец на торце цепи с 2 отверстиями под стяжки
    m = m.union(box(30.0, 36.0, -CH["OW"] / 2, CH["OW"] / 2, -CH["OH"] / 2, CH["OH"] / 2).cut(box(29.0, 37.0, -CH["IW"] / 2, CH["IW"] / 2, -CH["IH"] / 2, CH["IH"] / 2)))
    return m

def chain_angle_coupler(angle_deg=45.0):
    """Угловая муфта для двух торцов цепи: две рамки 46×27 под углом, соединены клином. Деталь-заготовка для труднодоступных мест."""
    a = math.radians(angle_deg)
    w = CH["OW"]; h = CH["OH"]; L = 20.0
    seg = box(0, L, -w / 2, w / 2, -h / 2, h / 2)
    seg = seg.cut(box(-1, L + 1, -CH["IW"] / 2, CH["IW"] / 2, -CH["IH"] / 2, CH["IH"] / 2))
    seg2 = seg.rotate((0, 0, 0), (0, 1, 0), -angle_deg).translate((L - 0.5, 0, 0))
    return seg.union(seg2)

def collector():
    f = box(-40.5, -23.5, -9.0, 9.0, PL_Z, PL_Z + 3.0).edges("|Z").fillet(2.0)
    b = cyl(COLL[0], COLL[1], -12.0, 17.0, 14.0)
    m = f.union(b)
    m = m.cut(cyl(COLL[0], COLL[1], -13.0, 18.0, SLEEVE_D + 0.4))
    m = m.cut(box(COLL[0], COLL[0] + 12.0, -3.5, 3.5, PL_Z + 3.0, 17.0))            # окно входа жгутов с +X
    for sy in (6.2, -6.2):
        m = m.cut(cyl(-38.0, sy, PL_Z - 0.1, PL_Z + 3.1, 3.4))
    for sy in (6.5, -6.5):
        m = m.cut(box(-27.0, -23.5 - 0.0, sy - 0.8, sy + 0.8, PL_Z - 0.1, PL_Z + 3.1)) if False else m
        m = m.cut(box(-30.0, -26.5, sy - 0.8, sy + 0.8, PL_Z - 0.1, PL_Z + 3.1))      # окна под стяжки
    return m

def clip():
    """Скоба для гофры Ø9: основание 24×14 с двумя отверстиями, защёлкивающийся хомут. Ось гофры вдоль X, низ основания z=0."""
    base = box(-12.0, 12.0, -7.0, 7.0, 0.0, 3.0).edges("|Z").fillet(2.0)
    ring = cq.Workplane("YZ").workplane(offset=-6.0).center(0, 3.0 + 6.0).circle(6.8).extrude(12.0)
    ring = ring.cut(cq.Workplane("YZ").workplane(offset=-7.0).center(0, 3.0 + 6.0).circle(SLEEVE_D / 2 + 0.2).extrude(14.0))
    ring = ring.cut(box(-7.0, 7.0, -3.2, 3.2, 3.0 + 6.0, 3.0 + 14.0))             # прорезь защёлки
    m = base.union(ring)
    for sx in (-8.5, 8.5):
        m = m.cut(cyl(sx, 0, -0.1, 3.1, 3.4))
    m = m.cut(box(-1.2, 1.2, -9.0, 9.0, 3.0, 3.0 + 1.6)) if False else m
    return m

def wall_clamp():
    """Внутренняя планка: прижимает стенку W1 изнутри, гайки M4 в шестигранных карманах."""
    b = box(5.9, 17.9, WALL_Y0 - 6.0, WALL_Y0 - 0.1, -23.0, -0.8).edges("|Y").fillet(1.5)
    for (bx, bz) in WALL_BOLTS:
        b = b.cut(cq.Workplane("XZ").workplane(offset=-(WALL_Y0 - 6.0)).center(bx, bz).circle(2.2).extrude(-6.0))
        b = b.cut(cq.Workplane("XZ").workplane(offset=-(WALL_Y0 - 6.0)).center(bx, bz).polygon(6, 8.2).extrude(-3.4))
    return b

def nut_M4():
    """Гайка M4: 7 мм под ключ, 3,2 мм. Ось Z."""
    return cq.Workplane("XY").polygon(6, 8.08).extrude(3.2).cut(cq.Workplane("XY").circle(2.0).extrude(3.2))

def insert_M3():
    """Латунная вставка M3: Ø4,6 × 5,7, ось Z, торец у z=0, тело в -Z."""
    return cq.Workplane("XY").workplane(offset=-5.7).circle(2.3).extrude(5.7).cut(cq.Workplane("XY").workplane(offset=-5.7).circle(1.5).extrude(5.7))

def screw_(d, L, hd, hk):
    h = cq.Workplane("XY").circle(hd / 2).extrude(hk)
    sh = cq.Workplane("XY").workplane(offset=-L).circle(d / 2).extrude(L)
    return h.union(sh)

if __name__ == "__main__":
    save("ee_base_plate_servo_camera_mount", base(), "printed", "Плита-адаптер на держатель J6, ложемент серво, направляющие реек, стойка и лоток ESP32-CAM, полка VL53L0X, бобышка под стяжку для проводов.", True)
    save("ee_jaw_A", rack(+1), "printed", "Губка А: рейка и палец одной деталью (зеркальна губке Б), без пружинного узла.", True)
    save("ee_jaw_A_carrier", carrier_A(), "printed", "Губка А: рейка с кареткой-каналом для пружины (подпружиненная сторона).", True)
    save("ee_finger_A_floating", finger_A(), "printed", "Плавающий палец губки А со штоком и буртиком, ход 4 мм вдоль X на пружине.", True)
    save("ee_spring_A", spring_A(), "spring", "Пружина сжатия OD 5,6 × 0,6 мм, свободная длина 12 мм (по умолчанию в канале 8,5 мм). Жёсткость 0,5–1,5 Н/мм (ориентир 1 Н/мм).", False)
    save("ee_spring_seat", seat_A(), "printed", "Упор пружины: диск Ø5,8 (печать или шайба), давит регулировочный винт.", True)
    save("ee_grub_M3x8", grub_M3x8(), "screw", "Регулировочный винт M3×8 без головки со шлицем: вращение меняет предварительное сжатие пружины.", False)
    jb = rack(+1).rotate((0, 0, 0), (0, 0, 1), 180)
    save("ee_jaw_B", jb, "printed", "Губка Б (повёрнута на 180° вокруг Z).", True)
    save("ee_pinion_m1_z12", pinion(), "printed", "Шестерня m=1, 12 зубьев, на шлицевой вал серво. Профиль упрощённый (трапеция).", True)
    pa = pad()
    save("ee_pad_A", pa, "printed", "Накладка из гибкого TPU 95A, вставляется в гнездо пальца А.", True)
    save("ee_pad_B", pa.rotate((0, 0, 0), (0, 0, 1), 180), "printed", "Накладка из гибкого TPU 95A, губка Б.", True)
    save("ee_servo_MG90_feedback", servo(), "servo", "Серво MG90S (чёрное, металлические шестерни): корпус 22,8×12,2×25,7, уши 32,5. Высота по фото пользователя (на 3 мм выше прежней модели).", False)
    save("ee_esp32cam_OV2640", esp32cam(), "camera", "Плата ESP32-CAM AI-Thinker 27×40,5 с камерой OV2640 (приблизительно).", False)
    save("ee_vl53l0x_GY530_module", vl53l0x_gy530(), "laser", "Модуль GY-530 (VL53L0X V2, фиолетовая плата 25×12,5): датчик у переднего края, 6 площадок (VIN GND SCL SDA GPIO1 XSHUT) у заднего, 2 отверстия Ø3 (19,3 мм). Размеры приблизительные.", False)
    save("ee_wire_clamp", wire_clamp(), "printed", "Скоба разгрузки проводов лазера: 2×M2×10 в полку.", True)
    save("ee_mb_power_module", mb_module(), "camera", "Плата ESP32-CAM-MB (питание и USB) в стопке под камерой (приблизительно).", False)
    save("ee_microusb_plug", microusb_plug(), "cable", "Штекер micro-USB на плате MB.", False)
    save("ee_wall_clamp_inner", wall_clamp(), "printed", "Внутренняя планка под гайки M4: зажимает стенку W1 держателя J6 с лапой плиты, 2×M4×12.", True)
    save("ee_nut_M4", nut_M4(), "nut", "Гайка M4 (7 мм под ключ, 3,2 мм).", False)
    save("ee_screw_M4x12", screw_(4.0, 12.0, 7.0, 4.0), "screw", "Винт M4×12 с цилиндрической головкой Ø7: лапа плиты и планка через стенку держателя.", False)
    save("ee_screw_M2x4", screw_(2.0, 4.0, 3.8, 2.0), "screw", "Винт M2×4: накладка TPU к пальцу (4 шт).", False)
    save("ee_screw_M2x6", screw_(2.0, 6.0, 3.8, 2.0), "screw", "Винт M2×6: шестерня на вал серво (с шайбой).", False)
    save("ee_washer_M2_d6", cq.Workplane("XY").circle(3.0).circle(1.1).extrude(0.5), "washer", "Шайба M2 с увеличенным наружным Ø6 × 0,5.", False)
    save("ee_nut_M3", cq.Workplane("XY").polygon(6, 6.35).extrude(2.4).cut(cq.Workplane("XY").circle(1.5).extrude(2.4)), "nut", "Гайка M3 (5,5 под ключ, 2,4 мм).", False)
    save("ee_screw_M2x8", screw_(2.0, 8.0, 3.8, 2.0), "screw", "Винт M2×8, крепление серво (2 шт) и лазерного модуля (2 шт) в самонарез.", False)
    json.dump(catalog, open(BASE + "/end_effector_catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(dict(CAM_C=CAM_C, CAM_TILT=CAM_TILT, LASER=dict(apex=[0.0, LASER_SENSOR_Y, BOARD_TOP + 1.0], screws=[[HOLE_DX, BOARD_REAR + HOLE_V], [-HOLE_DX, BOARD_REAR + HOLE_V]], board_top=BOARD_TOP, clamp_feet=[-6.5, 1.5], clamp_y=CLAMP_Y), WALL_BOLTS=WALL_BOLTS, WALL_Y=[WALL_Y0, WALL_Y1], TAB_T=TAB_T, TRAVEL=OPEN_TRAVEL, R_PITCH=R_PITCH,
                   PAD_Z=[PAD_Z0, PAD_Z1], SP_SEAT0=SP_SEAT0, SHOULDER_BACK=SHOULDER_BACK, DEFL_MAX=DEFL_MAX, CH=CH, COLL=COLL, E_PT=E_PT, SLEEVE_D=SLEEVE_D, ROUTES=ROUTES, CY_CZ=[CY, CZ], FINGER_TOP=FINGER_TOP, G2J6_Z=-74.5), open(BASE + "/end_effector_params.json", "w"), indent=1)
