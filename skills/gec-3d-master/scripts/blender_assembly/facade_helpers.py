# Помощники наружного вида и премиального рендера EEVEE (навык gec-3d-master, справочник 17).
# Взято из рабочего скрипта фасада станции (04.12.2026), без данных проекта.
# Единицы: сетки в мм, объекты со scale = S (0,001) — 1 мм = 1 единица сетки. Фасад смотрит в −x, +y — слева.
# Подключение: exec(open(".../facade_helpers.py", encoding="utf-8").read()) в скрипте Blender, затем задать FONT/FONTR при необходимости.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
S = 0.001; sc = bpy.context.scene
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf"); FONTR = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf")

def mat(name, rgba, blend=False):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    if rgba[3] < 1 or blend:
        m.surface_render_method = "BLENDED"
    return m

def hexc(h, a=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, a)

def mk(name, bm, m, c, mods=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.scale = (S, S, S); c.objects.link(o)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False
    return o

def box(name, x0, x1, y0, y1, z0, z1, m, c):
    bm = bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((x0 + x1) / 2 + v.co.x * abs(x1 - x0), (y0 + y1) / 2 + v.co.y * abs(y1 - y0), (z0 + z1) / 2 + v.co.z * abs(z1 - z0)))
    return mk(name, bm, m, c)

def cyl(name, r, z0, z1, x, y, m, c, seg=32, axis="z"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=abs(z1 - z0))
    for v in bm.verts:
        if axis == "z":
            v.co = Vector((x + v.co.x, y + v.co.y, (z0 + z1) / 2 + v.co.z))
        elif axis == "x":        # z0..z1 — по x, (x, y) -> (y, z)
            v.co = Vector(((z0 + z1) / 2 + v.co.z, x + v.co.x, y + v.co.y))
        else:                    # по y: z0..z1 по y, (x, y) -> (x, z)
            v.co = Vector((x + v.co.x, (z0 + z1) / 2 + v.co.z, y + v.co.y))
    return mk(name, bm, m, c)

def tube(name, ro, ri, z0, z1, x, y, m, c, seg=48):
    bm = bmesh.new(); rings = []
    for z in (z0, z1):
        for r in (ro, ri):
            rings.append([bm.verts.new((x + r * math.cos(2 * math.pi * i / seg), y + r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    oA, iA, oB, iB = rings
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((oA[i], oA[j], oB[j], oB[i])); bm.faces.new((iA[j], iA[i], iB[i], iB[j]))
        bm.faces.new((oA[j], oA[i], iA[i], iA[j])); bm.faces.new((oB[i], oB[j], iB[j], iB[i]))
    return mk(name, bm, m, c)

def arc_band(name, r0, r1, a0, a1, z0, z1, x, y, m, c, seg=24):
    """Кольцевой сектор (подкова) от угла a0 до a1, градусы."""
    bm = bmesh.new(); pts = []
    for k in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * k / seg)
        pts.append([bm.verts.new((x + r * math.cos(a), y + r * math.sin(a), z)) for r in (r0, r1) for z in (z0, z1)])
    for k in range(seg):
        A, B = pts[k], pts[k + 1]   # 0:(r0,z0) 1:(r0,z1) 2:(r1,z0) 3:(r1,z1)
        bm.faces.new((A[0], B[0], B[1], A[1])); bm.faces.new((A[2], A[3], B[3], B[2]))
        bm.faces.new((A[0], A[2], B[2], B[0])); bm.faces.new((A[1], B[1], B[3], A[3]))
    for E in (pts[0], pts[-1]):
        bm.faces.new((E[0], E[1], E[3], E[2]))
    return mk(name, bm, m, c)

def outline(name, pts, r, m, c, closed=True):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1); sp.use_cyclic_u = closed
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    o = bpy.data.objects.new(name, cu); o.scale = (S, S, S); c.objects.link(o); cu.materials.append(m); return o

def text(name, s, x, y, z, size, m, c, font=FONT, align="CENTER", ext=0.4):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = s; cu.font = font; cu.size = size; cu.align_x = align; cu.align_y = "CENTER"
    cu.extrude = ext
    o = bpy.data.objects.new(name, cu); o.scale = (S, S, S); o.location = Vector((x, y, z)) * S
    o.rotation_euler = (math.pi / 2, 0, -math.pi / 2); c.objects.link(o); cu.materials.append(m); return o

def pm(name, col, rough=0.5, metal=0.0, alpha=1.0, emit=None, estr=0.0, img=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], o.inputs[0])
    c = hexc(col) if isinstance(col, str) else col
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if emit:
        b.inputs["Emission Color"].default_value = hexc(emit); b.inputs["Emission Strength"].default_value = estr
    if img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img, check_existing=True)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = estr; b.inputs["Roughness"].default_value = 0.15
    if alpha < 1:
        m.surface_render_method = "BLENDED"
        try:
            m.use_transparency_overlap = False
        except Exception:
            pass
    m.diffuse_color = (c[0], c[1], c[2], alpha)
    return m

def screen_mat(name, img, estr=1.4):
    """Экран — только свечение картинки (чёрное остаётся чёрным, без бликов)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img, check_existing=True)
    nt.links.new(t.outputs["Color"], e.inputs["Color"]); e.inputs["Strength"].default_value = estr
    nt.links.new(e.outputs[0], o.inputs[0]); m.diffuse_color = (0.05, 0.05, 0.05, 1)
    return m

def uvplane(name, x, y0, y1, z0, z1, m, c):
    """Плоскость в плоскости yz, смотрит в −x; картинка читается с фасада (лево = +y)."""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    vs = [bm.verts.new((x, y1, z0)), bm.verts.new((x, y0, z0)), bm.verts.new((x, y0, z1)), bm.verts.new((x, y1, z1))]
    f = bm.faces.new(vs)
    for l in f.loops:
        l[uv].uv = ((y1 - l.vert.co.y) / (y1 - y0), (l.vert.co.z - z0) / (z1 - z0))
    return mk(name, bm, m, c)

def rr_pts(yc, zc, w, h, r, seg=8):
    pts = []
    for (cy, cz, a0) in ((yc - w / 2 + r, zc - h / 2 + r, 180), (yc + w / 2 - r, zc - h / 2 + r, 270),
                         (yc + w / 2 - r, zc + h / 2 - r, 0), (yc - w / 2 + r, zc + h / 2 - r, 90)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); pts.append((cy + r * math.cos(a), cz + r * math.sin(a)))
    return pts

def rrslab(name, x0, x1, yc, zc, w, h, r, m, c):
    """Пластина со скруглёнными углами в плоскости yz, толщина по x."""
    bm = bmesh.new(); P = rr_pts(yc, zc, w, h, r)
    A = [bm.verts.new((x0, y, z)) for (y, z) in P]; B = [bm.verts.new((x1, y, z)) for (y, z) in P]
    bm.faces.new(A); bm.faces.new(list(reversed(B)))
    n = len(P)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((A[i], A[j], B[j], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mk(name, bm, m, c)

def rr_outline(name, x, yc, zc, w, h, r, rad, m, c):
    return outline(name, [(x, y, z) for (y, z) in rr_pts(yc, zc, w, h, r)], rad, m, c, closed=True)

def contactless(name, x, yc, zc, s, m, c):
    """Значок бесконтактной оплаты «)))» — 3 дуги, раскрыты вправо (к −y)."""
    objs = []
    for k, R in enumerate((0.35, 0.65, 0.95)):
        pts = []
        for i in range(13):
            a = math.radians(-50 + 100 * i / 12)
            pts.append((x, yc - s * 0.2 - s * R * math.cos(a), zc + s * R * math.sin(a)))
        objs.append(outline(f"{name}_{k}", pts, s * 0.045, m, c, closed=False))
    return objs

def warp_text(name, s, cx, cy, r, z, size, m, c, font=None, ext=0.25, track=0.0):
    """Надпись на цилиндре: плоский текст → изгиб по радиусу r вокруг оси (cx, cy)."""
    t = text(name + "_tmp", s, cx - r, cy, z, size, m, c, font=font or FONT, ext=ext)
    t.data.space_character = 1.0 + track
    dg = bpy.context.evaluated_depsgraph_get(); te = t.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(te); MW = t.matrix_world.copy()
    bm = bmesh.new(); bm.from_mesh(me)
    for v in bm.verts:
        w = (MW @ v.co) / S
        d = w.x - (cx - r); tt = max(-r + 1, min(r - 1, w.y - cy))
        v.co = Vector((cx - math.sqrt(r * r - tt * tt) + d - ext - 0.15, w.y, w.z))
    bpy.data.objects.remove(t, do_unlink=True); bpy.data.meshes.remove(me)
    o = mk(name, bm, m, c)
    return o

def light(name, kind, loc, rot_to, power, color, size=0.1, size_y=None, c=None):
    ld = bpy.data.lights.new(name, kind); ld.energy = power; ld.color = color
    if kind == "AREA":
        ld.shape = "RECTANGLE" if size_y else "SQUARE"; ld.size = size
        if size_y: ld.size_y = size_y
    o = bpy.data.objects.new(name, ld); (c or sc.collection).objects.link(o)
    o.location = Vector(loc) * S
    o.rotation_euler = (Vector(rot_to) * S - o.location).to_track_quat("-Z", "Y").to_euler()
    return o

def setmat(o, m):
    if o is None:
        return
    if o.type in ("MESH", "CURVE", "FONT"):
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.materials.clear(); o.data.materials.append(m)

def obp(prefix):
    for o in bpy.data.objects:
        if o.name.startswith(prefix):
            return o
    return None

def back_liner(pfx, x0, x1, ny0, ny1, sy0, sy1, m, c, z0=852.0, z1=1130.0, sz0=902.0, sz1=928.0):
    """Задняя облицовка ниши с окном под датчик стакана VL53L0X (y sy0…sy1, z sz0…sz1)."""
    box(f"{pfx}_ФАС_ниша_зад_п", x0, x1, ny0, sy0, z0, z1, m, c)
    box(f"{pfx}_ФАС_ниша_зад_л", x0, x1, sy1, ny1, z0, z1, m, c)
    box(f"{pfx}_ФАС_ниша_зад_н", x0, x1, sy0, sy1, z0, sz0, m, c)
    box(f"{pfx}_ФАС_ниша_зад_в", x0, x1, sy0, sy1, sz1, z1, m, c)


def ob(n):
    return bpy.data.objects.get(n)

# ---------------- проверка пересечений новых деталей с механизмами ----------------
def bvh_of(o):
    dg = bpy.context.evaluated_depsgraph_get(); oe = o.evaluated_get(dg); me = oe.to_mesh()
    vs_ = [o.matrix_world @ v.co for v in me.vertices]; fs = [list(p.vertices) for p in me.polygons]
    oe.to_mesh_clear(); return (BVHTree.FromPolygons(vs_, fs) if fs else None), vs_

def collisions(new_objs, old_objs):
    """Пары пересечений (AABB → BVH). Исключения передавать заранее отфильтрованным old_objs (короткие куски имён!)."""
    def aabb(vs_):
        return [min(v[i] for v in vs_) for i in range(3)], [max(v[i] for v in vs_) for i in range(3)]
    OLDB = []
    for o in old_objs:
        b_, v_ = bvh_of(o)
        if b_:
            OLDB.append((o, b_, aabb(v_)))
    hits = []
    for o in new_objs:
        b_, v_ = bvh_of(o)
        if not b_:
            continue
        lo, hi = aabb(v_)
        for (o2, b2, (lo2, hi2)) in OLDB:
            if all(lo[i] <= hi2[i] and lo2[i] <= hi[i] for i in range(3)) and b_.overlap(b2):
                hits.append(f"{o.name} x {o2.name}")
    return hits

# ---------------- тёмная сцена и свечение ----------------
def premium_render_setup(samples=48, world=(0.012, 0.012, 0.014, 1)):
    for nm in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = nm; break
        except TypeError:
            pass
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    w = sc.world or bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = world; bg.inputs[1].default_value = 1.0
    sc.use_nodes = True; nt = sc.node_tree; nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers"); gl = nt.nodes.new("CompositorNodeGlare"); co = nt.nodes.new("CompositorNodeComposite")
    for gt in ("BLOOM", "FOG_GLOW"):
        try:
            gl.glare_type = gt; break
        except TypeError:
            pass
    for k, v in (("quality", "MEDIUM"), ("threshold", 1.2), ("size", 7), ("mix", -0.55)):
        try:
            setattr(gl, k, v)
        except Exception:
            pass
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"]); nt.links.new(gl.outputs["Image"], co.inputs["Image"])

def shot(cam, path, at, frm, lens, res):
    """Камера из точки frm (мм) на точку at (мм), рендер в path."""
    cam.location = Vector(frm) * S; cam.rotation_euler = (Vector(at) * S - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens; sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
