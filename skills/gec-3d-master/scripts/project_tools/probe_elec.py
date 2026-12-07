import bpy, json
from mathutils import Vector
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]
if c.animation_data: c.animation_data.action = None
for k in ("J1","J2","J3","J4","J5","J6","J0"): c[k] = 0.0
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
out = {}
for n in ("base_link","J_L1","J_L2","J_L3","J_L4","J_L5","J_L6","Концевой_узел_G"):
    o = bpy.data.objects.get(n)
    if o: out["frame:"+n] = [round(v,1) for v in o.matrix_world.translation]
for o in bpy.data.objects:
    if o.type!="MESH" or not o.visible_get(): continue
    h = str(o.get("hardware_model","")); sf = str(o.get("source_file",""))
    if h.startswith(("motor_","sensor_","gearbox_")) or "Electronics_case" in o.name or "ESTOP" in o.name.upper() or "fan" in o.name.lower() or o.name.startswith(("ee_esp32","ee_vl53","ee_servo","ee_Розетка","ee_Плата_питания")):
        ev=o.evaluated_get(dg); M=ev.matrix_world; pts=[M@Vector(v) for v in ev.bound_box]; ctr=sum(pts,Vector())/8
        out[o.name]=dict(c=[round(v,1) for v in ctr], h=h, size=[round(max(p[i] for p in pts)-min(p[i] for p in pts),1) for i in range(3)])
json.dump(out, open("G:/GEC/PAROL/3D/tools/elec_probe.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("PROBE", len(out))
