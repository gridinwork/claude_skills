import bpy, math, sys
from mathutils import Vector
a=sys.argv[sys.argv.index("--")+1:]; prefix=a[0]; frames=[int(x) for x in a[1].split(",")]; ctr=Vector((float(a[2]),float(a[3]),float(a[4]))); size=float(a[5]); az=float(a[6]); el=float(a[7])
sc=bpy.context.scene
for c in bpy.data.collections:
    if "не размещены" in c.name or c.name.startswith("Метки") or c.name.startswith("Каркас"): c.hide_viewport=True; c.hide_render=True
for o in bpy.data.objects:
    if o.name.startswith("URDF_"): o.hide_render=True
sc.render.engine="BLENDER_WORKBENCH"; sc.display.shading.light="STUDIO"; sc.display.shading.color_type="MATERIAL"
sc.render.resolution_x=1600; sc.render.resolution_y=1000
w=bpy.data.worlds.new("w"); sc.world=w; w.color=(1,1,1); sc.view_settings.view_transform="Standard"; sc.display.shading.background_type="WORLD"
cam=bpy.data.objects["Camera"]; sc.camera=cam; cam.data.clip_end=10000; cam.data.type="ORTHO"
d=Vector((math.cos(math.radians(el))*math.sin(math.radians(az)),-math.cos(math.radians(el))*math.cos(math.radians(az)),math.sin(math.radians(el))))
cam.location=ctr+d*2000; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); cam.data.ortho_scale=size
for f in frames:
    sc.frame_set(f); sc.render.filepath=f"G:/GEC/PAROL/3D/screenshots/{prefix}_f{f:03d}.png"; bpy.ops.render.render(write_still=True)
