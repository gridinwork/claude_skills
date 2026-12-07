import bpy, math, sys
from mathutils import Vector
a = sys.argv[sys.argv.index("--")+1:]
prefix=a[0]; ctr=Vector((float(a[1]),float(a[2]),float(a[3]))); size=float(a[4]); R=float(a[5]); plane=a[6]; off=float(a[7])
views=a[8].split(",") if len(a)>8 else ["front"]
sc=bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith("Метки") or c.name.startswith("Каркас"): c.hide_viewport=True; c.hide_render=True
# cutter box: removes the half-space on the + side of the plane
ax={"x":0,"y":1,"z":2}[plane]
bpy.ops.mesh.primitive_cube_add(size=1)
cut=bpy.context.active_object; cut.name="CUT"
sc_=Vector((2000,2000,2000)); cut.scale=sc_
loc=Vector((0,0,0)); loc[ax]=off+1000; cut.location=loc
cut.display_type="WIRE"; cut.hide_render=True
n=0
for o in bpy.data.objects:
    if o.type!="MESH" or o.name=="CUT" or o.hide_render: continue
    if any(c.hide_render for c in o.users_collection): continue
    bb=[o.matrix_world@Vector(c) for c in o.bound_box]
    c0=sum(bb,Vector())/8
    if (c0-ctr).length>R: o.hide_render=True; o.hide_viewport=True; continue
    lo=min(b[ax] for b in bb); hi=max(b[ax] for b in bb)
    if hi<=off: continue
    if lo>=off: o.hide_render=True; o.hide_viewport=True; continue
    m=o.modifiers.new("cut","BOOLEAN"); m.operation="DIFFERENCE"; m.object=cut; m.solver="FAST"; n+=1
print("cut objects",n)
sc.render.engine="BLENDER_WORKBENCH"
sc.display.shading.light="STUDIO"; sc.display.shading.color_type="MATERIAL"; sc.display.shading.show_cavity=False; sc.display.shading.show_xray=False
sc.render.resolution_x=1600; sc.render.resolution_y=1100
w=bpy.data.worlds.new("w"); sc.world=w; w.color=(1,1,1)
sc.view_settings.view_transform="Standard"; sc.display.shading.background_type="WORLD"
cam=bpy.data.objects["Camera"]; sc.camera=cam; cam.data.clip_end=10000; cam.data.type="ORTHO"
V={"front":(0,0),"side":(90,0),"top":(0,89),"iso":(35,25),"back":(180,0)}
for v in views:
    az,el=V[v]
    d=Vector((math.cos(math.radians(el))*math.sin(math.radians(az)),-math.cos(math.radians(el))*math.cos(math.radians(az)),math.sin(math.radians(el))))
    cam.location=ctr+d*1500; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); cam.data.ortho_scale=size
    sc.render.filepath=f"G:/GEC/PAROL/3D/screenshots/{prefix}_{v}.png"; bpy.ops.render.render(write_still=True)
