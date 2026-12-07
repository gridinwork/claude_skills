# blender -b PAROL6_assembly_steps.blend --python trim_steps.py -- OUT.blend : оставляет только видимые в анимации объекты, сжимает
import bpy, sys
out = sys.argv[sys.argv.index("--")+1]
keep = set()
for o in bpy.data.objects:
    if o.type in ("CAMERA","FONT","EMPTY") or o.name.startswith(("Подпись","Сборка_цель","УПРАВЛЕНИЕ")): keep.add(o)
    elif o.type == "MESH" and not (o.hide_viewport and not (o.animation_data and o.animation_data.action)): keep.add(o)
for o in list(bpy.data.objects):
    if o not in keep: bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
LITE = "lite" in sys.argv
if LITE:
    for o in list(bpy.data.objects):
        if o.type == "MESH" and len(o.data.polygons) > 40000:
            if o.data.users > 1: o.data = o.data.copy()
            md = o.modifiers.new("dec", "DECIMATE"); md.ratio = 0.25
            bpy.context.view_layer.objects.active = o
            for q in bpy.context.view_layer.objects: q.select_set(False)
            o.select_set(True)
            try: bpy.ops.object.modifier_apply(modifier="dec")
            except Exception as e: print("dec fail", o.name, e)
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
for w in bpy.context.window_manager.windows:
    for a in w.screen.areas:
        if a.type == "VIEW_3D":
            for sp in a.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "SOLID"; sp.shading.light = "STUDIO"; sp.shading.color_type = "OBJECT"; sp.shading.show_cavity = False; sp.overlay.show_overlays = False
                    sp.region_3d.view_perspective = "CAMERA"
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("TRIM_OK")
