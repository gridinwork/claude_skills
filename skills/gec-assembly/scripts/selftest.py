# -*- coding: utf-8 -*-
"""
Самотест навыка gec-assembly: вызывает каждую функцию каждого модуля и печатает ПРОШЛО/УПАЛО.
Запуск (нужна сцена PAROL6_assembly.blend):
    blender -b G:/GEC/PAROL/3D/PAROL6_assembly.blend --python selftest.py -- [quick]
Итог: строка 'SELFTEST: N прошло, M упало'. Навык считается исправным, только если M = 0.
"""
import sys, os, time, math, json, traceback, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import asm, asm_plus as P, asm_mates as AM, asm_view as V, asm_strength as S, asm_toolbox as T

QUICK = "quick" in sys.argv
RES = []
def case(name):
    def deco(fn):
        t0 = time.time()
        try:
            msg = fn(); RES.append((name, True, msg or "", time.time() - t0)); print("ПРОШЛО  %-46s %s (%.1fс)" % (name, msg or "", time.time() - t0), flush=True)
        except Exception as e:
            RES.append((name, False, repr(e), time.time() - t0)); print("УПАЛО   %-46s %r" % (name, e), flush=True); traceback.print_exc(limit=3)
        return fn
    return deco
def need(cond, msg):
    if not cond: raise AssertionError(msg)
Q0 = {k: 0.0 for k in asm.JOINTS}
def cube(name, size, loc):
    me = bpy.data.meshes.new(name); h = np.array(size) / 2.0
    V_ = [(x, y, z) for x in (-h[0], h[0]) for y in (-h[1], h[1]) for z in (-h[2], h[2])]
    F_ = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(V_, [], F_); me.update(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = loc; bpy.context.view_layer.update(); return o

# ============================================================ asm.py
@case("профиль по умолчанию = точный")
def _():
    need(P._profile[0] == "точный", "по умолчанию должен быть точный, а не %s" % P._profile[0]); return "точный"
@case("asm: limits / get_pose / set_pose")
def _():
    L = asm.limits(); need(set(L) == set(asm.JOINTS), "нет осей"); asm.clear_anim(); asm.set_pose(dict(J1=20.0)); need(abs(asm.get_pose()["J1"] - 20) < 1e-9, "поза не записалась"); asm.set_pose(Q0); return str({k: tuple(round(x) for x in v) for k, v in L.items()})
@case("asm: драйверы двигают конец (wm, ee_matrix)")
def _():
    a = asm.ee_matrix().translation.copy(); asm.set_pose(dict(J1=30.0)); b = asm.ee_matrix().translation.copy(); asm.set_pose(Q0)
    need((a - b).length > 50, "конец не сдвинулся: драйверы не пересчитались"); return "сдвиг %.0f мм" % (a - b).length
@case("asm: solve_ik (медленный вариант)")
def _():
    asm.set_pose(dict(J1=15, J2=10, J3=-15, J4=20, J5=25, J6=10)); T_ = asm.ee_matrix(); asm.set_pose(Q0)
    q, err, ok = asm.solve_ik(T_, iters=200); asm.set_pose(Q0); need(ok and err < 0.3, "ошибка %.3f" % err); return "ошибка %.3f мм" % err
@case("asm: solve_mates + DOF на брусках (4 шага, конфликт)")
def _():
    A = cube("T_A", (40, 40, 10), (0, 0, 0)); B = cube("T_B", (20, 20, 20), (37, 11, 63)); B.rotation_euler = (0.3, 0.2, 0.5); bpy.context.view_layer.update()
    m = [dict(type="plane_distance", value=0.5, a=dict(obj="T_A", p=(0, 0, 5), n=(0, 0, 1)), b=dict(obj="T_B", p=(0, 0, -10), n=(0, 0, -1)))]
    d = [asm.solve_mates("T_B", m)["dof_left"]]
    m.append(dict(type="parallel", a=dict(obj="T_A", p=(20, 0, 0), n=(1, 0, 0)), b=dict(obj="T_B", p=(10, 0, 0), n=(1, 0, 0)))); d.append(asm.solve_mates("T_B", m)["dof_left"])
    m.append(dict(type="plane_distance", value=3.0, a=dict(obj="T_A", p=(20, 0, 0), n=(1, 0, 0)), b=dict(obj="T_B", p=(10, 0, 0), n=(-1, 0, 0)))); d.append(asm.solve_mates("T_B", m)["dof_left"])
    m.append(dict(type="plane_coincident", a=dict(obj="T_A", p=(0, 20, 0), n=(0, 1, 0)), b=dict(obj="T_B", p=(0, 10, 0), n=(0, -1, 0)))); r = asm.solve_mates("T_B", m); d.append(r["dof_left"])
    need(d == [3, 2, 1, 0], "DOF %s" % d); need(not r["failed"], "не выполнено")
    bad = asm.solve_mates("T_B", m + [dict(type="plane_distance", value=9.0, a=dict(obj="T_A", p=(0, 0, 5), n=(0, 0, 1)), b=dict(obj="T_B", p=(0, 0, -10), n=(0, 0, -1)))], apply=False)
    need(len(bad["failed"]) >= 1, "конфликт не обнаружен"); return "DOF %s, конфликт найден" % d
@case("asm: planar_faces")
def _():
    f = asm.planar_faces(bpy.data.objects["T_A"], min_area=10); need(len(f) == 6, "граней %d" % len(f)); return "6 граней куба"

# ============================================================ asm_plus.py
rig = None
@case("plus: Rig строится, FK = Blender")
def _():
    global rig; rig = P.Rig(); q = dict(J1=-40, J2=20, J3=-30, J4=60, J5=-50, J6=90); asm.set_pose(q); E = np.array(asm.wm(bpy.data.objects[asm.EE])); F = rig.ee(q); asm.set_pose(Q0)
    d = np.linalg.norm(E[:3, 3] - F[:3, 3]); need(d < 0.01, "FK расхождение %.4f мм" % d); n = "J5_part"; M = rig.fk(q); asm.set_pose(q); Wb = np.array(asm.wm(bpy.data.objects[n])); asm.set_pose(Q0)
    e2 = np.abs(Wb - rig.obj_matrix(n, M)).max(); need(e2 < 1e-3, "матрица детали расходится %.5f" % e2); return "EE %.4f мм, деталь %.5f" % (d, e2)
@case("plus: IK полная, с замороженной осью, недостижимая")
def _():
    T_ = rig.ee(dict(J1=20, J2=15, J3=-20, J4=30, J5=40, J6=25)); q, pe, ae, ok = rig.ik(T_); need(ok, "полный IK не сошёлся %.3f/%.3f" % (pe, ae))
    q2, pe2, ae2, ok2 = rig.ik(T_, fixed=["J1"], pos_only=True); need(abs(q2["J1"]) < 1e-9, "ось J1 не заморожена")
    q3, pe3, ae3, ok3 = rig.ik(np.block([[np.eye(3), np.array([[2500.0], [0], [300]])], [np.zeros((1, 3)), np.ones((1, 1))]]), pos_only=True); need(not ok3, "недостижимая цель принята")
    need(all(rig.lim[j][0] - 1e-6 <= q3[j] <= rig.lim[j][1] + 1e-6 for j in asm.JOINTS), "предел нарушен"); return "ошибка %.3f мм; недостижимая отвергнута" % pe
@case("plus: глубина проникновения и зазор на кубах")
def _():
    def tree(c, size):
        h = np.array(size) / 2.0; v = np.array([(x, y, z) for x in (-h[0], h[0]) for y in (-h[1], h[1]) for z in (-h[2], h[2])]) + np.array(c)
        f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
        return v, f, BVHTree.FromPolygons(v.tolist(), f)
    va, fa, ta = tree((0, 0, 0), (10, 10, 10)); vb, fb, tb = tree((8, 0, 0), (10, 6, 6))
    n, dep = P.pair_depth(va, fa, ta, vb, fb, tb); need(n > 0 and abs(dep - 2.0) < 0.3, "глубина %.3f (нужно ~2)" % dep)
    vc, fc, tc = tree((12, 0, 0), (10, 10, 10)); n2, dep2 = P.pair_depth(va, fa, ta, vc, fc, tc); need(n2 == 0, "ложное пересечение")
    g = P.min_gap_between(va, ta, vc, tc); need(abs(g - 2.0) < 0.2, "зазор %.3f (нужно 2)" % g); return "глубина %.2f, зазор %.2f" % (dep, g)
col = None
@case("plus: Collider2 строится, базовая поза чиста")
def _():
    global col; col = P.Collider2(rig); r = col.check(Q0); need(not r["collisions"], "коллизии в нулевой позе %s" % r["collisions"][:2]); return "пар в базе %d" % len(col.base)
@case("plus: Collider2 без ложных срабатываний на поворотах")
def _():
    for pose in (dict(J5=90), dict(J4=100, J5=-80), dict(J2=45, J3=-90)):
        r = col.check({**Q0, **pose}); need(not r["collisions"], "ложная коллизия %s %s" % (pose, r["collisions"][:2]))
    return "3 позы чисты"
@case("plus: подсветка и снятие")
def _():
    P.highlight(dict(collisions=[("J5_part", "J5_motor", 1.0)], tight=[], risk=[])); c = tuple(bpy.data.objects["J5_part"].color); need(c[0] > 0.9 and c[1] < 0.2, "не красный"); P.clear_highlight()
    need(tuple(bpy.data.objects["J5_part"].color) != c, "цвет не вернулся"); return "ок"
@case("plus: профили допусков и fit()")
def _():
    for nm in P.PROFILES: P.set_profile(nm); need(P.fit("motor") > 0 and P.profile()["min_gap"] > 0, nm)
    P.set_profile("обычный"); need(abs(P.fit("motor") - 0.5) < 1e-9, "motor != 0.5"); return "3 профиля"
@case("plus: достижимость и is_reachable")
def _():
    r = P.reach_cloud(rig, n=600, make_object=False); need(r["radius_max"] > 300, "радиус %.0f" % r["radius_max"]); ok1 = P.is_reachable(rig, rig.ee(dict(J2=20, J3=-30))[:3, 3])[0]; need(ok1, "достижимая точка отвергнута"); return "радиус до %.0f мм" % r["radius_max"]
@case("plus: массы, моменты, worst_loads")
def _():
    m, per = P.link_masses(rig); tot = sum(v[0] for v in m.values()); need(2.0 < tot < 15.0, "масса %.2f кг неправдоподобна" % tot)
    L = P.loads(rig, dict(J2=40, J3=-60), 0.5); need(all(math.isfinite(v) for v in L.values()), "NaN"); w = P.worst_loads(rig, n=200, payload_kg=0.5); need(max(abs(v[0]) for v in w.values()) > 0.1, "моменты нулевые")
    return "масса %.2f кг, J2 макс %.2f Н·м" % (tot, abs(w["J2"][0]))
@case("plus: допуски Монте-Карло и цепочка")
def _():
    r = P.tolerance_mc(rig, dict(J2=30, J3=-40), n=100); need(r["max_mm"] > 0, "нулевой разброс"); s = P.stackup([0.5, 0.5, 0.3, 0.3]); need(s["worst_min"] < s["rss_min"] < s["nominal"], "цепочка"); return "максимум %.2f мм" % r["max_mm"]
@case("plus: URDF пишется и читается")
def _():
    import xml.etree.ElementTree as ET; p = os.path.join(tempfile.mkdtemp(), "p.urdf"); P.export_urdf(rig, p); root = ET.parse(p).getroot()
    need(len(root.findall("joint")) == 7 and len(root.findall("link")) == 8, "состав"); lim = root.find("joint[@name='J2']/limit"); need(float(lim.get("lower")) < 0 < float(lim.get("upper")), "пределы J2"); return "7 сочленений, 8 звеньев"
@case("plus: sweep_axis (J5)" + (" [пропущен quick]" if QUICK else ""))
def _():
    if QUICK: return "пропущен"
    r = P.sweep_axis(rig, col, "J5", step=30.0); need(set(r) == {"plus", "minus"}, "формат"); return str(r)
@case("plus: insertion_path на кубах (найдено свободное направление)")
def _():
    a = cube("T_mov", (10, 10, 10), (500, 0, 0)); b = cube("T_wall", (10, 10, 10), (500, 0, -9)); b2 = cube("T_wall2", (30, 30, 3), (500, 0, -16))
    # добавить в rig как объекты звена 0
    for n_, o in (("T_mov", a), ("T_wall", b), ("T_wall2", b2)):
        me = o.data; v = np.array([tuple(x.co) for x in me.vertices]); me.calc_loop_triangles(); rig.objs[n_] = dict(link=0, v=v, f=[tuple(t.vertices) for t in me.loop_triangles], rel=np.array(asm.wm(o)), fast=False, hw="")
    best, table = P.insertion_path(rig, ["T_mov"], ["T_wall", "T_wall2"], length=30, samples=6); need(best is not None and table["+z"] <= 0.2 and table["-z"] > 0.2, "таблица %s" % table); return "лучшее %s" % best

# ============================================================ asm_mates.py
@case("mates: цилиндры (отверстие/вал) на реальных деталях")
def _():
    c = AM.cylinders("J5_bearing"); k = {(x["kind"], round(x["r"], 1)) for x in c}; need(("hole", 15.0) in k and ("shaft", 23.5) in k, "найдено %s" % k)
    c2 = AM.cylinders("Вставка_M3_M3x8_J5_part") if "Вставка_M3_M3x8_J5_part" in bpy.data.objects else []; return str(sorted(k))
@case("mates: фальшивых цилиндров на кубе нет")
def _():
    need(len(AM.cylinders("T_A")) == 0, "куб дал цилиндры"); return "ок"
@case("mates: подбор посадок и соосность + торец")
def _():
    bpy.ops.mesh.primitive_cylinder_add(radius=5.0, depth=20, vertices=64, location=(100, 100, 100)); sh = bpy.context.active_object; sh.name = "T_вал"
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 400)); blk = bpy.context.active_object; blk.name = "T_блок"; blk.scale = (30, 30, 30); bpy.ops.object.transform_apply(scale=True)
    bpy.ops.mesh.primitive_cylinder_add(radius=5.3, depth=40, vertices=64, location=(0, 0, 400)); cut = bpy.context.active_object; cut.name = "T_cut"
    m = blk.modifiers.new("b", "BOOLEAN"); m.operation = 'DIFFERENCE'; m.object = cut; m.solver = 'EXACT'; bpy.context.view_layer.objects.active = blk; bpy.ops.object.modifier_apply(modifier="b"); bpy.data.objects.remove(cut); bpy.context.view_layer.update()
    P.set_profile("обычный"); f = AM.find_fits("T_блок", "T_вал", clearance=0.3); need(f and abs(f[0]["clearance"] - 0.3) < 0.01, "посадка не найдена"); mates = AM.mate_concentric(f[0], flush="start")
    r = asm.solve_mates("T_вал", mates); st = AM.status("T_вал", mates); need(r["dof_left"] == 1 and not st["conflict"], "DOF %d" % r["dof_left"])
    p = np.array(sh.matrix_world.translation); need(abs(p[0]) < 0.01 and abs(p[1]) < 0.01, "вал не на оси %s" % p.round(3)); return "DOF 1, вал на оси"
@case("mates: сохранение/загрузка/перенос")
def _():
    f = AM.find_fits("T_блок", "T_вал", clearance=0.3); mates = AM.mate_concentric(f[0], flush="start"); p = os.path.join(tempfile.mkdtemp(), "m.json"); AM.save_mates(p, "T_вал", mates); mv, m2 = AM.load_mates(p)
    need(mv == "T_вал" and len(m2) == len(mates), "загрузка"); cm = AM.copy_mates(m2, {"T_вал": "X"}); need(cm[0]["b"]["obj"] == "X" and m2[0]["b"]["obj"] == "T_вал", "перенос"); return "ок"
@case("mates: explode / implode возвращает позиции")
def _():
    names = ["J5_part", "J5_motor", "wrist", "Elbow_part"]; before = {n: np.array(asm.wm(bpy.data.objects[n])).copy() for n in names}
    AM.explode(rig, 1.0, names=names); moved = max(np.linalg.norm(np.array(asm.wm(bpy.data.objects[n]))[:3, 3] - before[n][:3, 3]) for n in names); need(moved > 5, "не раздвинулось %.2f" % moved)
    AM.implode(); d = max(np.abs(np.array(asm.wm(bpy.data.objects[n])) - before[n]).max() for n in names); need(d < 1e-3, "implode не вернул %.5f" % d); return "сдвиг %.0f мм, возврат %.1e" % (moved, d)

# ============================================================ asm_view.py
@case("view: ghost / unghost")
def _():
    n = V.ghost("J5_part", 0.3); a = bpy.data.objects["J5_part"].material_slots[0].material.diffuse_color[3]; need(n == 1 and abs(a - 0.3) < 1e-6, "альфа %.2f" % a)
    V.unghost(); need(not bpy.data.objects["J5_part"].material_slots[0].material.name.startswith("asm_ghost"), "материал не вернулся"); return "ок"
@case("view: hide / show / isolate / restore_view")
def _():
    need(V.hide("J5_belt_lid") == 1 and bpy.data.objects["J5_belt_lid"].hide_get(), "hide"); V.show("J5_belt_lid"); need(not bpy.data.objects["J5_belt_lid"].hide_get(), "show")
    V.isolate(["J5_part"]); need(bpy.data.objects["J5_motor"].hide_get() and not bpy.data.objects["J5_part"].hide_get(), "isolate"); V.restore_view()
    need(not any(o.hide_get() for o in bpy.data.objects if o.type == 'MESH' and o.name in ("J5_part", "J5_motor", "wrist")), "restore"); return "ок"
@case("view: разрез с крышкой и очистка")
def _():
    c = bpy.data.objects["J5_part"].matrix_world.translation; n, cap = V.section(["J5_part", "J5_motor"], "Y", float(c.y) + 20.0); need(n == 2 and cap == 2, "n=%d cap=%d" % (n, cap))
    need(bpy.data.objects.get("J5_part_cut") is not None, "нет копии"); V.section_clear(); need(bpy.data.objects.get("J5_part_cut") is None and not bpy.data.objects["J5_part"].hide_get(), "очистка"); return "2 детали, обе закрыты"
@case("view: section_scan пишет картинки" + (" [пропущен quick]" if QUICK else ""))
def _():
    if QUICK: return "пропущен"
    c = bpy.data.objects["J5_part"].matrix_world.translation; sc = bpy.context.scene; cam = bpy.data.objects.new("T_cam", bpy.data.cameras.new("T_cam")); sc.collection.objects.link(cam); sc.camera = cam
    tgt = Vector((float(c.x), float(c.y) + 20, float(c.z))); pos = tgt + Vector((0, 300, 50)); cam.location = pos; cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler(); cam.data.clip_end = 5000
    fl = V.section_scan(["J5_part"], "Y", [float(c.y) + 15, float(c.y) + 30], tempfile.mkdtemp(), resolution=(300, 200)); need(len(fl) == 2 and all(os.path.exists(f) for f in fl), "картинки"); return "2 файла"

# ============================================================ asm_strength.py
@case("strength: балка против формулы (сплошная)")
def _():
    bv = np.array([(x, y, z) for x in (0, 100) for y in (0, 10) for z in (0, 10)], float)
    bf = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
    mat = dict(E=2000.0, nu=0.35, rho=1.27e-3, sigma_xy=40.0, sigma_z=20.0)
    job = dict(pitch=2.0, material=mat, infill=1.0, loops=100, build_axis=2, supports=[dict(box=((0, 0, 0), (0.5, 10, 10)))], loads=[dict(box=((99.5, 0, 0), (100, 10, 10)), F=(0, 0, -10.0))])
    r = S.run_fem(job, bv, bf); err = abs(float(r["u_max"]) - 2.0) / 2.0; need(err < 0.15, "прогиб %.3f мм против 2.000 (ошибка %.0f%%)" % (float(r["u_max"]), 100 * err)); need(abs(float(r["mass_g"]) - 12.7) < 0.3, "масса"); return "прогиб %.2f мм (ошибка %.0f%%)" % (float(r["u_max"]), 100 * err)
@case("strength: назначение материала и параметры детали")
def _():
    S.assign("J5_part", "PETG", infill=0.25, loops=4); sp = S.get_spec("J5_part"); need(sp["material"] == "PETG" and sp["loops"] == 4 and abs(sp["infill"] - 0.25) < 1e-9, str(sp)); return "ок"
@case("strength: усилия в сочленениях согласованы по цепочке")
def _():
    wc = S.wrench_chain(rig, Q0, 0.5); Fz = [abs(float(wc[j]["F"][2])) for j in range(1, 7)]; need(all(Fz[i] >= Fz[i + 1] - 1e-6 for i in range(5)), "сила не убывает вдоль руки %s" % Fz); return "F %s Н" % [round(x, 1) for x in Fz]
@case("strength: расчёт детали (грубо) + раскраска" + (" [пропущен quick]" if QUICK else ""))
def _():
    if QUICK: return "пропущен"
    r = S.analyze_part(rig, "wrist", Q0, 0.5, pitch=5.0); need(math.isfinite(r["min_sf"]) and r["min_sf"] > 0 and r["n_support"] > 0, "результат %s n_support %s" % (r["min_sf"], r["n_support"]))
    need(r["residual"] < 1e-4, "невязка решателя %.1e" % r["residual"]); need(abs(r["mass_g_cal"] / r["mass_g"] - S.MASS_CALIB) < 1e-9, "калибровка массы"); need(abs(r["react"][0]) + abs(r["react"][1]) + abs(r["react"][2]) > 1.0, "нет реакции опоры"); c = S.stress_object(r); need(len(c.data.color_attributes) > 0, "нет цвета"); bpy.data.objects.remove(c); return "min SF %.1f, масса %.0f г" % (r["min_sf"], r["mass_g"])

@case("strength: optimize_part выбирает минимальную массу при запасе" + (" [пропущен quick]" if QUICK else ""))
def _():
    if QUICK: return "пропущен"
    o = S.optimize_part(rig, "wrist", Q0, 0.5, target_sf=3.0, infills=(0.10, 0.40), loops_list=(2, 4), pitch=6.0)
    need(len(o["table"]) == 4, "таблица %d" % len(o["table"])); need(o["best"] is not None, "ни одно сочетание не дало запас")
    ms = {(t["loops"], t["infill"]): t["mass_g"] for t in o["table"]}; need(ms[(2, 0.10)] < ms[(4, 0.40)], "масса не растёт с заполнением и стенками %s" % ms)
    need(o["best"]["mass_g"] == min(t["mass_g"] for t in o["table"] if t["p1_sf"] >= 3.0), "выбор не минимальный"); return "лучшее: %s" % o["best"]

# ============================================================ asm_toolbox.py
@case("toolbox: каталог, наличие, поиск")
def _():
    n = len(T.load()["items"]); need(n >= 60, "позиций %d" % n); need(len(T.items(in_stock=True)) >= 15, "в наличии мало"); need(T.get("insert_M3_brass_3p6x4")["stock"] == "в наличии", "вставка"); need(len(T.items("screw", text="csk")) >= 4, "поиск"); return "%d позиций" % n
@case("toolbox: hole_for для всех типов, три профиля")
def _():
    ids = ["screw_M3_csk_6", "screw_M3_rnd_12", "insert_M3_brass_3p6x4", "nut_M3_hex", "bearing_NSK_HR32906J_30x47x12", "motor_NEMA17_L40_17HS44-01"]; out = {}
    for pr_ in P.PROFILES:
        P.set_profile(pr_)
        for i in ids: h = T.hole_for(i); need(all(isinstance(v, (int, float, str)) for v in h.values()), i); out[(pr_, i)] = h
    P.set_profile("обычный"); need(abs(out[("обычный", "screw_M3_rnd_12")]["through"] - 3.4) < 1e-9, "проход M3 != 3.4"); need(abs(out[("обычный", "insert_M3_brass_3p6x4")]["diameter"] - 3.6) < 1e-9, "вставка != 3.6"); need(abs(out[("обычный", "motor_NEMA17_L40_17HS44-01")]["side"] - 43.3) < 1e-9, "карман мотора != 43.3"); return "ок"
@case("toolbox: suggest_screw только из набора")
def _():
    r = T.suggest_screw(3, "insert"); need(r["options"] and r["options"][0][1] in (6, 8, 10.5, 12, 15, 20, 25, 35, 40), r); need(not T.suggest_screw(80, "insert")["options"], "найден несуществующий винт"); return str(r["options"][0])
@case("toolbox: модели всех компонентов вставляются, размеры = карточке")
def _():
    bad = []; n = 0
    for it in T.items():
        if not it.get("stl"): continue
        o = T.add(it["id"], "T_" + it["id"]); n += 1; V_ = np.array([tuple(v.co) for v in o.data.vertices]); ext = V_.max(0) - V_.min(0); d = it["dims"]
        chk = []
        if "total_len" in d and d.get("head") in ("csk90", "round") : chk.append(("длина", ext[2], d["total_len"]))
        if it["category"] == "insert": chk.append(("длина", ext[2], d["length"]))
        if it["category"] == "bearing": chk.append(("D", max(ext[0], ext[1]), d["od"]), ) ; chk.append(("B", ext[2], d["width"]))
        if it["category"] == "nut": chk.append(("толщина", ext[2], d["thickness"]))
        for nm, got, want in chk:
            if abs(got - want) > 0.3: bad.append("%s %s: модель %.2f, карточка %.2f" % (it["id"], nm, got, want))
        bpy.data.objects.remove(o)
    need(not bad, "; ".join(bad[:5])); return "%d моделей проверено" % n
@case("toolbox: place_in_hole (вставка и болт) в реальную деталь")
def _():
    P.set_profile("обычный"); holes = [c for c in AM.cylinders("J5_part") if c["kind"] == "hole" and 1.4 < c["r"] < 2.2]; need(holes, "нет отверстий"); h = holes[0]
    for iid in ("insert_M3_brass_3p6x4", "screw_M3_rnd_12"):
        r = T.place_in_hole(iid, "J5_part", h["p"], depth=0.0); sh = T._shaft_of(r["obj"], AM); off = np.linalg.norm(np.cross(np.array(sh["p"]) - np.array(h["p"]), np.array(h["n"])))
        need(off < 0.01, "%s не на оси: %.3f" % (iid, off)); need(r["dof_left"] == 1, "%s DOF %d" % (iid, r["dof_left"])); need(not r["status"]["conflict"], "конфликт")
    return "соосно, DOF=1 у обоих"
@case("toolbox: ведомость сборки")
def _():
    b = T.bom(); need(sum(b["counts"].values()) > 200, "пусто"); need(isinstance(b["not_in_set"], dict), "формат"); return "позиций %d, не из набора: %s" % (len(b["counts"]), b["not_in_set"])

# ============================================================ перетаскивание мышью (расчётная часть) и все пересечения
@case("drag: конец идёт за курсором, замороженные оси стоят, пределы")
def _():
    import asm_drag as D
    rig = P.Rig(); q0 = dict(J1=0, J2=10, J3=-30, J4=0, J5=30, J6=0); q = dict(q0)
    for i in range(1, 11): q, err = D.drag_reach(rig, q0, q, "J1", (0, 6 * i, 2 * i))
    got = rig.ee(q)[:3, 3] - rig.ee(q0)[:3, 3]; need(np.linalg.norm(got - np.array((0, 60, 20))) < 1.0, "конец не пришёл: %s" % got.round(1))
    q3, _e = D.drag_reach(rig, q0, dict(q0), "J3", (30, 30, 30)); need(q3["J1"] == q0["J1"] and q3["J2"] == q0["J2"], "замороженные оси сдвинулись")
    far = dict(q0)
    for i in range(20): far, _e = D.drag_reach(rig, q0, far, "J1", (3000, 3000, 3000))
    need(all(rig.lim[k][0] - 1e-6 <= v <= rig.lim[k][1] + 1e-6 for k, v in far.items()), "вышли за пределы")
    one = D.drag_one(rig, q0, "J5", 10000); need(abs(one["J5"] - rig.lim["J5"][1]) < 1e-6 and one["J2"] == 10, "одна ось"); return "ошибка %.2f мм" % np.linalg.norm(got - np.array((0, 60, 20)))
@case("plus: static_scan видит пересечения внутри одного звена (J5 штекер x крышка)")
def _():
    rig = P.Rig(); r = P.static_scan(rig, only={"J5_motor_plug"}, min_depth=0.1)
    need(any("J5_electronics_lid" in (a, b) for a, b, d, n in r), "не найдено: %s" % r[:4]); return "пар со штекером J5: %d" % len(r)

# ============================================================ asm_ui.py
@case("ui: регистрация и все операторы (кроме выбора мышью)")
def _():
    import asm_ui as U; U.register(); need(hasattr(bpy.types.Scene, "asm"), "нет свойств")
    for o_ in bpy.context.scene.objects: o_.select_set(False)
    for n in ("J5_part", "J5_motor"): bpy.data.objects[n].select_set(True)
    ok = []
    for op in ("init", "check", "static", "clear", "zero", "reach", "loads", "ghost", "unghost", "hide", "isolate", "showall", "xray", "explode", "implode"):
        r = getattr(bpy.ops.asm, op)(); need('FINISHED' in r or 'CANCELLED' in r, op); ok.append(op)
    bpy.ops.asm.showall(); U.unregister(); need(not hasattr(bpy.types.Scene, "asm"), "unregister"); return "%d операторов" % len(ok)

# ============================================================ итог
def finish():
    ok = sum(1 for r in RES if r[1]); bad = [r for r in RES if not r[1]]
    print("SELFTEST: %d прошло, %d упало" % (ok, len(bad)), flush=True)
    for b in bad: print("  УПАЛО:", b[0], b[2], flush=True)
finish()
