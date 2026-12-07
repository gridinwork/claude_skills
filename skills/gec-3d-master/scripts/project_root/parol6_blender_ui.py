# Панель управления PAROL6 для Blender: вкладка "PAROL6" в боковой панели 3D-окна (клавиша N).
import bpy, math
CTRL = "УПРАВЛЕНИЕ_суставами"
NAMES = [("J1", "J1 основание"), ("J2", "J2 плечо"), ("J3", "J3 локоть"), ("J4", "J4 предплечье"), ("J5", "J5 запястье"), ("J6", "J6 захват")]

class PAROL6_OT_zero(bpy.types.Operator):
    bl_idname = "parol6.zero"; bl_label = "Нулевая поза (все 0°)"
    def execute(self, context):
        c = bpy.data.objects.get(CTRL)
        if c:
            for k, _ in NAMES: c[k] = 0.0
            c.update_tag()
        return {"FINISHED"}

class PAROL6_OT_toggle(bpy.types.Operator):
    bl_idname = "parol6.toggle"; bl_label = "Показать или скрыть"
    key: bpy.props.StringProperty()
    def execute(self, context):
        for lc in context.view_layer.layer_collection.children:
            if lc.name.startswith(self.key):
                lc.hide_viewport = not lc.hide_viewport
        return {"FINISHED"}

class PAROL6_OT_toggle_obj(bpy.types.Operator):
    bl_idname = "parol6.toggle_obj"; bl_label = "Показать или скрыть объект"
    key: bpy.props.StringProperty()
    def execute(self, context):
        for o in bpy.data.objects:
            if o.name.startswith(self.key):
                o.hide_set(not o.hide_get())
        return {"FINISHED"}

class PAROL6_PT_panel(bpy.types.Panel):
    bl_label = "Суставы манипулятора"; bl_idname = "PAROL6_PT_panel"
    bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "PAROL6"
    def draw(self, context):
        l = self.layout
        c = bpy.data.objects.get(CTRL)
        if c is None:
            l.label(text="Нет объекта управления"); return
        col = l.column(align=True)
        for k, txt in NAMES:
            col.prop(c, '["%s"]' % k, text=txt, slider=True)
        l.operator("parol6.zero", icon="LOOP_BACK")
        if "J0" in c.keys():
            l.separator()
            l.label(text="Рельсовая ось J0:")
            l.prop(c, '["J0"]', text="Ход по рельсу, мм", slider=True)
        if "Захват_раскрытие" in c.keys():
            l.separator()
            l.label(text="Захват (серво MG90):")
            l.prop(c, '["Захват_раскрытие"]', text="Раскрытие, % (0 закрыт)", slider=True)
            if "Прогиб_пальца" in c.keys():
                l.prop(c, '["Прогиб_пальца"]', text="Прогиб пальца на пружине, мм", slider=True)
            for key, txt in [("Поле_зрения", "Поле зрения камеры"), ("Луч_лазера", "Луч лазера VL53L1X")]:
                op = l.operator("parol6.toggle_obj", text=txt); op.key = key
        l.separator()
        l.label(text="Показать или скрыть:")
        for key, txt in [("Каркас", "Проволочный каркас URDF"), ("Метки", "Метки отверстий"), ("Детали_STL (не", "Неразмещённые детали"), ("Оборудование", "Моторы, редукторы, крепёж"), ("Концевой узел", "Концевой узел: захват, камера, лазер"), ("Рельсовая ось", "Рельсовая ось J0")]:
            op = l.operator("parol6.toggle", text=txt); op.key = key
        l.separator()
        l.label(text="Анимация: клавиша Пробел или кнопка Play")

classes = (PAROL6_OT_zero, PAROL6_OT_toggle, PAROL6_OT_toggle_obj, PAROL6_PT_panel)
def register():
    for c in classes:
        try: bpy.utils.register_class(c)
        except Exception: pass
register()
