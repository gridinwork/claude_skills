# Натяжители ремня J5 (HTD 246-3M, 12T -> 48T) в звене J5_part.
# Идея владельца: ролик на подшипнике прикручивается винтом M3 в латунную вставку (впаяна в плиту), без пружины.
# Регулировка: сменные ролики разного диаметра на ОДНОМ посадочном месте (Ø14/16/18/20 -> прогиб ремня 2,5/3,5/4,5/5,5 мм).
# Всё считается в локальной системе J5_part (Z вдоль осей шкивов, плита лицевой стороны z=68..74).
# Запуск: python gen_tensioner.py   (cadquery + trimesh + manifold3d)
import os, math, json, shutil
import numpy as np
import cadquery as cq
import trimesh

BASE = "G:/GEC/PAROL/3D/CAD"
STEPD = BASE + "/models_STEP/tensioner"
STL_P = BASE + "/STL/printed_parts/04_Предплечье_J4(красный)"
STL_H = BASE + "/STL/hardware"
PART = STL_P + "/J5_part.STL"
ORIG = STL_P + "/_originals"
for d in (STEPD, ORIG): os.makedirs(d, exist_ok=True)

# ---------- геометрия ремня J5 (локальные координаты J5_part, из сборки) ----------
CS = np.array([104.5, 42.9])      # ось мотора (малый шкив 12T)
CB = np.array([28.5, 42.9])       # ось большого шкива 48T
RS = 12 * 3.0 / (2 * math.pi)     # шаговый радиус 12T
RB = 48 * 3.0 / (2 * math.pi)     # шаговый радиус 48T
BELT_BACK = 0.9                   # наружная (гладкая) сторона ремня над шаговой линией, мм (толщина ремня в модели 1,8)
PLATE_TOP = 74.0                  # лицевая сторона плиты J5_part
PLATE_BOT = 68.0                  # внутренняя сторона плиты (под ней полость)
# ролик
LID_OFF = np.array([-0.05, 8.518, 73.923])   # положение J5_belt_lid в системе J5_part (из сборки)
LID_ROOF_IN = 85.2                          # низ крыши крышки над роликом (J5)
LID_BULGE_TOP = 87.2
LID_WALL = 1.6
RMAX = 7.5
CLR = 0.6
BEARING = dict(d=3.0, D=8.0, T=4.0)     # 693 (3x8x4); 623 (Ø10) в крышку не влезает
ROLLER_L = 8.0                    # длина ролика (2 подшипника 623 по 4 мм), ремень 6 мм
SPACER_H = 0.6                    # зазор между плитой и наружным кольцом подшипника
C_OFF = 3.4                       # расстояние от шаговой линии до оси ролика (наружу): прогиб = R + 0.9 - 3.4
DIAMS = [8.0, 12.0, 13.0, 14.0, 15.0]     # 8 = голые подшипники 693 без трубки (минимальный прогиб)
T_FRAC = 0.50                     # положение ролика вдоль участка (0 - у большого шкива, 1 - у малого)
INSERT = dict(d=3.6, L=4.0, hole_d=3.6)   # латунная вставка владельца: Ø3,6 x 4, отверстие Ø3,6

def geometry():
    C = np.linalg.norm(CS - CB)
    phi = math.asin((RB - RS) / C)
    res = {}
    for name, sg in (("upper", +1), ("lower", -1)):
        n = np.array([math.sin(phi), sg * math.cos(phi)])                 # внешняя нормаль участка
        n = np.array([math.sin(phi), sg * math.cos(phi)])
        Pb = CB + RB * n                                                   # точка касания на большом шкиве
        Ps = CS + RS * n                                                   # на малом
        P = Pb + (Ps - Pb) * T_FRAC
        L = float(np.linalg.norm(Ps - Pb))
        ctr = P + n * C_OFF
        res[name] = dict(n=n.tolist(), span_len=L, pitch_pt=P.tolist(), center=ctr.tolist())
    return res

def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))

def save(name, shape, printed):
    cq.exporters.export(shape, f"{STEPD}/{name}.step")
    cq.exporters.export(shape, f"{(STL_P if printed else STL_H)}/{name}.stl" if False else f"{(STL_P + '/J5_tensioner' if printed else STL_H)}/{name}.stl", tolerance=0.03, angularTolerance=0.1)
    print("saved", name)

os.makedirs(STL_P + "/J5_tensioner", exist_ok=True)

def roller(D):
    # труба Ø D, отверстие под 2 подшипника 623 (Ø10), снизу и сверху фаска 0,4
    r = cq.Workplane("XY").circle(D / 2).circle(BEARING["D"] / 2 + 0.05).extrude(ROLLER_L)
    return r.faces(">Z").edges().chamfer(0.4).faces("<Z").edges().chamfer(0.4)

def spacer():
    return cq.Workplane("XY").circle(2.9).circle(1.7).extrude(SPACER_H)

def screw_round_M3(L):
    head = cq.Workplane("XY").circle(3.0).extrude(2.0)
    head = head.cut(box(-2.0, 2.0, -0.45, 0.45, 1.0, 2.1)).cut(box(-0.45, 0.45, -2.0, 2.0, 1.0, 2.1))   # крестовой шлиц
    shank = cq.Workplane("XY").workplane(offset=-L).circle(1.5).extrude(L)
    return head.union(shank)

def insert_M3():
    ins = cq.Workplane("XY").workplane(offset=-INSERT["L"]).circle(INSERT["d"] / 2).circle(1.5).extrude(INSERT["L"])
    for i in range(6):                                              # накатка (условно)
        ins = ins.cut(cq.Workplane("XY").workplane(offset=-INSERT["L"]).center(1.8 * math.cos(i * math.pi / 3), 1.8 * math.sin(i * math.pi / 3)).circle(0.15).extrude(INSERT["L"]))
    return ins

def main():
    g = geometry()
    for D in DIAMS:
        if D > BEARING["D"] + 1.5:
            save(f"J5_tensioner_roller_D{int(D)}", roller(D), True)
    save("J5_tensioner_spacer_0p6", spacer(), True)
    save("screw_M3x12_round", screw_round_M3(12), False)
    save("insert_M3_brass_3p6x4", insert_M3(), False)
    # ---------- отверстия под вставки в J5_part (вырез в STL) ----------
    if not os.path.exists(ORIG + "/J5_part_ORIG.STL"):
        shutil.copy(PART, ORIG + "/J5_part_ORIG.STL")
    m = trimesh.load(ORIG + "/J5_part_ORIG.STL")
    cuts = []
    for k, v in g.items():
        x, y = v["center"]
        cyl = trimesh.creation.cylinder(radius=INSERT["hole_d"] / 2, height=PLATE_TOP - PLATE_BOT + 2.0, sections=48)
        cyl.apply_translation([x, y, (PLATE_TOP + PLATE_BOT) / 2 + 0.0])
        m = trimesh.boolean.difference([m, cyl], engine="manifold")
        cuts.append((k, x, y))
    m.export(PART)
    print("J5_part modified, watertight:", m.is_watertight, "volume", round(m.volume, 1), cuts)
    # ---------- крышка ремня: карманы под ролики + отверстия под отвёртку ----------
    import glob
    lidp = glob.glob(STL_P + "/J5_belt_lid.STL")[0]
    if not os.path.exists(ORIG + "/J5_belt_lid_ORIG.STL"):
        shutil.copy(lidp, ORIG + "/J5_belt_lid_ORIG.STL")
    lid = trimesh.load(ORIG + "/J5_belt_lid_ORIG.STL")
    for k, v in g.items():
        x, y = v["center"]
        lx, ly = x - LID_OFF[0], y - LID_OFF[1]
        zb = PLATE_TOP - 0.3 - LID_OFF[2]
        bulge = trimesh.creation.cylinder(radius=RMAX + CLR + LID_WALL, height=LID_BULGE_TOP - (PLATE_TOP - 0.3), sections=64)
        bulge.apply_translation([lx, ly, zb + bulge.extents[2] / 2])
        lid = trimesh.boolean.union([lid, bulge], engine="manifold")
        clr = trimesh.creation.cylinder(radius=RMAX + CLR, height=LID_ROOF_IN - (PLATE_TOP - 1.0), sections=64)
        clr.apply_translation([lx, ly, (PLATE_TOP - 1.0 - LID_OFF[2]) + clr.extents[2] / 2])
        lid = trimesh.boolean.difference([lid, clr], engine="manifold")
        drv = trimesh.creation.cylinder(radius=3.3, height=8.0, sections=32)                 # отверстие под отвёртку над винтом ролика
        drv.apply_translation([lx, ly, (LID_ROOF_IN - LID_OFF[2]) + 3.0])
        lid = trimesh.boolean.difference([lid, drv], engine="manifold")
    lid.export(lidp)
    print("lid modified, watertight:", lid.is_watertight, "bounds", lid.bounds.round(1).tolist())
    # ---------- оценка запаса хода ----------
    est = {}
    for D in DIAMS:
        dl = D / 2 + BELT_BACK - C_OFF
        per_span = [2 * dl * dl / v["span_len"] for v in g.values()]
        est[int(D)] = dict(deflection_mm=round(dl, 2), belt_length_absorbed_mm=round(sum(per_span), 2))
    params = dict(frame="J5_part local (Z along pulley axes)", motor_axis=CS.tolist(), big_axis=CB.tolist(), pitch_r=[RS, RB], belt_back=BELT_BACK,
                  plate_top=PLATE_TOP, plate_bot=PLATE_BOT, spacer_h=SPACER_H, roller_len=ROLLER_L, roller_diams=DIAMS, c_off=C_OFF,
                  rollers=g, lid_off=LID_OFF.tolist(), bearing="693 (3x8x4)", estimate=est, insert=INSERT, screw="M3x12 круглая головка (в наличии, длина резьбы 12)",
                  note="Размеры положения ремня по Z и толщина плиты - ПРОВЕРИТЬ по реальной детали")
    json.dump(params, open(BASE + "/tensioner_params.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(est, ensure_ascii=False))




def _rot(v, a):
    c, s_ = math.cos(a), math.sin(a)
    return np.array([c * v[0] - s_ * v[1], s_ * v[0] + c * v[1]])

def taut_path(D, with_rollers=True):
    """Натянутый ремень (шаговая линия): точки пути + длина. Система J5_part (x,y). Нижний участок зеркален верхнему относительно y=42.9."""
    C = float(np.linalg.norm(CS - CB))
    R = D / 2 + BELT_BACK                 # радиус по шаговой линии вокруг ролика
    pts = []
    def arc(c, r, a0, a1, n=40):
        return [c + r * np.array([math.cos(a0 + (a1 - a0) * k / n), math.sin(a0 + (a1 - a0) * k / n)]) for k in range(n + 1)]
    g = geometry()
    cy = CB[1]
    upper = []
    if with_rollers:
        b = np.array(g["upper"]["center"])
        # касательная большой шкив -> ролик (внутренняя): n1 направлена вверх, шкив под линией, ролик над линией
        v = b - CB; d = np.linalg.norm(v); th = math.acos((RB + R) / d); a = math.atan2(v[1], v[0])
        n1 = _rot(np.array([1.0, 0.0]), a + th)
        if n1[1] < 0: n1 = _rot(np.array([1.0, 0.0]), a - th)
        P1a = CB + RB * n1; P1b = b - R * n1
        v2 = b - CS; d2 = np.linalg.norm(v2); th2 = math.acos((RS + R) / d2); a2 = math.atan2(v2[1], v2[0])
        n2 = _rot(np.array([1.0, 0.0]), a2 - th2)
        if n2[1] < 0: n2 = _rot(np.array([1.0, 0.0]), a2 + th2)
        P2b = b - R * n2; P2a = CS + RS * n2
        ang1, ang2 = math.atan2(n1[1], n1[0]), math.atan2(n2[1], n2[0])
        upper = dict(P1a=P1a, P1b=P1b, P2b=P2b, P2a=P2a, a1=ang1, a2=ang2, b=b)
    else:
        phi = math.asin((RB - RS) / C)
        n = np.array([math.sin(phi), math.cos(phi)])
        upper = dict(P1a=CB + RB * n, P2a=CS + RS * n, a1=math.atan2(n[1], n[0]), a2=math.atan2(n[1], n[0]))
    # собрать верхнюю половину пути слева направо: от большого шкива (угол a1) до малого (угол a2)
    path_top = [upper["P1a"]]
    if with_rollers:
        path_top += [upper["P1b"]]
        path_top += arc(upper["b"], R, upper["a1"] + math.pi, upper["a2"] + math.pi, 24)   # дуга по ролику снизу
        path_top += [upper["P2b"], upper["P2a"]]
    else:
        path_top += [upper["P2a"]]
    top = np.array(path_top)
    bot = top.copy(); bot[:, 1] = 2 * cy - bot[:, 1]
    # дуга большого шкива слева: от верхнего угла a1 против часовой до зеркального нижнего (2pi - a1)
    big = arc(CB, RB, 2 * math.pi - upper["a1"], upper["a1"], 90)
    small = arc(CS, RS, -upper["a2"], upper["a2"], 40)
    loop = []
    loop += list(small[::-1]) if False else []
    # порядок: верх (слева направо) -> малый шкив (вниз вокруг справа) -> низ (справа налево) -> большой шкив (вокруг слева)
    loop += list(top)
    loop += list(arc(CS, RS, upper["a2"], -upper["a2"], 40))
    loop += list(bot[::-1])
    loop += list(big)
    P = np.array(loop)
    seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
    return P, float(seg.sum())

def belt_tensioned(D=14):
    from shapely.geometry import Polygon
    P, L = taut_path(D, True)
    P0, L0 = taut_path(D, False)
    poly = Polygon(P).buffer(0)
    ring = poly.buffer(BELT_BACK, 32).difference(poly.buffer(-BELT_BACK, 32))
    mesh = trimesh.creation.extrude_polygon(ring, height=6.0)
    # в систему ремня: u = 104.5 - x, v = 42.9 - y (поворот 180° вокруг Z), z 0..6
    mesh.vertices[:, 0] = CS[0] - mesh.vertices[:, 0]
    mesh.vertices[:, 1] = CS[1] - mesh.vertices[:, 1]
    mesh.invert() if mesh.volume < 0 else None
    out = STL_H + "/belt_HTD3M-246-6_J5_tensioned.stl"
    mesh.export(out)
    return dict(path_free=round(L0, 2), path_with_rollers=round(L, 2), absorbed_mm=round(L - L0, 2)), out

if __name__ == "__main__":
    main()
    est = {}
    for D in DIAMS:
        info, out = belt_tensioned(D)
        est[int(D)] = info
        print("belt D", int(D), info)
    belt_tensioned(14)
    p = json.load(open(BASE + "/tensioner_params.json", encoding="utf-8"))
    p["estimate"] = {str(int(D)): dict(deflection_mm=round(D / 2 + BELT_BACK - C_OFF, 2), **est[int(D)]) for D in DIAMS}
    json.dump(p, open(BASE + "/tensioner_params.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
