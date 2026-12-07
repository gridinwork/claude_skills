import bpy, math
names=["L1","L2","L3","L4","L5","L6"]
ctrl=bpy.data.objects.new("УПРАВЛЕНИЕ_суставами",None)
ctrl.empty_display_type="PLAIN_AXES"; ctrl.empty_display_size=40
ctrl.location=(-230,-160,0)
bpy.context.scene.collection.objects.link(ctrl)
for k,ln in enumerate(names):
    e=bpy.data.objects.get("J_"+ln)
    if e is None: print("no joint",ln); continue
    e.animation_data_clear()
    e.rotation_euler=(0,0,0)
    e.empty_display_type="CIRCLE"; e.empty_display_size=55
    sign=e["axis_sign"]; lo=math.degrees(e["lo"]); hi=math.degrees(e["hi"])
    if ln=="L6": lo,hi=-180.0,180.0
    key="J%d"%(k+1)
    ctrl[key]=0.0
    ui=ctrl.id_properties_ui(key); ui.update(min=-360.0,max=360.0,soft_min=lo,soft_max=hi,step=100,description=f"Угол сустава {key} в градусах (пределы {lo:.0f}…{hi:.0f})")
    # ограничение поворота в пределах URDF (в градусах относительно нулевой позы)
    fc=e.driver_add("rotation_euler",2)
    drv=fc.driver; drv.type="SCRIPTED"
    var=drv.variables.new(); var.name="v"; var.type="SINGLE_PROP"
    var.targets[0].id=ctrl; var.targets[0].data_path='["%s"]'%key
    drv.expression="%s*0.0174532925*v"%("-1" if sign<0 else "1")
# демонстрационная анимация: по очереди двигаем каждый сустав
sc=bpy.context.scene; sc.frame_start=1; sc.frame_end=360
for k,ln in enumerate(names):
    e=bpy.data.objects.get("J_"+ln)
    if e is None: continue
    key="J%d"%(k+1); hi=math.degrees(e["hi"]) if ln!="L6" else 120.0
    lo=math.degrees(e["lo"])
    tgt=0.6*(hi if abs(hi)>=abs(lo) else lo)
    f0=1+k*50
    for f,val in [(1,0.0),(f0,0.0),(f0+25,tgt),(f0+50,0.0),(360,0.0)]:
        ctrl[key]=val; ctrl.keyframe_insert(data_path='["%s"]'%key,frame=f)
for k in range(6): ctrl["J%d"%(k+1)]=0.0
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath="G:/GEC/PAROL/3D/PAROL6_assembly.blend",compress=True)
print("CONTROLS ADDED")
