# Разрез крепления плиты к держателю через винт 1: blender -b file --python render_mount_section.py -- имя
import bpy, sys, bmesh
from mathutils import Vector, Matrix
prefix = sys.argv[sys.argv.index("--")+1]
sc = bpy.context.scene
keep = ("Pneumatic_gripper_holder", "ee_Плита_лоток_камеры", "ee_Винт_M4x12_стенка_1", "ee_Винт_M4x12_стенка_2", "ee_Гайка_M4_1", "ee_Гайка_M4_2", "ee_Планка_стенки_внутр")
for o in bpy.data.objects:
    if o.type == "MESH": o.hide_render = o.name not in keep
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]; c.animation_data.action = None
for k in ("J1","J2","J3","J4","J5","J6"): c[k] = 0.0
c.update_tag(); bpy.context.view_layer.update()
G = bpy.data.objects["Концевой_узел_G"]
cube = bpy.data.objects.new("cut", bpy.data.meshes.new("cut"))
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(cube.data); bm.free()
sc.collection.objects.link(cube); cube.parent = G; cube.matrix_parent_inverse = Matrix.Identity(4)
cube.scale = (100, 300, 300); cube.location = (11.9 + 50, 0, 0); cube.hide_render = True
for nm in ("Pneumatic_gripper_holder", "ee_Плита_лоток_камеры", "ee_Планка_стенки_внутр"):
    m = bpy.data.objects[nm].modifiers.new("cut2", "BOOLEAN"); m.operation = "DIFFERENCE"; m.object = cube; m.solver = "FAST"
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_cavity = True
sc.render.resolution_x = 1400; sc.render.resolution_y = 900
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sc.display.shading.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.type = "ORTHO"; cam.data.clip_end = 5000; cam.data.clip_start = 1000
M = G.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
dirw = (M.to_3x3() @ Vector((1, 0, 0))).normalized(); upw = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
ctr = M @ Vector((11.9, 8, -8))
cam.location = ctr + dirw * 1200
z = dirw; x = upw.cross(z).normalized(); y = z.cross(x)
cam.rotation_euler = Matrix(((x.x, y.x, z.x), (x.y, y.y, z.y), (x.z, y.z, z.z))).to_euler()
cam.data.ortho_scale = 90
sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}.png"
bpy.ops.render.render(write_still=True)
