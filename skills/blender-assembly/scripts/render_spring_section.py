# Разрез подпружиненного пальца: blender -b file --python render_spring_section.py -- префикс прогиб_мм
import bpy, sys, math
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--")+1:]; prefix = a[0]; defl = float(a[1])
sc = bpy.context.scene
keep = ("Губка_А", "Палец_А_плавающий", "Пружина_пальца_А", "Упор_пружины", "Винт_регулировки_пружины", "Накладка_А")
for o in bpy.data.objects:
    if o.type == "MESH": o.hide_render = o.name not in keep
c = bpy.data.objects["УПРАВЛЕНИЕ_суставами"]; c.animation_data.action = None
c["Захват_раскрытие"] = 0.0; c["Прогиб_пальца"] = defl; c.update_tag()
bpy.context.view_layer.update()
G = bpy.data.objects["Концевой_узел_G"]
car = bpy.data.objects["Губка_А"]
# вырез: куб на y > 2 в системе G
cube = bpy.data.objects.new("cut", bpy.data.meshes.new("cut"))
import bmesh
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(cube.data); bm.free()
sc.collection.objects.link(cube); cube.parent = G; cube.matrix_parent_inverse = Matrix.Identity(4)
cube.scale = (200, 100, 200); cube.location = (20, 2 + 50, 40); cube.hide_render = True
for nm in ("Губка_А", "Палец_А_плавающий"):
    o = bpy.data.objects[nm]
    m = o.modifiers.new("cut", "BOOLEAN"); m.operation = "DIFFERENCE"; m.object = cube; m.solver = "FAST"
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_cavity = True
sc.render.resolution_x = 1400; sc.render.resolution_y = 800
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (1, 1, 1)
sc.view_settings.view_transform = "Standard"; sc.display.shading.background_type = "WORLD"
cam = bpy.data.objects["Camera"]; sc.camera = cam; cam.data.type = "ORTHO"; cam.data.clip_end = 5000
bpy.context.view_layer.update()
M = G.matrix_world
dirw = (M.to_3x3() @ Vector((0, 1, 0))).normalized(); upw = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
ctr = M @ Vector((17, 2, 42))
cam.location = ctr + dirw * 1200
z = dirw; x = upw.cross(z).normalized(); y = z.cross(x)
cam.rotation_euler = Matrix(((x.x, y.x, z.x), (x.y, y.y, z.y), (x.z, y.z, z.z))).to_euler()
cam.data.ortho_scale = 70; cam.data.clip_start = 1000
sc.render.filepath = f"G:/GEC/PAROL/3D/screenshots/{prefix}.png"
bpy.ops.render.render(write_still=True)
