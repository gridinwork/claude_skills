# Сценарий: робот стоит на левом краю рельса, берёт кубик и переносит его по дуге J1 (+60° -> -60°), каретка едет вправо, на трёх станциях (левый край, середина, правый край) повторяется.
# Заменяет прежнюю анимацию «взять и переставить». Ключи на УПРАВЛЕНИЕ_суставами (J0…J6, захват, прогиб), три куба, метки A и B для каждой станции, траектория TCP.
# blender -b PAROL6_assembly.blend --python add_cube_scenario.py   (после add_rail_axis.py; затем add_field_survey.py)
import bpy, math, json
from mathutils import Matrix, Vector, Euler

BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
PR = json.load(open("G:/GEC/PAROL/3D/CAD/rail_axis_params.json"))
EE = json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_params.json"))
TMIN, TMAX = PR["TRAVEL"]
R = 360.0; ZG = 12.5; LIFT = 90.0; OBJ = 25.0; ALPHA = 18.0; PHI = 60.0; DEFL = 2.0
ST = [TMIN, 0.5 * (TMIN + TMAX), TMAX]
BASE = [180.0, 0.0, 0.0]      # левая станция: робот повёрнут на 180° (лицом к левому краю)
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
g = bpy.data.objects["Концевой_узел_G"]
tcp = bpy.data.objects["TCP_захвата"]
car = bpy.data.objects["Рельс_каретка_J0"]
if c.animation_data is None: c.animation_data_create()
act = c.animation_data.action
if act is None:
    act = bpy.data.actions.get("Управление_суставами") or bpy.data.actions.new("Управление_суставами")
    c.animation_data.action = act
print("ACT", act.name, [a.name for a in bpy.data.actions])
tcp.parent = g; tcp.matrix_parent_inverse = Matrix.Identity(4); tcp.location = (0.0, 0.0, sum(EE["PAD_Z"]) / 2.0)
PROPS = ("J0", "J1", "J2", "J3", "J4", "J5", "J6", "Захват_раскрытие", "Прогиб_пальца")

def W(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
def set_q(j1, j2, j3, j4, j5, j6):
    for k, v in zip(("J1", "J2", "J3", "J4", "J5", "J6"), (j1, j2, j3, j4, j5, j6)): c[k] = float(v)
    c.update_tag(); bpy.context.view_layer.update()
def fk(q):
    set_q(0, q[0], q[1], 0, q[2], 0)
    p = W(tcp).translation; d = W(g).to_3x3() @ Vector((0, 0, 1))
    return Vector((p.x, p.z, math.degrees(math.atan2(d.x, -d.z))))
def ik(x, z, alpha, q0):
    q = list(q0); tgt = Vector((x, z, alpha))
    for it in range(80):
        f = fk(q); e = tgt - f
        if e.length < 1e-4: break
        Jm = []
        for i in range(3):
            q2 = list(q); q2[i] += 0.05; Jm.append((fk(q2) - f) / 0.05)
        M = Matrix(((Jm[0][0], Jm[1][0], Jm[2][0]), (Jm[0][1], Jm[1][1], Jm[2][1]), (Jm[0][2], Jm[1][2], Jm[2][2])))
        Mt = M.transposed()
        dq = (Mt @ M + Matrix.Identity(3) * 1e-4).inverted() @ (Mt @ e)
        dq = dq * min(1.0, 15.0 / max(dq.length, 1e-9))
        for i in range(3): q[i] += dq[i]
    return q, (tgt - fk(q)).length

# --- расчёт поз (каретка в нуле, действие отключено) ---
c.animation_data.action = None
for k in PROPS: c[k] = 0.0 if k not in ("Захват_раскрытие",) else 100.0
q_g, e1 = ik(R, ZG, ALPHA, (52.8, -9.0, 28.0))
q_l, e2 = ik(R, ZG + LIFT, ALPHA, (42.2, -20.4, 50.0))
print("IK", [round(v, 2) for v in q_g], round(e1, 4), [round(v, 2) for v in q_l], round(e2, 4))
J6 = None
for j6 in (90.0, -90.0):
    set_q(0, q_g[0], q_g[1], 0, q_g[2], j6)
    gy = W(g).to_3x3() @ Vector((0, 1, 0))
    if gy.x < 0 and J6 is None: J6 = j6
J6 = 90.0 if J6 is None else J6
set_q(0, 0, 0, 0, 0, 0)
VG = 100.0 * ((OBJ - 2.0 - DEFL) / 2.0) / EE["TRAVEL"]
print("J6", J6, "grip %", round(VG, 1))

# --- очистить прежние ключи и ключи кубика ---
c.animation_data.action = act
for fc in list(act.fcurves): act.fcurves.remove(fc)
def key(prop, f, v, interp="BEZIER"):
    c[prop] = float(v); c.keyframe_insert(data_path='["%s"]' % prop, frame=f)
    fc = act.fcurves.find('["%s"]' % prop)
    for kp in fc.keyframe_points:
        if abs(kp.co[0] - f) < 1e-3: kp.interpolation = interp
def pose(f, j0, j1, q, j6, grip, defl, interp="BEZIER"):
    key("J0", f, j0, interp); key("J1", f, j1, interp); key("J2", f, q[0], interp); key("J3", f, q[1], interp); key("J5", f, q[2], interp); key("J6", f, j6, interp)
    key("Захват_раскрытие", f, grip, interp); key("Прогиб_пальца", f, defl, interp)
    key("J4", f, 0.0, interp)

H0 = (0.0, 0.0, 0.0)
JP, JR = [], []
GR = []                  # (кадр захвата, кадр отпускания, станция)
f = 1
for i, t in enumerate(ST):
    s = f
    pose(s, t, 0, H0, 0, 100, 0)
    sg = 1.0 if BASE[i] == 0 else -1.0       # направление дуги: с 180° J1 растёт, с 0° убывает
    jp, jr = BASE[i] + sg * PHI, BASE[i] - sg * PHI
    if BASE[i] != 0: jp, jr = BASE[i] - PHI, BASE[i] + PHI
    JP.append(jp); JR.append(jr)
    pose(s + 40, t, jp, q_l, J6, 100, 0)
    pose(s + 70, t, jp, q_g, J6, 100, 0)
    pose(s + 85, t, jp, q_g, J6, 100, 0)
    pose(s + 105, t, jp, q_g, J6, VG, DEFL)
    pose(s + 135, t, jp, q_l, J6, VG, DEFL)
    pose(s + 195, t, jr, q_l, J6, VG, DEFL)
    pose(s + 225, t, jr, q_g, J6, VG, DEFL)
    pose(s + 245, t, jr, q_g, J6, VG, DEFL)
    pose(s + 265, t, jr, q_g, J6, 100, 0)
    pose(s + 290, t, jr, q_l, J6, 100, 0)
    pose(s + 330, t, 0, H0, 0, 100, 0)
    GR.append((s + 105, s + 245, i))
    f = s + 330
    if i < len(ST) - 1:
        f += 80
        pose(f, ST[i + 1], 0, H0, 0, 100, 0)
F1 = f + 30
pose(F1, ST[-1], 0, H0, 0, 100, 0)
sc.frame_start = 1; sc.frame_end = F1
c["survey_start"] = F1 + 30
print("SCENARIO frames", F1)

# --- кубики и метки ---
cubes = [bpy.data.objects["Объект"]]
mA, mB = bpy.data.objects["Место_A"], bpy.data.objects["Место_B"]
for n in ("Объект_2", "Объект_3", "Место_A_2", "Место_A_3", "Место_B_2", "Место_B_3"):
    o = bpy.data.objects.get(n)
    if o: bpy.data.objects.remove(o, do_unlink=True)
base = cubes[0]
if base.animation_data and base.animation_data.action:
    for fcv in list(base.animation_data.action.fcurves): base.animation_data.action.fcurves.remove(fcv)
base_dim = max(base.dimensions) / max(base.scale)
base.scale = (OBJ / base_dim,) * 3
Apos, Bpos = [], []
for i, t in enumerate(ST):
    ja, jb = math.radians(JP[i]), math.radians(JR[i])
    Apos.append(Vector((t + R * math.cos(ja), R * math.sin(ja), ZG))); Bpos.append(Vector((t + R * math.cos(jb), R * math.sin(jb), ZG)))
    if i == 0:
        a_, b_ = mA, mB
    else:
        o = base.copy(); o.data = base.data; o.animation_data_clear(); o.name = "Объект_%d" % (i + 1)
        for cl in base.users_collection: cl.objects.link(o)
        cubes.append(o)
        a_ = mA.copy(); a_.name = "Место_A_%d" % (i + 1); b_ = mB.copy(); b_.name = "Место_B_%d" % (i + 1)
        for o2 in (a_, b_):
            for cl in mA.users_collection: cl.objects.link(o2)
    a_.location = (Apos[i].x, Apos[i].y, mA.location.z); b_.location = (Bpos[i].x, Bpos[i].y, mB.location.z)
for n in ("Подставка_A", "Подставка_B"):
    o = bpy.data.objects.get(n)
    if o: bpy.data.objects.remove(o, do_unlink=True)

# --- сопровождение кубика ---
M0 = [Matrix.Translation(a) for a in Apos]
C = []
for (g_, r_, i) in GR:
    sc.frame_set(g_); bpy.context.view_layer.update()
    C.append(W(tcp).inverted() @ M0[i])
tracks = [[] for _ in cubes]
Mlast = list(M0)
prev = [Euler((0, 0, 0)) for _ in cubes]
pts = []
for fr in range(1, F1 + 1):
    sc.frame_set(fr); bpy.context.view_layer.update()
    for i, (g_, r_, _) in enumerate(GR):
        if fr < g_: M = M0[i]
        elif fr < r_: M = W(tcp) @ C[i]; Mlast[i] = M
        else: M = Mlast[i]
        loc, rot, _ = M.decompose(); e = rot.to_euler("XYZ", prev[i]); prev[i] = e
        key_now = (fr == 1 or fr == F1 or g_ - 1 <= fr <= r_ + 1)
        if key_now:
            o = cubes[i]; o.rotation_mode = "XYZ"; o.location = loc; o.rotation_euler = e
            o.keyframe_insert("location", frame=fr); o.keyframe_insert("rotation_euler", frame=fr)
    if fr % 2 == 0: pts.append(W(tcp).translation.copy())
for o in cubes:
    for fcv in o.animation_data.action.fcurves:
        for kp in fcv.keyframe_points: kp.interpolation = "LINEAR"

# траектория TCP
cur = bpy.data.objects.get("Траектория_TCP")
if cur is not None:
    cur.data.splines.clear()
    spl = cur.data.splines.new("POLY"); spl.points.add(len(pts) - 1)
    for i, p in enumerate(pts): spl.points[i].co = (p.x, p.y, p.z, 1.0)

# визуальные элементы поля едут с роботом; старые подписи A/B скрыты (они относились к одной станции)
c["J0"] = 0.0; c.update_tag(); bpy.context.view_layer.update()
for o in bpy.data.objects:
    nm = o.name
    if nm in ("Рабочее_поле_захвата", "Граница_достижимости", "Круг_макс_вылета", "Предел_J1_97", "Предел_J1_-97", "Подпись", "Подпись.001", "Подпись.002", "Подпись_Основание", "Подпись_Предельный з") or nm.startswith("Подпись_Предельный"):
        if o.parent is None:
            o.parent = car; o.matrix_parent_inverse = Matrix.Identity(4)
    if nm in ("Размер_A", "Размер_B", "Дуга_поворота") or nm.startswith(("Подпись_Расстояние",)):
        o.hide_viewport = True; o.hide_render = True
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("SCENARIO_ADDED")
