# Рельсовая ось J0 на двух стальных валах Ø12 с линейными подшипниками и ШВП 1605 (шаг 5 мм).
# Координаты мировые: ось J1 в начале, низ основания робота на z=0, ось рельса вдоль X, каретка в нулевом положении (t=0).
# Размеры покупных деталей типовые (SK12, BK10/BF10, LM12LUU, гайка SFU1605): ПРОВЕРИТЬ по купленным экземплярам.
import os, math, json
import cadquery as cq

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP/rail_axis"
STL_P = BASE + "/STL/printed_parts/11_Рельсовая_ось_J0"
STL_H = BASE + "/STL/hardware"
for d in (STEPD, STL_P, STL_H): os.makedirs(d, exist_ok=True)
catalog = []
def save(name, shape, kind, note, printed):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{(STL_P if printed else STL_H)}/{name}.stl", tolerance=0.03, angularTolerance=0.1)
    catalog.append(dict(name=name, kind=kind, note=note, printed=printed)); print("saved", name)
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def cyl(x, y, z0, z1, d):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)
def cylx(x0, x1, y, z, d):
    return cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(d / 2).extrude(x1 - x0)

# ---------- параметры ----------
PL_T = 12.0                      # толщина печатной плиты, верх z=0
PL_Y = 76.0                      # половина ширины плиты
SEAM_X = -64.0                   # стык плит А (под основанием J1) и Б (под блоком электроники)
PL_X0, PL_X1 = -190.0, 62.0
LAP = 20.0
BASE_HOLES = [(x, y) for x in (-40.0, 0.0, 40.0) for y in (-52.5, 52.5)]   # 6×M5 основания (по main_base_blocker)
AX_Z = -38.0                     # ось валов и винта
SH_Y = 50.0                      # валы на y=±50
SH_D, SH_L = 12.0, 1000.0        # вал Ø12, длина 1000 (x от -500 до 500)
SK_T = 14.0                      # опора SK12: толщина вдоль вала
BLK_X = (-119.0, -9.0)           # центры блоков подшипников
BLK_L, BLK_W = 60.0, 42.0        # блок: длина вдоль X, ширина по Y
BLK_HOLES = [(sx * 22.0, sy * 16.0) for sx in (-1, 1) for sy in (-1, 1)]     # M4, локально к центру блока
LB_D, LB_L = 21.0, 57.0          # LM12LUU
SC_D, SC_PITCH = 16.0, 5.0       # ШВП 1605
NUT_FL_D, NUT_FL_T, NUT_B_D, NUT_L, NUT_PCD = 48.0, 10.0, 28.0, 42.0, 38.0
BR_X0, BR_X1 = -4.0, 6.0         # вертикальная стенка кронштейна гайки
NUT_X0 = BR_X1                   # фланец гайки прижат к стенке с +X
BR_TAB_HOLES = [(x, y) for x in (-28.0, -10.0) for y in (-20.0, 20.0)]   # M4 снизу в плиту А
BASE_Z = AX_Z - 25.0             # верх основы рельса (оси на 25 мм над опорами)
BOARD_T = 18.0
TABLE_Z = BASE_Z - BOARD_T
BKX = SH_L / 2 - SK_T            # BK10/BF10 на тех же плоскостях: x=±486
COUP_X0, COUP_X1 = BKX + 25.0 + 1.0, BKX + 25.0 + 41.0   # муфта 14/10 Ø30×40: сторона Ø10 к винту
GB_XF = COUP_X1 + 10.0           # фланец выхода редуктора PLE60 (вал Ø14×32 уходит в муфту)
GB_L, MOT_L = 70.0, 56.0         # редуктор от фланца до входа; мотор NEMA23
MBR_X0, MBR_X1 = GB_XF - 8.0, GB_XF
GB_HOLES = [(sx * 24.75, sy * 24.75) for sx in (-1, 1) for sy in (-1, 1)]   # 4×M5 на Ø70
MOT_HOLES = [(sx * 23.57, sy * 23.57) for sx in (-1, 1) for sy in (-1, 1)]  # 4×M5 на 47,14
MBR_FOOT_HOLES = [(550.0, -35.0), (550.0, 35.0)]
TRAVEL = (-330.0, 425.0)
TC_LAP = 20.0                    # нахлёст лотка смены инструмента под плиту Б
TC_BOLTS = [(PL_X0 + 10.0, -62.0), (PL_X0 + 10.0, 62.0)]   # 2×M4×12 (замок лотка)

def plate(side):
    if side == "A":
        p = box(SEAM_X, PL_X1, -PL_Y, PL_Y, -PL_T, 0.0)
        p = p.cut(box(SEAM_X - 0.01, SEAM_X + LAP, -PL_Y - 1, PL_Y + 1, -PL_T / 2 + 0.2, 1.0))
        for (x, y) in BASE_HOLES: p = p.cut(cyl(x, y, -8.5, 0.1, 4.3))
        for (x, y) in BR_TAB_HOLES: p = p.cut(cyl(x, y, -PL_T - 0.1, -PL_T + 9.0, 3.8))
    else:
        p = box(PL_X0, SEAM_X, -PL_Y, PL_Y, -PL_T, 0.0)
        p = p.union(box(SEAM_X - 0.01, SEAM_X + LAP - 0.4, -PL_Y, PL_Y, -PL_T / 2 + 0.2 + 0.4, 0.0))
        p = p.cut(box(-182.0, -152.0, -5.0, 52.0, -8.0, 0.1))
        p = p.cut(box(PL_X0 - 0.01, PL_X0 + TC_LAP, -PL_Y - 1, PL_Y + 1, -PL_T - 1, -PL_T / 2 + 0.6))      # замок с лотком смены инструмента (нижняя половина снята)
        for (x, y) in TC_BOLTS: p = p.cut(cyl(x, y, -PL_T - 0.1, 0.1, 4.5)).cut(cyl(x, y, -4.0, 0.1, 7.5))
    for bx in BLK_X:
        if (side == "A") == (bx > SEAM_X):
            for sy in (-SH_Y, SH_Y):
                for (hx, hy) in BLK_HOLES:
                    x, y = bx + hx, sy + hy
                    p = p.cut(cyl(x, y, -PL_T - 0.1, 0.1, 4.5)).cut(cyl(x, y, -4.2, 0.1, 7.5))
    for (x, y) in [(SEAM_X + 10.0, -55.0), (SEAM_X + 10.0, 55.0)]:
        p = p.cut(cyl(x, y, -PL_T - 0.1, 0.1, 4.5))
        if side == "A": p = p.cut(cq.Workplane("XY").workplane(offset=-PL_T - 0.1).center(x, y).polygon(6, 8.4).extrude(3.4))
        else: p = p.cut(cyl(x, y, -4.0, 0.1, 7.5))
    return p

def bearing_block():
    """Блок под LM12LUU: начало на оси подшипника, X вдоль вала, верх z=+26 (низ плиты), низ z=-14."""
    b = box(-BLK_L / 2, BLK_L / 2, -BLK_W / 2, BLK_W / 2, -14.0, 26.0).edges("|X").fillet(3.0)
    b = b.cut(cylx(-BLK_L / 2 - 1, BLK_L / 2 + 1, 0, 0, LB_D + 0.3))
    for (hx, hy) in BLK_HOLES: b = b.cut(cyl(hx, hy, 6.0, 26.1, 3.3))
    return b

def nut_bracket():
    """Кронштейн гайки: вертикальная стенка (фланец гайки с +X) и полка вдоль плиты А снизу."""
    zc = AX_Z
    wall = box(BR_X0, BR_X1, -32.0, 32.0, BASE_Z + 3.0, -PL_T)
    tab = box(-34.0, BR_X1, -32.0, 32.0, -PL_T - 8.0, -PL_T)
    m = wall.union(tab)
    m = m.cut(cylx(BR_X0 - 1, BR_X1 + 1, 0, zc, SC_D + 6.0))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        cy_, cz_ = NUT_PCD / 2 * math.cos(a), zc + NUT_PCD / 2 * math.sin(a)
        m = m.cut(cylx(BR_X0 - 1, BR_X1 + 1, cy_, cz_, 5.5))
        m = m.cut(cq.Workplane("YZ").workplane(offset=BR_X0 - 0.1).center(cy_, cz_).polygon(6, 9.2).extrude(4.2))
    for (x, y) in BR_TAB_HOLES: m = m.cut(cyl(x, y, -PL_T - 8.1, -PL_T + 0.1, 4.5))
    return m

def motor_bracket():
    """Кронштейн редуктора PLE60 на полу (мотор с редуктором свисает за торец основы): стенка 8 мм, Ø51 под пилот, 4×M5 на Ø70."""
    zc = AX_Z
    w = box(MBR_X0, MBR_X1, -45.0, 45.0, TABLE_Z, zc + 36.0).edges("|X").fillet(3.0)
    w = w.cut(cylx(MBR_X0 - 1, MBR_X1 + 1, 0, zc, 51.0))
    for (hy, hz) in GB_HOLES: w = w.cut(cylx(MBR_X0 - 1, MBR_X1 + 1, hy, zc + hz, 5.5))
    foot = box(538.0, MBR_X1, -45.0, 45.0, TABLE_Z, TABLE_Z + 8.0)
    m = w.union(foot)
    for sy in (-1, 1): m = m.union(box(540.0, MBR_X0, sy * 31.0 - 2.0, sy * 31.0 + 2.0, TABLE_Z, TABLE_Z + 55.0))
    for (hx, hy) in MBR_FOOT_HOLES: m = m.cut(cyl(hx, hy, TABLE_Z - 0.1, TABLE_Z + 8.1, 5.5))
    return m

# ---------- покупное ----------
def shaft():
    return cylx(-SH_L / 2, SH_L / 2, 0, 0, SH_D)

def ballscrew():
    thr = cylx(-SH_L / 2 + SK_T, SH_L / 2 - SK_T, 0, 0, SC_D)
    j1 = cylx(-SH_L / 2 + SK_T - 29.0, -SH_L / 2 + SK_T, 0, 0, 10.0)
    j2 = cylx(SH_L / 2 - SK_T, SH_L / 2 - SK_T + 43.0, 0, 0, 10.0)
    return thr.union(j1).union(j2)

def ballnut():
    """Гайка SFU1605: фланец Ø48×10 с 4 отверстиями Ø5,5 на Ø38, корпус Ø28×42. Ось X, фланец на x=0..10, корпус вправо."""
    fl = cylx(0, NUT_FL_T, 0, 0, NUT_FL_D).union(cylx(NUT_FL_T, NUT_L, 0, 0, NUT_B_D))
    fl = fl.cut(cylx(-1, NUT_L + 1, 0, 0, SC_D))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        fl = fl.cut(cylx(-1, NUT_FL_T + 1, NUT_PCD / 2 * math.cos(a), NUT_PCD / 2 * math.sin(a), 5.5))
    return fl

def lm12luu():
    return cylx(-LB_L / 2, LB_L / 2, 0, 0, LB_D).cut(cylx(-LB_L / 2 - 1, LB_L / 2 + 1, 0, 0, SH_D))

def sk12():
    """Опора вала SK12: начало на оси вала, X вдоль вала (толщина 14), низ z=-25 (ось на 25 мм над основой, прокладка 2 мм)."""
    b = box(-SK_T / 2, SK_T / 2, -21.0, 21.0, -25.0, 9.5).edges("|X").fillet(4.0)
    return b.cut(cylx(-SK_T / 2 - 1, SK_T / 2 + 1, 0, 0, SH_D))

def bk_bf():
    """Опора винта BK10/BF10: начало на оси винта, X вдоль винта (длина 25), низ z=-25, отверстие Ø10."""
    b = box(-12.5, 12.5, -30.0, 30.0, -25.0, 14.0).edges("|X").fillet(3.0)
    return b.cut(cylx(-13.5, 13.5, 0, 0, 10.0))

def coupler():
    c = cylx(0, 40.0, 0, 0, 30.0)
    return c.cut(cylx(-1, 20.0, 0, 0, 10.0)).cut(cylx(19.0, 41.0, 0, 0, 14.0))

def nema23(L=MOT_L):
    """Мотор NEMA23 57×57×L: z=0 на фронтальной плоскости, корпус в -Z, вал Ø8×21, пилот Ø38,1×1,6, 4×M5 на 47,14."""
    body = cq.Workplane("XY").workplane(offset=-L).rect(56.4, 56.4).extrude(L).edges("|Z").chamfer(4.0)
    m = body.union(cq.Workplane("XY").circle(19.05).extrude(1.6)).union(cq.Workplane("XY").circle(4.0).extrude(21.0))
    m = m.cut(cq.Workplane("XY").workplane(offset=7.0).center(4.0, 0).rect(1.0, 8.0).extrude(14.0))
    for (hx, hy) in MOT_HOLES: m = m.cut(cyl(hx, hy, -8.0, 0.1, 4.2))
    return m

def gearbox_ple60():
    """Планетарный редуктор 60 мм для NEMA23: z=0 на выходном фланце, вал Ø14×32 в +Z, тело в -Z (общая длина 70 до входа)."""
    fo = box(-30.0, 30.0, -30.0, 30.0, -12.0, 0.0).edges("|Z").chamfer(4.0)
    for (hx, hy) in GB_HOLES: fo = fo.cut(cyl(hx, hy, -12.0, 0.1, 4.2))
    body = cq.Workplane("XY").workplane(offset=-60.0).circle(26.0).extrude(48.0)
    fi = box(-30.0, 30.0, -30.0, 30.0, -70.0, -60.0).edges("|Z").chamfer(4.0)
    for (hx, hy) in MOT_HOLES: fi = fi.cut(cyl(hx, hy, -70.1, -59.9, 5.5))
    fi = fi.cut(cq.Workplane("XY").workplane(offset=-70.1).circle(19.5).extrude(1.8))
    m = fo.union(body).union(fi).union(cq.Workplane("XY").circle(25.0).extrude(3.0)).union(cq.Workplane("XY").circle(7.0).extrude(32.0))
    return m

def board():
    return box(-SH_L / 2 - 36.0, BKX + 49.0, -90.0, 90.0, TABLE_Z, BASE_Z)

def nut_M5():
    return cq.Workplane("XY").polygon(6, 9.2).extrude(4.0).cut(cq.Workplane("XY").circle(2.5).extrude(4.0))

if __name__ == "__main__":
    save("rail_plate_A_robot_base", plate("A"), "printed", "Плита А рельсовой оси: под основание J1 (6×M5), 2 блока подшипников, кронштейн гайки ШВП, замок с плитой Б.", True)
    save("rail_plate_B_electronics", plate("B"), "printed", "Плита Б: под блок электроники, 2 блока подшипников, язык нахлёста на плиту А.", True)
    save("rail_bearing_block", bearing_block(), "printed", "Блок под линейный подшипник LM12LUU (Ø21×57), 4 блока, винты M4×20 сверху через плиту.", True)
    save("rail_nut_bracket", nut_bracket(), "printed", "Кронштейн гайки ШВП 1605: стенка под фланец (4×M5×25 с гайками) и полка под плиту А (4×M4).", True)
    save("rail_motor_bracket", motor_bracket(), "printed", "Кронштейн редуктора PLE60 с мотором NEMA23: стенка 8 мм на полу за торцом основы, 4×M5 на Ø70.", True)
    save("rail_shaft_d12_L1000", shaft(), "rail", "Стальной вал Ø12×1000 (2 шт).", False)
    save("rail_ballscrew_SFU1605", ballscrew(), "rail", "ШВП 1605 (шаг 5 мм): резьба около 1000, цапфы Ø10. Размеры ориентировочные.", False)
    save("rail_ballnut_SFU1605", ballnut(), "rail", "Гайка SFU1605: фланец Ø48×10, 4×Ø5,5 на Ø38, корпус Ø28×42.", False)
    save("rail_linear_bearing_LM12LUU", lm12luu(), "rail", "Линейный подшипник LM12LUU Ø21×57 (4 шт).", False)
    save("rail_support_SK12", sk12(), "rail", "Опора вала SK12 (4 шт).", False)
    save("rail_support_BK10_BF10", bk_bf(), "rail", "Опоры винта BK10 (фиксированная) и BF10 (плавающая).", False)
    save("rail_coupler_14x10", coupler(), "rail", "Муфта 14/10, Ø30×40.", False)
    save("rail_base_board", board(), "rail", "Основа рельса (заглушка): фанера, алюминиевая плита или профиль 1130×180×18, материал выбрать.", False)
    save("motor_NEMA23_L56", nema23(), "motor", "Мотор NEMA23 57×57×56, вал Ø8×21 с лыской, 4×M5 на 47,14 (типовой, ПРОВЕРИТЬ по купленному).", False)
    save("gearbox_PLE60_NEMA23", gearbox_ple60(), "gearbox", "Планетарный редуктор 60 мм для NEMA23: выход Ø14×32, фланец 60×60, 4×M5 на Ø70 (передаточное уточнить).", False)
    save("rail_nut_M5", nut_M5(), "nut", "Гайка M5 (8 мм под ключ, 4 мм).", False)
    json.dump(dict(PL_T=PL_T, SEAM_X=SEAM_X, BASE_HOLES=BASE_HOLES, AX_Z=AX_Z, SH_Y=SH_Y, SH_L=SH_L, SK_T=SK_T, BLK_X=list(BLK_X), BLK_HOLES=BLK_HOLES, NUT_X0=NUT_X0, NUT_PCD=NUT_PCD, BR_X0=BR_X0, BR_X1=BR_X1,
                   BR_TAB_HOLES=BR_TAB_HOLES, BASE_Z=BASE_Z, TABLE_Z=TABLE_Z, BKX=BKX, COUP_X0=COUP_X0, GB_XF=GB_XF, GB_L=GB_L, GB_HOLES=GB_HOLES, MOT_HOLES=MOT_HOLES, MBR_FOOT_HOLES=MBR_FOOT_HOLES, MBR_X0=MBR_X0, SC_PITCH=SC_PITCH, TRAVEL=list(TRAVEL),
                   SEAM_BOLTS=[[SEAM_X + 10.0, -55.0], [SEAM_X + 10.0, 55.0]], PL_X=[PL_X0, PL_X1]),
              open(BASE + "/rail_axis_params.json", "w"), indent=1)
    json.dump(catalog, open(BASE + "/rail_axis_catalog.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
