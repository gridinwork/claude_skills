# Пересчёт анимации «взять и переставить» под новый захват: IK по накладкам (TCP), ключи суставов и раскрытия, объект 25 мм, траектория.
# blender -b PAROL6_assembly.blend --python update_pick_place.py
import bpy, math, json
from mathutils import Matrix, Vector, Euler
sc = bpy.context.scene
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
g = bpy.data.objects["Концевой_узел_G"]
PR = json.load(open("G:/GEC/PAROL/3D/CAD/end_effector_params.json"))
PAD_MID_Z = sum(PR["PAD_Z"]) / 2.0          # середина накладок вдоль оси инструмента (в G)
OBJ = 25.0                                  # куб 25 мм (раскрытие губок макс. ~31 мм)
ALPHA = 18.0                                # наклон оси инструмента вперёд от вертикали, градусы
R = 360.0; ZG = OBJ / 2; LIFT = 90.0

# точка TCP как пустышка в системе G
tcp = bpy.data.objects.get("TCP_захвата")
if tcp is None:
    tcp = bpy.data.objects.new("TCP_захвата", None)
    tcp.empty_display_type = "SPHERE"; tcp.empty_display_size = 6
    for col in g.users_collection: col.objects.link(tcp)
tcp.parent = g; tcp.matrix_parent_inverse = Matrix.Identity(4)
tcp.location = (0.0, 0.0, PAD_MID_Z)

def W(o):
    return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()

def set_q(j1, j2, j3, j4, j5, j6):
    for k, v in zip(("J1", "J2", "J3", "J4", "J5", "J6"), (j1, j2, j3, j4, j5, j6)):
        c[k] = float(v)
    c.update_tag(); bpy.context.view_layer.update()

def fk(q):
    set_q(0, q[0], q[1], 0, q[2], 0)
    p = W(tcp).translation
    d = W(g).to_3x3() @ Vector((0, 0, 1))
    return Vector((p.x, p.z, math.degrees(math.atan2(d.x, -d.z))))

def ik(x, z, alpha, q0):
    q = list(q0)
    tgt = Vector((x, z, alpha))
    for it in range(40):
        f = fk(q); e = tgt - f
        if e.length < 1e-4: break
        Jm = []
        for i in range(3):
            q2 = list(q); q2[i] += 0.05
            Jm.append((fk(q2) - f) / 0.05)
        M = Matrix(((Jm[0][0], Jm[1][0], Jm[2][0]), (Jm[0][1], Jm[1][1], Jm[2][1]), (Jm[0][2], Jm[1][2], Jm[2][2])))
        dq = M.inverted() @ e
        for i in range(3): q[i] += dq[i]
    return q, (tgt - fk(q)).length

act = c.animation_data.action
c.animation_data.action = None      # на время IK отключаем ключи, иначе они перезаписывают свойства
q_g, err_g = ik(R, ZG, ALPHA, (52.8, -9.0, 28.0))
q_l, err_l = ik(R, ZG + LIFT, ALPHA, (42.2, -20.4, 50.0))
print("IK grasp", [round(v, 2) for v in q_g], "err", round(err_g, 4))
print("IK lift ", [round(v, 2) for v in q_l], "err", round(err_l, 4))
# J6: губки раскрываются поперёк плоскости руки, камера (ось +Y системы G) смотрит от основания
best = None
for j6 in (90.0, -90.0):
    set_q(0, q_g[0], q_g[1], 0, q_g[2], j6)
    gy = W(g).to_3x3() @ Vector((0, 1, 0)); gx = W(g).to_3x3() @ Vector((1, 0, 0))
    print("J6", j6, "камера (+Y_G) мировой X:", round(gy.x, 2), "ось губок (+X_G) мировой Y:", round(gx.y, 2))
    if gy.x < 0 and best is None: best = j6
J6_G = best if best is not None else 90.0
print("J6 в захвате", J6_G)
set_q(0, 0, 0, 0, 0, 0)
c.animation_data.action = act

# ключи суставов: те же кадры, новые значения
def put(prop, vals):
    fc = act.fcurves.find('["%s"]' % prop)
    for kp in list(fc.keyframe_points): pass
    fc.keyframe_points.clear() if hasattr(fc.keyframe_points, "clear") else None
    for f, v in vals:
        kp = fc.keyframe_points.insert(f, v)
        kp.interpolation = "BEZIER"
    fc.update()
frames_pre = (90, 200, 290, 395)
for idx, prop in enumerate(("J2", "J3", "J5")):
    qg, ql = q_g[idx], q_l[idx]
    put(prop, [(1, 0), (30, 0), (90, ql), (130, qg), (160, qg), (200, ql), (290, ql), (330, qg), (355, qg), (395, ql), (460, 0), (480, 0)])
j1 = [(1, 0), (30, 0), (90, 0), (130, 0), (160, 0), (200, 0), (290, -90), (330, -90), (355, -90), (395, -90), (460, 0), (480, 0)]
put("J1", j1)
put("J6", [(1, 0), (30, 0), (90, J6_G), (130, J6_G), (160, J6_G), (200, J6_G), (290, J6_G), (330, J6_G), (355, J6_G), (395, J6_G), (460, 0), (480, 0)])
# раскрытие захвата: 100 % открыт, 78 % зажим куба 25 мм
VG = 100.0 * ((OBJ + 3.0 - 4.0) / 2.0) / PR["TRAVEL"]   # зазор между накладками = 2 + 2*t -> t = (OBJ-2)/2
DEFL = 2.0                                   # прогиб подпружиненного пальца при зажиме
VG = 100.0 * ((OBJ - 2.0 - DEFL) / 2.0) / PR["TRAVEL"]   # зазор накладок = 2 + 2t + d
print("grip slider %", round(VG, 1))
c["Захват_раскрытие"] = 100.0
c.keyframe_insert(data_path='["Захват_раскрытие"]', frame=1)
fcg = act.fcurves.find('["Захват_раскрытие"]')
fcg.keyframe_points.clear() if hasattr(fcg.keyframe_points, "clear") else None
for f, v in [(1, 100.0), (130, 100.0), (150, VG), (345, VG), (362, 100.0), (480, 100.0)]:
    kp = fcg.keyframe_points.insert(f, v); kp.interpolation = "BEZIER"
fcg.update()
c["Прогиб_пальца"] = 0.0
c.keyframe_insert(data_path='["Прогиб_пальца"]', frame=1)
fcd = act.fcurves.find('["Прогиб_пальца"]')
fcd.keyframe_points.clear() if hasattr(fcd.keyframe_points, "clear") else None
for f, v in [(1, 0.0), (140, 0.0), (150, DEFL), (345, DEFL), (362, 0.0), (480, 0.0)]:
    kp = fcd.keyframe_points.insert(f, v); kp.interpolation = "BEZIER"
fcd.update()

# объект 25 мм и покадровая запись положения
ob = bpy.data.objects["Объект"]
base_dim = max(ob.dimensions) / max(ob.scale)
ob.scale = (OBJ / base_dim,) * 3
for fc in list(ob.animation_data.action.fcurves):
    ob.animation_data.action.fcurves.remove(fc)
sc.frame_set(1)
M0 = Matrix.Translation((R, 0.0, ZG))
GRAB, REL = 150, 345
sc.frame_set(GRAB); bpy.context.view_layer.update()
C = W(tcp).inverted() @ M0       # положение куба относительно TCP в момент захвата
pts = []
prev = Euler((0, 0, 0))
Mlast = M0
ob.rotation_mode = "XYZ"
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f); bpy.context.view_layer.update()
    if f < GRAB: M = M0
    elif f < REL: M = W(tcp) @ C; Mlast = M
    else: M = Mlast
    loc, rot, _ = M.decompose()
    e = rot.to_euler("XYZ", prev); prev = e
    ob.location = loc; ob.rotation_euler = e
    ob.keyframe_insert("location", frame=f); ob.keyframe_insert("rotation_euler", frame=f)
    tp = W(tcp).translation
    pts.append(tp.copy())
for fc in ob.animation_data.action.fcurves:
    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
print("object end", [round(v, 1) for v in Mlast.translation])

# траектория TCP
cur = bpy.data.objects.get("Траектория_TCP")
if cur is not None:
    cd = cur.data
    cd.splines.clear()
    sp = cd.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (p.x, p.y, p.z, 1.0)
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend", compress=True)
print("PICK_PLACE_UPDATED")
