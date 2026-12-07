# Обход рабочего поля: каретка J0 ездит по рельсу, рука идёт по контуру поля слоями (шаг 10 мм по высоте TCP), затем поднимается по профилю вылета.
# Строит и объём досягаемости вверх. Ключи дописываются в действие управления после кадра 480 (после «взять и переставить»).
# blender -b PAROL6_assembly.blend --python add_field_survey.py   (после add_rail_axis.py и add_workfield.py, можно повторно)
import bpy, bmesh, math, json
from mathutils import Matrix, Vector

BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
PR = json.load(open("G:/GEC/PAROL/3D/CAD/rail_axis_params.json"))
EE = json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_params.json"))
TMIN, TMAX = PR["TRAVEL"]
ALPHA = 18.0; ZG = 12.5
LAYERS = [ZG + 10.0 * k for k in range(6)]     # высота TCP над столом: слои через 10 мм
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
g = bpy.data.objects["Концевой_узел_G"]
tcp = bpy.data.objects["TCP_захвата"]
act = c.animation_data.action
SURV0 = int(c.get("survey_start", 1200))
COLN = "Обход поля (анимация)"

for o in list(bpy.data.objects):
    if o.name.startswith(("Траектория_обхода", "Рабочий_объём", "Контур_слоя")): bpy.data.objects.remove(o, do_unlink=True)
old = bpy.data.collections.get(COLN)
if old: bpy.data.collections.remove(old)
col = bpy.data.collections.new(COLN); sc.collection.children.link(col)

# убрать прежние ключи обхода (кадры >= SURV0) и ключи J0
for fc in list(act.fcurves):
    for kp in reversed(list(fc.keyframe_points)):
        if kp.co[0] >= SURV0: fc.keyframe_points.remove(kp)

c.animation_data.action = None
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): c[k] = 0.0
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
    try:
        for it in range(40):
            f = fk(q); e = tgt - f
            if e.length < 1e-3: break
            Jm = []
            for i in range(3):
                q2 = list(q); q2[i] += 0.05; Jm.append((fk(q2) - f) / 0.05)
            M = Matrix(((Jm[0][0], Jm[1][0], Jm[2][0]), (Jm[0][1], Jm[1][1], Jm[2][1]), (Jm[0][2], Jm[1][2], Jm[2][2])))
            Mt = M.transposed()
            dq = (Mt @ M + Matrix.Identity(3) * 1e-3).inverted() @ (Mt @ e)
            dq = dq * min(1.0, 15.0 / max(dq.length, 1e-9))
            for i in range(3): q[i] += dq[i]
    except ValueError:
        return q, 1e9
    return q, (tgt - fk(q)).length

def r_max(z, q0, x0):
    """Наибольший радиус TCP от оси J1 на высоте z при наклоне инструмента ALPHA (IK по продолжению). Возвращает (r, q_на_пределе, q_безопасная, x_безопасная)."""
    q, e = ik(x0, z, ALPHA, q0)
    if e > 0.05: return None
    hist = [(x0, q)]; lo, ql = x0, q; step = 8.0
    while True:
        qn, en = ik(lo + step, z, ALPHA, ql)
        if en > 0.05: break
        lo += step; ql = qn; hist.append((lo, qn))
        if lo > 700: break
    hi = lo + step
    for _ in range(10):
        mid = 0.5 * (lo + hi); qm, em = ik(mid, z, ALPHA, ql)
        if em <= 0.05: lo, ql = mid, qm
        else: hi = mid
    safe = [h for h in hist if h[0] <= lo - 60.0]
    sx, sq = (safe[-1] if safe else hist[0])
    return lo, ql, sq, sx

def r_try(z, q0, x0):
    for dx in (0.0, -30.0, -70.0, -120.0, -180.0, -250.0):
        xs = max(x0 + dx, 40.0)
        r = r_max(z, q0, xs)
        if r is not None: return r
    return None
q_start, e0 = ik(360.0, ZG, ALPHA, (52.8, -9.0, 28.0)); print("ENV start err", round(e0, 4))
RM0 = r_max(ZG, q_start, 340.0)[0]
OFF = RM0 - 374.0                      # рабочая граница поля (374 мм при высоте 12,5) принята как у прежнего расчёта
print("ENV offset", round(OFF, 2))
def eff(z, rm, sq):
    q, e = ik(rm - OFF, z, ALPHA, sq); return rm - OFF, q
layer_q = []
qprev, xprev = q_start, 340.0
for z in LAYERS:
    r = r_try(z, qprev, xprev)
    re_, qe = eff(z, r[0], r[2])
    layer_q.append((z, re_, qe)); qprev, xprev = r[2], r[3]
    print("ENV layer z=%.1f r=%.1f (rmax %.1f)" % (z, re_, r[0]))
prof = []
qprev, xprev = q_start, 340.0
z = ZG
while z < 800:
    r = r_try(z, qprev, xprev)
    if r is None or r[0] - OFF < 30: break
    re_, qe = eff(z, r[0], r[2])
    prof.append((z, re_, qe)); qprev, xprev = r[2], r[3]
    z += 25.0
print("ENV profile points", len(prof), "z_top", round(prof[-1][0], 1), "r_at_top", round(prof[-1][1], 1))
down = []
qprev, xprev = q_start, 340.0; z = ZG - 25.0
while z > -90:
    r = r_try(z, qprev, xprev)
    if r is None: break
    re_, qe = eff(z, r[0], r[2])
    down.append((z, re_, qe)); qprev, xprev = r[2], r[3]; z -= 25.0
json.dump(dict(layers=[(a, b) for a, b, _ in layer_q], profile=[(a, b) for a, b, _ in prof], down=[(a, b) for a, b, _ in down], alpha=ALPHA, offset=OFF), open("G:/GEC/PAROL/3D/CAD/work_envelope.json", "w"), indent=1)

# J6 как в сценарии «взять и переставить» (камера от основания)
J6 = 90.0
set_q(0, 0, 0, 0, 0, 0)
c.animation_data.action = act

# ключи
def key(prop, f, v, interp="LINEAR"):
    c[prop] = float(v); c.keyframe_insert(data_path='["%s"]' % prop, frame=f)
    fc = act.fcurves.find('["%s"]' % prop)
    for kp in fc.keyframe_points:
        if abs(kp.co[0] - f) < 1e-3: kp.interpolation = interp
def pose(f, j0, j1, q, j6=J6):
    key("J0", f, j0); key("J1", f, j1); key("J2", f, q[0]); key("J3", f, q[1]); key("J5", f, q[2]); key("J6", f, j6)
f = SURV0
pose(f, TMAX, 0, (0, 0, 0), 0)
f += 60; z0, r0, q0 = layer_q[0]
pose(f, TMIN, 90.0, q0)
corners = []
for k, (z, r, q) in enumerate(layer_q):
    if k > 0: f += 20; pose(f, TMIN, (-270.0 if k % 2 == 1 else 90.0), q)      # подъём на 10 мм на месте
    if k % 2 == 0:       # против часовой: верхний край -> правая дуга -> нижний край -> левая дуга
        f += 60; pose(f, TMAX, 90.0, q)
        f += 50; pose(f, TMAX, -90.0, q)
        f += 60; pose(f, TMIN, -90.0, q)
        f += 50; pose(f, TMIN, -270.0, q)
    else:                # обратно: левая дуга -> нижний край -> правая дуга -> верхний край
        f += 50; pose(f, TMIN, -90.0, q)
        f += 60; pose(f, TMAX, -90.0, q)
        f += 50; pose(f, TMAX, 90.0, q)
        f += 60; pose(f, TMIN, 90.0, q)
    corners.append((z, r, f))
# вертикальный профиль вылета: J1=0, посередине хода
f += 50; pose(f, 0.5 * (TMIN + TMAX), 0.0, prof[0][2])
for (z, r, q) in prof[1:]:
    f += 8; pose(f, 0.5 * (TMIN + TMAX), 0.0, q)
f += 50; pose(f, 0.5 * (TMIN + TMAX), 0.0, prof[-1][2])
f += 70; pose(f, TMIN, 0, (0, 0, 0), 0)
F_END = f
sc.frame_end = F_END
print("SURVEY frames", SURV0, F_END)

# след TCP по кадрам
pts = []
for fr in range(SURV0, F_END + 1, 3):
    sc.frame_set(fr); bpy.context.view_layer.update()
    pts.append(W(tcp).translation.copy())
cd = bpy.data.curves.new("Траектория_обхода", "CURVE"); cd.dimensions = "3D"; cd.bevel_depth = 1.8
sp = cd.splines.new("POLY"); sp.points.add(len(pts) - 1)
for i, p in enumerate(pts): sp.points[i].co = (p.x, p.y, p.z, 1.0)
tr = bpy.data.objects.new("Траектория_обхода", cd); col.objects.link(tr)
def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba; m.diffuse_color = rgba
    return m
tr.data.materials.append(mat("WF_след", (0.95, 0.35, 0.0, 1))); tr.color = (0.95, 0.35, 0.0, 1)
cd.bevel_factor_end = 0.0
cd.keyframe_insert("bevel_factor_end", frame=SURV0 - 1)
cd.bevel_factor_end = 1.0
cd.keyframe_insert("bevel_factor_end", frame=F_END)
for fcv in cd.animation_data.action.fcurves:
    for kp in fcv.keyframe_points: kp.interpolation = "LINEAR"

# объём досягаемости вверх: кольца стадиона на каждой высоте профиля, поверх них поверхность
def ring(z, r):
    P = []
    n1, n2 = 12, 28
    for i in range(n1): P.append((TMIN + (TMAX - TMIN) * i / n1, r, z))
    for i in range(n2 + 1): a = math.pi / 2 - math.pi * i / n2; P.append((TMAX + r * math.cos(a), r * math.sin(a), z))
    for i in range(1, n1): P.append((TMAX - (TMAX - TMIN) * i / n1, -r, z))
    for i in range(n2 + 1): a = -math.pi / 2 - math.pi * i / n2; P.append((TMIN + r * math.cos(a), r * math.sin(a), z))
    return P
levels = [(zz, rr) for zz, rr, _ in reversed(down)] + [(zz, rr) for zz, rr, _ in prof]
me = bpy.data.meshes.new("Рабочий_объём"); bm = bmesh.new()
rings = [[bm.verts.new(p) for p in ring(zz, rr)] for zz, rr in levels]
for a, b in zip(rings[:-1], rings[1:]):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        try: bm.faces.new((a[i], a[j], b[j], b[i]))
        except ValueError: pass
top = rings[-1]
try: bm.faces.new(top[::-1])
except ValueError: pass
bm.to_mesh(me); bm.free()
vo = bpy.data.objects.new("Рабочий_объём_вверх", me); col.objects.link(vo)
vo.data.materials.append(mat("WF_объём", (0.3, 0.5, 0.95, 0.18))); vo.color = (0.3, 0.5, 0.95, 0.18)
# контуры слоёв (толстые линии)
for k, (z, r, q) in enumerate(layer_q):
    cc = bpy.data.curves.new("Контур_слоя_%d" % (k + 1), "CURVE"); cc.dimensions = "3D"; cc.bevel_depth = 1.2
    s_ = cc.splines.new("POLY"); P = ring(z, r); s_.points.add(len(P) - 1)
    for p_, (x, y, zz) in zip(s_.points, P): p_.co = (x, y, zz, 1.0)
    s_.use_cyclic_u = True
    co = bpy.data.objects.new("Контур_слоя_%d" % (k + 1), cc); col.objects.link(co)
    co.data.materials.append(mat("WF_слой", (0.1, 0.3, 0.9, 1))); co.color = (0.1, 0.3, 0.9, 1)

# сделать зелёную поверхность стола плотнее
fo = bpy.data.objects.get("Поле_стола_заливка")
if fo:
    mm = bpy.data.materials["WF_поле"]; mm.diffuse_color = (0.2, 0.8, 0.35, 0.55); fo.color = (0.2, 0.8, 0.35, 0.55)

# вернуть исходное
for k in ("J0", "J1", "J2", "J3", "J4", "J5", "J6"): pass
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("SURVEY_ADDED")
