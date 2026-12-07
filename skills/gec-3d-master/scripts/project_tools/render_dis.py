import bpy, sys
a = sys.argv[sys.argv.index("--")+1:]
prefix = a[0]; frames = [int(x) for x in a[1:]]
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1); sh.background_type = "WORLD"; sc.view_settings.view_transform = "Standard"
for f in frames:
    sc.frame_set(f); sc.render.filepath = "G:/GEC/PAROL/3D/screenshots/%s_%04d.png" % (prefix, f); bpy.ops.render.render(write_still=True)
