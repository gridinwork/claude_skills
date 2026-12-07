# -*- coding: utf-8 -*-
"""
gec-assembly, часть 5: просмотр для инженера.
  ghost / unghost          - сделать детали полупрозрачными (с уровнем) и вернуть
  hide / show / isolate    - погасить деталь, показать, оставить только выбранные; restore_view() возвращает всё как было
  by_link / by_pattern     - выбрать детали звена или по маске имени (чтобы гасить группами)
  xray                     - общий рентген окна
  section / section_clear  - разрез деталей плоскостью (с крышкой на срезе, где возможно), положение регулируется offset
  section_scan             - серия картинок разреза с шагом (для проверки внутренних посадок)
Внутри окна: переключатели и ползунки в панели «Сборка» (asm_ui). В фоне - вызовом функций.
"""
import bpy, bmesh, math, fnmatch, os
import numpy as np
from mathutils import Vector, Matrix
import asm

_ghost_saved = {}      # имя объекта -> список исходных материалов
_hidden = {}           # имя объекта -> (hide_viewport, hide_render, hide_get)
_section = dict(copies={}, hidden=[])

def _names(sel):
    """sel: список имён/объектов, маска со звёздочкой ('J5_*'), 'selected' или None (все видимые меши)"""
    if sel is None: return [o.name for o in bpy.data.objects if o.type == 'MESH']
    if sel == "selected": return [o.name for o in bpy.context.selected_objects if o.type == 'MESH']
    if isinstance(sel, str): sel = [sel]
    out = []
    for s in sel:
        if not isinstance(s, str): out.append(s.name)
        elif any(c in s for c in "*?["): out += [o.name for o in bpy.data.objects if o.type == 'MESH' and fnmatch.fnmatch(o.name, s)]
        elif s in bpy.data.objects: out.append(s)
    return out

def by_link(k):
    """все детали звена k (0 основание, 1..6 звенья манипулятора)"""
    return [o.name for o in bpy.data.objects if o.type == 'MESH' and asm.link_index(o) == k]
def by_pattern(mask): return _names(mask)


# ---------------------------------------------------------------- полупрозрачность
def _ghost_material(base, alpha):
    nm = "asm_ghost_%s_%d" % (base.name, int(alpha * 100))
    m = bpy.data.materials.get(nm)
    if m is None:
        m = base.copy(); m.name = nm
        c = list(base.diffuse_color); c[3] = alpha; m.diffuse_color = c
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"), ("show_transparent_back", False)):
            if hasattr(m, attr):
                try: setattr(m, attr, val)
                except Exception: pass
    return m

def ghost(sel, alpha=0.25, color=None):
    """Сделать выбранные детали полупрозрачными (alpha 0..1). Материалы запоминаются; unghost() возвращает. Цвет можно задать общим."""
    n = 0
    for name in _names(sel):
        o = bpy.data.objects[name]
        if name not in _ghost_saved: _ghost_saved[name] = [s.material for s in o.material_slots] or [None]
        if not o.material_slots:
            o.data.materials.append(bpy.data.materials.new("asm_base_" + name))
        for s in o.material_slots:
            base = _ghost_saved[name][0] or bpy.data.materials.new("asm_base_" + name)
            m = _ghost_material(base, alpha)
            if color is not None: m.diffuse_color = (*color[:3], alpha)
            s.material = m
        o.show_transparent = True; n += 1
    _viewport_materials()
    return n

def unghost(sel=None):
    for name in (_names(sel) if sel is not None else list(_ghost_saved)):
        o = bpy.data.objects.get(name)
        if o is None or name not in _ghost_saved: continue
        mats = _ghost_saved.pop(name)
        for s, m in zip(o.material_slots, mats): s.material = m
        o.show_transparent = False

def _viewport_materials():
    for w in bpy.context.window_manager.windows if bpy.context.window_manager else []:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                sh = a.spaces[0].shading
                if sh.type in ('SOLID',): sh.color_type = 'MATERIAL'
    bpy.context.scene.display.shading.color_type = 'MATERIAL'

def xray(on=True, alpha=0.4):
    """общий рентген в окнах 3D"""
    bpy.context.scene.display.shading.show_xray = on; bpy.context.scene.display.shading.xray_alpha = alpha
    for w in bpy.context.window_manager.windows if bpy.context.window_manager else []:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D': a.spaces[0].shading.show_xray = on; a.spaces[0].shading.xray_alpha = alpha


# ---------------------------------------------------------------- погасить / показать
def hide(sel, render=True):
    """Погасить детали (скрыть в окне и при рендере). Запоминается для restore_view()."""
    n = 0
    for name in _names(sel):
        o = bpy.data.objects[name]
        _hidden.setdefault(name, (o.hide_viewport, o.hide_render))
        o.hide_set(True); o.hide_render = render or o.hide_render; n += 1
    return n

def show(sel):
    for name in _names(sel):
        o = bpy.data.objects[name]; o.hide_set(False); o.hide_viewport = False
        if name in _hidden: o.hide_render = _hidden.pop(name)[1]
        else: o.hide_render = False

def isolate(sel):
    """Оставить только выбранные, остальные погасить (как «изолировать» в CAD)."""
    keep = set(_names(sel)); n = 0
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        if o.name in keep: show(o.name)
        elif not o.hide_get(): hide(o.name); n += 1
    return n

def restore_view():
    """Вернуть всё, что погашено/сделано прозрачным/разрезано этим навыком."""
    section_clear(); unghost()
    for name in list(_hidden):
        o = bpy.data.objects.get(name)
        if o: o.hide_set(False); o.hide_viewport = _hidden[name][0]; o.hide_render = _hidden[name][1]
    _hidden.clear()


# ---------------------------------------------------------------- разрез
def _plane(axis="X", offset=0.0, point=None, normal=None):
    if point is not None: return Vector(point), Vector(normal).normalized()
    n = Vector({"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis.upper()]); return n * offset, n

def _cut_copy(o, p, n, keep, cap):
    """Копия объекта, обрезанная плоскостью (мировые p,n). keep: 'back' - оставить сторону против нормали, 'front' - по нормали."""
    bm = bmesh.new(); me = o.data; bm.from_mesh(me); bm.transform(o.matrix_world)
    d = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=p, plane_no=n,
                               clear_inner=(keep == "front"), clear_outer=(keep == "back"))
    capped = False
    if cap:
        edges = [e for e in d["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if edges:
            try:
                r = bmesh.ops.edgenet_fill(bm, edges=edges, mat_nr=0, use_smooth=False, sides=0)
                capped = bool(r.get("faces"))
                for f in r.get("faces", []): f.normal_update()
            except Exception:
                try: bmesh.ops.holes_fill(bm, edges=edges, sides=0); capped = True
                except Exception: capped = False
    if not bm.verts: bm.free(); return None, False
    nm = bpy.data.meshes.new(o.name + "_cut"); bm.to_mesh(nm); bm.free()
    c = bpy.data.objects.new(o.name + "_cut", nm); bpy.context.scene.collection.objects.link(c)
    c.color = o.color; [c.data.materials.append(s.material) for s in o.material_slots if s.material]
    return c, capped

def section(sel, axis="X", offset=0.0, keep="back", cap=True, point=None, normal=None):
    """
    Разрез плоскостью: axis X/Y/Z (мировые оси) и offset (мм) или произвольные point/normal. Исходные детали гасятся, создаются обрезанные копии
    (<имя>_cut) с «крышкой» на срезе, где контур замкнут. Повторный вызов с другим offset заново режет исходники - так регулируется разрез.
    Возвращает (число деталей, сколько удалось закрыть крышкой).
    """
    section_clear(); p, n = _plane(axis, offset, point, normal); done = capped = 0
    for name in _names(sel):
        o = bpy.data.objects[name]
        if o.hide_get() and name not in _hidden: continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; d = [(b - p).dot(n) for b in bb]
        if max(d) < 0 and keep == "back" or min(d) > 0 and keep == "front": continue            # деталь целиком в оставляемой части: не режем
        if max(d) < 0 or min(d) > 0:
            continue
        c, ok = _cut_copy(o, p, n, keep, cap)
        if c is None: o.hide_set(True); _section["hidden"].append(name); continue
        _section["copies"][name] = c.name; o.hide_set(True); _section["hidden"].append(name); done += 1; capped += int(ok)
    return done, capped

def section_clear():
    for orig, cp in list(_section["copies"].items()):
        c = bpy.data.objects.get(cp)
        if c:
            me = c.data; bpy.data.objects.remove(c)
            if me.users == 0: bpy.data.meshes.remove(me)
    for name in _section["hidden"]:
        o = bpy.data.objects.get(name)
        if o and name not in _hidden: o.hide_set(False)
    _section["copies"].clear(); _section["hidden"].clear()

def section_scan(sel, axis, offsets, out_dir, view_loc=None, resolution=(900, 700)):
    """Серия разрезов с шагом: для каждого offset рендер PNG (Workbench). Для осмотра внутренних посадок и зазоров."""
    os.makedirs(out_dir, exist_ok=True); sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y = resolution; files = []
    for i, off in enumerate(offsets):
        section(sel, axis, off); sc.render.filepath = os.path.join(out_dir, "section_%s_%03d_%+.1f.png" % (axis, i, off))
        bpy.ops.render.render(write_still=True); files.append(sc.render.filepath)
    section_clear(); return files
