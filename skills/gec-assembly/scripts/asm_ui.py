# -*- coding: utf-8 -*-
"""
gec-assembly, часть 4: панель в окне Blender (N -> вкладка «Сборка»).
Запуск: открыть PAROL6_assembly.blend, вкладка Scripting, выполнить:
    import sys; sys.path.insert(0, "G:/GEC/PAROL/3D/tools/assembly_skill"); import asm_ui; asm_ui.register()
Что есть: профиль допусков; проверка пересечений/зазоров с подсветкой; перетаскивание манипулятора мышью (удерживать Q); список всех пересечений;
свободный ход выбранной оси; достижимость; нагрузки; взрыв/сборка; выбор плоскости и оси по выделенной грани/курсору; список сопряжений со статусом.
"""
import bpy, json, math
import numpy as np
from mathutils import Vector
import asm, asm_plus as P, asm_mates as AM, asm_view as V, asm_drag as D
from bpy_extras import view3d_utils

_state = dict(rig=None, col=None, pickA=None, pickB=None, mates=[], moving=None, found=[], shading=[], keys=[])

def _ensure():
    if _state["rig"] is None: _state["rig"] = P.Rig()
    return _state["rig"]
def _ensure_col():
    rig = _ensure()
    if _state["col"] is None: _state["col"] = P.Collider2(rig)
    return _state["col"]

class AsmProps(bpy.types.PropertyGroup):
    profile: bpy.props.EnumProperty(name="Допуски печати", items=[(k, k, "") for k in P.PROFILES], default="точный",
                                    update=lambda s, c: P.set_profile(s.profile))
    joint: bpy.props.EnumProperty(name="Ось", items=[(j, j, "") for j in asm.JOINTS], default="J5")
    payload: bpy.props.FloatProperty(name="Груз, кг", default=0.5, min=0.0, max=10.0)
    fit: bpy.props.EnumProperty(name="Посадка", items=[(k, k, "") for k in ("press", "slide", "standard", "loose", "motor")], default="standard")
    explode: bpy.props.FloatProperty(name="Разнос", default=1.0, min=0.0, max=5.0)
    report: bpy.props.StringProperty(name="Отчёт", default="")
    drag_start: bpy.props.EnumProperty(name="Начальная ось", default="AUTO", items=[("AUTO", "по выделенной детали", "")] + [(j, "от " + j, "") for j in asm.JOINTS])
    drag_mode: bpy.props.EnumProperty(name="Режим", default="REACH", items=[("REACH", "тянуть конец", "оси от начальной до конца свободны"), ("ONE", "крутить одну ось", "только начальная ось, движением мыши влево-вправо")])
    drag_tilt: bpy.props.BoolProperty(name="Держать наклон инструмента", default=False)
    ghost_alpha: bpy.props.FloatProperty(name="Прозрачность (1 = непрозрачно)", default=0.25, min=0.02, max=1.0)
    sec_axis: bpy.props.EnumProperty(name="Ось разреза", items=[("X", "X", ""), ("Y", "Y", ""), ("Z", "Z", "")], default="X")
    sec_offset: bpy.props.FloatProperty(name="Положение разреза, мм", default=0.0, step=100, update=lambda s, c: _apply_section(c))
    sec_keep: bpy.props.EnumProperty(name="Оставить", items=[("back", "сторону против оси", ""), ("front", "сторону по оси", "")], default="back")
    sec_names: bpy.props.StringProperty(name="Что резать (маска или selected)", default="selected")

def _apply_section(ctx):
    p = ctx.scene.asm
    if not _state.get("sec_on"): return
    n, c = V.section(p.sec_names if p.sec_names != "selected" else _state.get("sec_sel") or "selected", p.sec_axis, p.sec_offset, p.sec_keep)
    _msg(ctx, "Разрез %s=%.1f: деталей %d, закрыто крышкой %d" % (p.sec_axis, p.sec_offset, n, c))

def _views():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D': yield w, a, a.spaces.active
def _colors_on():
    """подсветка красит object.color - она видна только в режиме Solid с цветом «Object»"""
    for w, a, sp in _views():
        if not any(s[0] == sp for s in _state["shading"]): _state["shading"].append((sp, sp.shading.type, sp.shading.color_type))
        sp.shading.type = 'SOLID'; sp.shading.color_type = 'OBJECT'; a.tag_redraw()
def _colors_off():
    for sp, t, c in _state["shading"]:
        try: sp.shading.type = t; sp.shading.color_type = c
        except Exception: pass
    _state["shading"] = []

def _msg(ctx, text):
    ctx.scene.asm.report = text[:900]; print("[сборка]", text)

class ASM_OT_init(bpy.types.Operator):
    bl_idname = "asm.init"; bl_label = "Подготовить (один раз, ~20 с)"
    def execute(self, ctx):
        _state["rig"] = None; _state["col"] = None; _ensure_col(); _msg(ctx, "Готово: %d деталей, %d контактных пар в базовой позе" % (len(_state["rig"].objs), len(_state["col"].base))); return {'FINISHED'}

class ASM_OT_check(bpy.types.Operator):
    bl_idname = "asm.check"; bl_label = "Новые пересечения от движения"
    def execute(self, ctx):
        col = _ensure_col(); q = asm.get_pose(); r = col.check(q); P.highlight(r); _colors_on()
        _msg(ctx, "Новых (против нулевой позы) пересечений %d (красные), зазор мал %d (оранжевые), риск по допускам %d (жёлтые)%s" % (len(r["collisions"]), len(r["tight"]), len(r["risk"]),
             (": " + "; ".join("%s×%s %.2f" % (a, b, d) for a, b, d in r["collisions"][:3])) if r["collisions"] else ""))
        return {'FINISHED'}

class ASM_OT_clear(bpy.types.Operator):
    bl_idname = "asm.clear"; bl_label = "Снять подсветку"
    def execute(self, ctx): P.clear_highlight(); _colors_off(); return {'FINISHED'}

class ASM_OT_drag(bpy.types.Operator):
    """Удерживайте Q в 3D-виде: манипулятор идёт за курсором; отпустили - остановился. Esc или правая кнопка - отменить"""
    bl_idname = "asm.drag"; bl_label = "Тянуть манипулятор мышью"; bl_options = {'REGISTER', 'UNDO'}
    by_key: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE', 'HIDDEN'})

    def _region(self, ctx, ev):
        for a in ctx.window.screen.areas:
            if a.type != 'VIEW_3D': continue
            for r in a.regions:
                if r.type == 'WINDOW' and r.x <= ev.mouse_x < r.x + r.width and r.y <= ev.mouse_y < r.y + r.height:
                    return a, r, a.spaces.active.region_3d
        return None
    def _start_joint(self, ctx):
        p = ctx.scene.asm
        if p.drag_start != "AUTO": return p.drag_start
        o = ctx.active_object
        k = asm.link_index(o) if (o is not None and o.select_get()) else 0
        return asm.JOINTS[k - 1] if k > 0 else "J1"
    def _grab(self, ctx, ev):
        hit = self._region(ctx, ev)
        if hit is None: return False
        self.area, self.region, self.rv3d = hit
        self.co0 = (ev.mouse_x - self.region.x, ev.mouse_y - self.region.y); self.q_start = asm.get_pose()
        self.depth = Vector(self.rig.ee(self.q_start)[:3, 3]); self.p0 = view3d_utils.region_2d_to_location_3d(self.region, self.rv3d, self.co0, self.depth)
        self.dragging = True; return True
    def _move(self, ctx, ev):
        co = (ev.mouse_x - self.region.x, ev.mouse_y - self.region.y); p = ctx.scene.asm
        if p.drag_mode == "ONE" or self.start == "J6":
            q = D.drag_one(self.rig, self.q_start, self.start, co[0] - self.co0[0]); info = "%s = %.1f°" % (self.start, q[self.start])
        else:
            delta = view3d_utils.region_2d_to_location_3d(self.region, self.rv3d, co, self.depth) - self.p0
            q, err = D.drag_reach(self.rig, self.q_start, asm.get_pose(), self.start, delta, p.drag_tilt)
            info = "свободны %s…J6, отставание %.0f мм" % (self.start, err)
        asm.set_pose(q)
        self.area.header_text_set("ТЯНУ: %s | %s | Esc - отмена" % (info, "  ".join("%s %.0f" % (k, v) for k, v in q.items())))
        self.area.tag_redraw()
    def _finish(self, ctx, cancel=False):
        if cancel: asm.set_pose(self.q_before)
        for a in ctx.window.screen.areas:
            if a.type == 'VIEW_3D': a.header_text_set(None); a.tag_redraw()
        ctx.window.cursor_modal_restore()
        q = asm.get_pose(); _msg(ctx, ("Отменено. " if cancel else "Поза: ") + ", ".join("%s %.1f" % (k, v) for k, v in q.items()))
    def invoke(self, ctx, ev):
        self.rig = _ensure(); asm.clear_anim(); self.q_before = asm.get_pose(); self.dragging = False; self.area = None
        self.start = self._start_joint(ctx)
        if self.by_key and not self._grab(ctx, ev): return {'CANCELLED'}
        ctx.window.cursor_modal_set('SCROLL_XY'); ctx.window_manager.modal_handler_add(self)
        if not self.by_key:
            _msg(ctx, "Режим мыши (%s): зажмите левую кнопку в 3D-виде и тяните; Esc или правая кнопка - выход" % self.start)
        return {'RUNNING_MODAL'}
    def modal(self, ctx, ev):
        if ev.type == 'ESC' or (ev.type == 'RIGHTMOUSE' and ev.value == 'PRESS'):
            self._finish(ctx, cancel=self.dragging or self.by_key); return {'FINISHED'}
        if ev.type == 'Q' and ev.value == 'RELEASE' and self.by_key:
            self._finish(ctx); return {'FINISHED'}
        if not self.by_key:
            if ev.type == 'LEFTMOUSE':
                if ev.value == 'PRESS':
                    return {'RUNNING_MODAL'} if self._grab(ctx, ev) else {'PASS_THROUGH'}
                if ev.value == 'RELEASE' and self.dragging:
                    self.dragging = False; return {'RUNNING_MODAL'}
        if ev.type == 'MOUSEMOVE' and self.dragging:
            self._move(ctx, ev); return {'RUNNING_MODAL'}
        if ev.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'MOUSEMOVE'}: return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'} if self.dragging else {'PASS_THROUGH'}

class ASM_OT_zero(bpy.types.Operator):
    bl_idname = "asm.zero"; bl_label = "Нулевая поза"
    def execute(self, ctx): asm.clear_anim(); asm.set_pose({k: 0.0 for k in asm.JOINTS}); return {'FINISHED'}

class ASM_OT_static(bpy.types.Operator):
    bl_idname = "asm.static"; bl_label = "ВСЕ пересечения (долго)"
    def execute(self, ctx):
        rig = _ensure(); only = {o.name for o in ctx.selected_objects if o.type == 'MESH' and o.name in rig.objs} or None
        wm = ctx.window_manager; wm.progress_begin(0, 100)
        try: res = P.static_scan(rig, asm.get_pose(), only=only, progress=lambda i, n: wm.progress_update(int(100 * i / max(n, 1))))
        finally: wm.progress_end()
        _state["found"] = res; P.highlight(dict(collisions=[r[:3] for r in res], tight=[], risk=[])); _colors_on()
        t = bpy.data.texts.get("Пересечения") or bpy.data.texts.new("Пересечения"); t.clear()
        t.write("Глубина, мм | деталь A | деталь B (посадки подшипников и валов тоже попадают в список)\n" + "".join("%6.2f | %s | %s\n" % (d, a, b) for a, b, d, n in res))
        _msg(ctx, "Пересекающихся пар: %d%s. Нажмите строку ниже, чтобы увидеть пару." % (len(res), " (только с выделенными)" if only else "")); return {'FINISHED'}

class ASM_OT_show_pair(bpy.types.Operator):
    bl_idname = "asm.show_pair"; bl_label = "Показать пару"; index: bpy.props.IntProperty()
    def execute(self, ctx):
        a, b, d, n = _state["found"][self.index]; V.restore_view(); P.clear_highlight()
        P.highlight(dict(collisions=[(a, b, d)], tight=[], risk=[])); bpy.data.objects[b].color = (0.15, 0.35, 1.0, 1.0); _colors_on()
        for o in ctx.selected_objects: o.select_set(False)
        for nm in (a, b): bpy.data.objects[nm].select_set(True)
        V.isolate([a, b])
        for w, area, sp in _views():
            reg = next(r for r in area.regions if r.type == 'WINDOW')
            with ctx.temp_override(window=w, area=area, region=reg): bpy.ops.view3d.view_selected()
            sp.shading.show_xray = True; sp.shading.xray_alpha = 0.55
            break
        _msg(ctx, "%s (красная) × %s (синяя), глубина %.2f мм. Вернуть: «Показать всё»." % (a, b, d)); return {'FINISHED'}

class ASM_OT_sweep(bpy.types.Operator):
    bl_idname = "asm.sweep"; bl_label = "Свободный ход выбранной оси"
    def execute(self, ctx):
        rig = _ensure(); col = _ensure_col(); j = ctx.scene.asm.joint; r = P.sweep_axis(rig, col, j, q0=asm.get_pose(), step=4.0)
        _msg(ctx, "%s: + до %s (%s); − до %s (%s)" % (j, r["plus"][0], r["plus"][1], r["minus"][0], r["minus"][1])); return {'FINISHED'}

class ASM_OT_reach(bpy.types.Operator):
    bl_idname = "asm.reach"; bl_label = "Область достижимости"
    def execute(self, ctx):
        r = P.reach_cloud(_ensure(), n=4000); _msg(ctx, "Достижимость: x %s…%s, y %s…%s, z %s…%s, радиус до %.0f мм" % (r["min"][0], r["max"][0], r["min"][1], r["max"][1], r["min"][2], r["max"][2], r["radius_max"])); return {'FINISHED'}

class ASM_OT_loads(bpy.types.Operator):
    bl_idname = "asm.loads"; bl_label = "Моменты на осях (текущая поза)"
    def execute(self, ctx):
        L = P.loads(_ensure(), asm.get_pose(), ctx.scene.asm.payload); _msg(ctx, "Н·м: " + ", ".join("%s %.2f" % (k, v) for k, v in L.items())); return {'FINISHED'}

class ASM_OT_explode(bpy.types.Operator):
    bl_idname = "asm.explode"; bl_label = "Взрыв-схема"
    def execute(self, ctx): AM.implode(); n = AM.explode(_ensure(), ctx.scene.asm.explode); _msg(ctx, "Разнесено деталей: %d" % n); return {'FINISHED'}
class ASM_OT_implode(bpy.types.Operator):
    bl_idname = "asm.implode"; bl_label = "Собрать обратно"
    def execute(self, ctx): AM.implode(); return {'FINISHED'}

def _selected_face_plane(ctx):
    import bmesh
    o = ctx.active_object
    if o is None or o.type != 'MESH' or o.mode != 'EDIT': return None
    bm = bmesh.from_edit_mesh(o.data); fs = [f for f in bm.faces if f.select]
    if not fs: return None
    f = fs[0]; M = o.matrix_world
    return dict(obj=o.name, p=list(f.calc_center_median()), n=list((M.to_3x3() @ f.normal).normalized()), pw=list(M @ f.calc_center_median()))

class ASM_OT_pick(bpy.types.Operator):
    bl_idname = "asm.pick"; bl_label = "Взять плоскость (выделенная грань в Edit Mode)"; slot: bpy.props.StringProperty(default="A")
    def execute(self, ctx):
        pl = _selected_face_plane(ctx)
        if pl is None: self.report({'WARNING'}, "Войдите в Edit Mode и выделите грань"); return {'CANCELLED'}
        _state["pick" + self.slot] = pl; _msg(ctx, "Плоскость %s: %s" % (self.slot, pl["obj"])); return {'FINISHED'}

class ASM_OT_pick_axis(bpy.types.Operator):
    bl_idname = "asm.pick_axis"; bl_label = "Взять ось отверстия/вала у 3D-курсора"; slot: bpy.props.StringProperty(default="A")
    def execute(self, ctx):
        o = ctx.active_object
        if o is None: return {'CANCELLED'}
        cur = np.array(ctx.scene.cursor.location); best = None
        for c in AM.cylinders(o):
            p = np.array(c["p"]); n = np.array(c["n"]); d = np.linalg.norm(np.cross(cur - p, n))
            if best is None or d < best[0]: best = (d, c)
        if best is None: self.report({'WARNING'}, "Круглых отверстий/валов в объекте не найдено"); return {'CANCELLED'}
        c = best[1]; _state["pick" + self.slot] = dict(obj=c["obj"], pw=c["p"], n=c["n"], axis=True, r=c["r"], kind=c["kind"])
        _msg(ctx, "Ось %s: %s %s Ø%.2f" % (self.slot, c["obj"], c["kind"], 2 * c["r"])); return {'FINISHED'}

class ASM_OT_add_mate(bpy.types.Operator):
    bl_idname = "asm.add_mate"; bl_label = "Добавить сопряжение A→B"; mtype: bpy.props.StringProperty(default="plane_distance")
    def execute(self, ctx):
        a, b = _state["pickA"], _state["pickB"]
        if not a or not b: self.report({'WARNING'}, "Сначала выберите A (на закреплённой) и B (на двигаемой)"); return {'CANCELLED'}
        val = P.fit(ctx.scene.asm.fit) if self.mtype == "plane_distance" else 0.0
        m = dict(type=self.mtype, value=val, name="%s: %s→%s" % (self.mtype, a["obj"], b["obj"]),
                 a=dict(obj=None, p=a["pw"], n=a["n"]), b=dict(obj=b["obj"], p=list(asm.wm(bpy.data.objects[b["obj"]]).inverted() @ Vector(b["pw"])),
                 n=list(asm.wm(bpy.data.objects[b["obj"]]).inverted().to_3x3() @ Vector(b["n"]))))
        _state["mates"].append(m); _state["moving"] = b["obj"]
        st = AM.status(b["obj"], _state["mates"]); _msg(ctx, "Сопряжений %d, осталось степеней свободы: %d%s" % (len(_state["mates"]), st["dof_left"], " КОНФЛИКТ: " + ", ".join(st["conflicting"]) if st["conflict"] else "")); return {'FINISHED'}

class ASM_OT_solve(bpy.types.Operator):
    bl_idname = "asm.solve"; bl_label = "Собрать по сопряжениям"
    def execute(self, ctx):
        if not _state["mates"]: return {'CANCELLED'}
        r = asm.solve_mates(_state["moving"], _state["mates"]); _msg(ctx, "DOF %d, невязка %.4f, не выполнено %d" % (r["dof_left"], r["residual"], len(r["failed"]))); return {'FINISHED'}

class ASM_OT_clear_mates(bpy.types.Operator):
    bl_idname = "asm.clear_mates"; bl_label = "Очистить сопряжения"
    def execute(self, ctx): _state["mates"] = []; return {'FINISHED'}


class ASM_OT_ghost(bpy.types.Operator):
    bl_idname = "asm.ghost"; bl_label = "Сделать выбранные прозрачными"
    def execute(self, ctx): n = V.ghost("selected", ctx.scene.asm.ghost_alpha); _msg(ctx, "Прозрачных деталей: %d" % n); return {'FINISHED'}
class ASM_OT_unghost(bpy.types.Operator):
    bl_idname = "asm.unghost"; bl_label = "Вернуть непрозрачность"
    def execute(self, ctx): V.unghost(); return {'FINISHED'}
class ASM_OT_hide(bpy.types.Operator):
    bl_idname = "asm.hide"; bl_label = "Погасить выбранные"
    def execute(self, ctx): n = V.hide("selected"); _msg(ctx, "Погашено: %d (вернуть: «Показать всё»)" % n); return {'FINISHED'}
class ASM_OT_isolate(bpy.types.Operator):
    bl_idname = "asm.isolate"; bl_label = "Оставить только выбранные"
    def execute(self, ctx): n = V.isolate("selected"); _msg(ctx, "Погашено остальных: %d" % n); return {'FINISHED'}
class ASM_OT_showall(bpy.types.Operator):
    bl_idname = "asm.showall"; bl_label = "Показать всё (вернуть вид)"
    def execute(self, ctx):
        _state["sec_on"] = False; V.restore_view(); P.clear_highlight(); _colors_off()
        for w, a, sp in _views(): sp.shading.show_xray = False
        return {'FINISHED'}
class ASM_OT_section_on(bpy.types.Operator):
    bl_idname = "asm.section_on"; bl_label = "Разрез: включить"
    def execute(self, ctx):
        _state["sec_on"] = True; _state["sec_sel"] = [o.name for o in ctx.selected_objects if o.type == 'MESH'] or None; _apply_section(ctx); return {'FINISHED'}
class ASM_OT_section_off(bpy.types.Operator):
    bl_idname = "asm.section_off"; bl_label = "Разрез: выключить"
    def execute(self, ctx): _state["sec_on"] = False; V.section_clear(); return {'FINISHED'}
class ASM_OT_xray(bpy.types.Operator):
    bl_idname = "asm.xray"; bl_label = "Рентген (общий) вкл/выкл"
    def execute(self, ctx):
        on = not ctx.scene.display.shading.show_xray; V.xray(on, 0.35); return {'FINISHED'}

class ASM_PT_panel(bpy.types.Panel):
    bl_label = "Сборка (gec-assembly)"; bl_idname = "ASM_PT_panel"; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = "Сборка"
    def draw(self, ctx):
        L = self.layout; p = ctx.scene.asm
        L.prop(p, "profile"); L.operator("asm.init")
        b = L.box(); b.label(text="Проверка движения"); b.operator("asm.check"); b.operator("asm.static"); b.operator("asm.clear")
        for i, (a, c, d, n) in enumerate(_state["found"][:25]): b.operator("asm.show_pair", text="%.1f мм  %s × %s" % (d, a, c)).index = i
        m = L.box(); m.label(text="Движение мышью: удерживайте Q в 3D-виде"); m.prop(p, "drag_start"); m.prop(p, "drag_mode"); m.prop(p, "drag_tilt")
        r = m.row(); r.operator("asm.drag", text="Тянуть левой кнопкой"); r.operator("asm.zero")
        r = b.row(); r.prop(p, "joint", text=""); r.operator("asm.sweep", text="Свободный ход оси")
        b = L.box(); b.label(text="Анализ"); b.operator("asm.reach"); r = b.row(); r.prop(p, "payload"); b.operator("asm.loads")
        b = L.box(); b.label(text="Сопряжения"); r = b.row(); o = r.operator("asm.pick", text="Плоскость A"); o.slot = "A"; o = r.operator("asm.pick", text="Плоскость B"); o.slot = "B"
        r = b.row(); o = r.operator("asm.pick_axis", text="Ось A"); o.slot = "A"; o = r.operator("asm.pick_axis", text="Ось B"); o.slot = "B"
        b.prop(p, "fit"); r = b.row()
        for t, nm in (("plane_distance", "Зазор"), ("plane_coincident", "Совпад."), ("parallel", "Паралл."), ("axis_concentric", "Соосно")): r.operator("asm.add_mate", text=nm).mtype = t
        b.operator("asm.solve"); b.operator("asm.clear_mates")
        for i, m in enumerate(_state["mates"][:12]): b.label(text="%d. %s" % (i + 1, m.get("name", m["type"])))
        b = L.box(); b.label(text="Вид: прозрачность, скрытие, разрез")
        b.prop(p, "ghost_alpha"); r = b.row(); r.operator("asm.ghost"); r.operator("asm.unghost")
        r = b.row(); r.operator("asm.hide"); r.operator("asm.isolate"); b.operator("asm.showall"); b.operator("asm.xray")
        b.prop(p, "sec_axis"); b.prop(p, "sec_offset"); b.prop(p, "sec_keep"); r = b.row(); r.operator("asm.section_on"); r.operator("asm.section_off")
        b = L.box(); b.label(text="Взрыв-схема"); b.prop(p, "explode"); r = b.row(); r.operator("asm.explode"); r.operator("asm.implode")
        if p.report:
            col = L.column(align=True)
            for chunk in [p.report[i:i + 42] for i in range(0, len(p.report), 42)][:12]: col.label(text=chunk)

CLASSES = [AsmProps, ASM_OT_init, ASM_OT_check, ASM_OT_static, ASM_OT_show_pair, ASM_OT_clear, ASM_OT_drag, ASM_OT_zero, ASM_OT_sweep, ASM_OT_reach, ASM_OT_loads, ASM_OT_explode, ASM_OT_implode,
           ASM_OT_pick, ASM_OT_pick_axis, ASM_OT_add_mate, ASM_OT_solve, ASM_OT_clear_mates,
           ASM_OT_ghost, ASM_OT_unghost, ASM_OT_hide, ASM_OT_isolate, ASM_OT_showall, ASM_OT_section_on, ASM_OT_section_off, ASM_OT_xray, ASM_PT_panel]
def register():
    for c in CLASSES:
        try: bpy.utils.unregister_class(c)
        except Exception: pass
    for c in CLASSES: bpy.utils.register_class(c)
    bpy.types.Scene.asm = bpy.props.PointerProperty(type=AsmProps)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:   # в фоновом режиме конфигурации клавиш может не быть
        km = kc.keymaps.new(name="3D View", space_type='VIEW_3D'); kmi = km.keymap_items.new("asm.drag", 'Q', 'PRESS'); kmi.properties.by_key = True; _state["keys"].append((km, kmi))
def unregister():
    for km, kmi in _state["keys"]:
        try: km.keymap_items.remove(kmi)
        except Exception: pass
    _state["keys"] = []
    for c in reversed(CLASSES):
        try: bpy.utils.unregister_class(c)
        except Exception: pass
    if hasattr(bpy.types.Scene, "asm"): del bpy.types.Scene.asm
