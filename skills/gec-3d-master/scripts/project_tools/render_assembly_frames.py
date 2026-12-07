# blender -b PAROL6_assembly_steps.blend --python render_assembly_frames.py -- OUTPREFIX WIDTH f1,f2,f3 | range:START:END:STEP
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
pre, W = a[0], int(a[1])
spec = a[2]
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = False; sh.show_xray = False
sc.render.resolution_x, sc.render.resolution_y = W, int(W * 9 / 16); sc.render.resolution_percentage = 100
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
os.makedirs(os.path.dirname(pre), exist_ok=True)
if spec.startswith("range:"):
    _, s, e, st = spec.split(":"); frames = list(range(int(s), int(e) + 1, int(st)))
else:
    frames = [int(x) for x in spec.split(",")]
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = "%s%05d.png" % (pre, f)
    bpy.ops.render.render(write_still=True)
print("RENDER_OK", len(frames))
