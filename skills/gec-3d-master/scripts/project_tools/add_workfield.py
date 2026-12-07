# Рабочее поле робота на рельсе: поле захвата (сектор 374 мм, J1 ±97°) протягивается по ходу каретки J0 и обводится прямоугольной рамкой стола.
# blender -b PAROL6_assembly.blend --python add_workfield.py   (после add_rail_axis.py, можно повторно)
import bpy, bmesh, json, math
from mathutils import Vector

BLEND = "G:/GEC/PAROL/3D/PAROL6_assembly.blend"
PR = json.load(open("G:/GEC/PAROL/3D/CAD/rail_axis_params.json"))
TMIN, TMAX = PR["TRAVEL"]
COLN = "Рабочее поле стола (рельс)"
sc = bpy.context.scene

for o in list(bpy.data.objects):
    if o.name.startswith(("Поле_стола", "Рамка_стола", "Подпись_стол")): bpy.data.objects.remove(o, do_unlink=True)
old = bpy.data.collections.get(COLN)
if old: bpy.data.collections.remove(old)
col = bpy.data.collections.new(COLN); sc.collection.children.link(col)

# поле стола: капсула (прямоугольник с двумя полукругами): J1 вращается на ±180° вокруг оси, радиус поля захвата 374 мм
RF = 374.0
ring = []
for i in range(13): ring.append((TMIN + (TMAX - TMIN) * i / 12, RF))
for i in range(1, 36): a_ = math.pi / 2 - math.pi * i / 36; ring.append((TMAX + RF * math.cos(a_), RF * math.sin(a_)))
for i in range(13): ring.append((TMAX - (TMAX - TMIN) * i / 12, -RF))
for i in range(1, 36): a_ = -math.pi / 2 - math.pi * i / 36; ring.append((TMIN + RF * math.cos(a_), RF * math.sin(a_)))
class _S: pass
sw = _S(); sw.bounds = (min(p[0] for p in ring), min(p[1] for p in ring), max(p[0] for p in ring), max(p[1] for p in ring))
minx, miny, maxx, maxy = sw.bounds
L, Wd = maxx - minx, maxy - miny
print("FIELD", round(minx), round(maxx), round(miny), round(maxy))

def mat(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba; m.diffuse_color = rgba
    return m
# поле: плоская заливка
me = bpy.data.meshes.new("Поле_стола_заливка"); bm = bmesh.new()
ext = ring
vs = [bm.verts.new((x, y, 0.4)) for x, y in ext]
es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
bmesh.ops.triangle_fill(bm, edges=es, use_beauty=True)
bm.to_mesh(me); bm.free()
fo = bpy.data.objects.new("Поле_стола_заливка", me); col.objects.link(fo)
src = bpy.data.objects.get("Рабочее_поле_захвата")
gm = mat("WF_поле", (0.2, 0.8, 0.35, 0.35)); fo.data.materials.append(gm); fo.color = (0.2, 0.8, 0.35, 0.35)
# контур поля (толстая линия)
c = bpy.data.curves.new("Поле_стола_контур", "CURVE"); c.dimensions = "3D"; c.bevel_depth = 2.0
spl = c.splines.new("POLY"); spl.points.add(len(ext) - 1)
for p, (x, y) in zip(spl.points, ext): p.co = (x, y, 1.0, 1.0)
spl.use_cyclic_u = True
co = bpy.data.objects.new("Поле_стола_контур", c); col.objects.link(co)
co.data.materials.append(mat("WF_контур", (0.05, 0.5, 0.15, 1))); co.color = (0.05, 0.5, 0.15, 1)
# рамка стола
rc = bpy.data.curves.new("Рамка_стола", "CURVE"); rc.dimensions = "3D"; rc.bevel_depth = 4.0
sp = rc.splines.new("POLY"); sp.points.add(3)
for p, (x, y) in zip(sp.points, ((minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy))): p.co = (x, y, 2.0, 1.0)
sp.use_cyclic_u = True
ro = bpy.data.objects.new("Рамка_стола", rc); col.objects.link(ro)
ro.data.materials.append(mat("WF_рамка", (0.9, 0.1, 0.1, 1))); ro.color = (0.9, 0.1, 0.1, 1)
# подписи
def text(name, body, loc, size=24, rot=0.0, rgba=(0.1, 0.1, 0.1, 1)):
    t = bpy.data.curves.new(name, "FONT"); t.body = body; t.size = size; t.align_x = "CENTER"
    o = bpy.data.objects.new(name, t); col.objects.link(o)
    o.location = loc; o.rotation_euler = (0, 0, rot)
    o.data.materials.append(mat("WF_текст", rgba)); o.color = rgba
    return o
cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
text("Подпись_стол_длина", "Рамка стола: %d мм вдоль рельса" % round(L), (cx, miny - 40, 2.0), 26, rgba=(0.9, 0.1, 0.1, 1))
text("Подпись_стол_ширина", "%d мм поперёк" % round(Wd), (minx - 40, cy, 2.0), 26, math.pi / 2, (0.9, 0.1, 0.1, 1))
text("Подпись_стол_поле", "Рабочее поле печати: ход каретки %d мм (%d…%d) + поле захвата 374 мм с обеих сторон, J1 ±180°" % (round(TMAX - TMIN), round(TMIN), round(TMAX)), (cx, maxy + 40, 2.0), 22, rgba=(0.05, 0.5, 0.15, 1))
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("WORKFIELD_ADDED")
