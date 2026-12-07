import bpy, os, sys
sys.path.insert(0, r'G:/GEC/PAROL/3D')
import parol6_blender_ui

def prefs():
    p = bpy.context.preferences
    try:
        p.view.show_splash = False
        p.view.language = "ru_RU"
        p.view.use_translate_interface = True
        p.view.use_translate_tooltips = True
        p.view.use_translate_new_dataname = False
        p.inputs.use_mouse_emulate_3_button = False
        bpy.ops.wm.save_userpref()
    except Exception as e:
        print("prefs", e)

def setup():
    prefs()
    sc = bpy.context.scene
    # показать только собранное изделие в кадре
    robot = []
    for o in bpy.data.objects:
        if (o.type == "MESH" and not o.name.startswith(("URDF_", "hole_"))) or o.name.startswith(("Траектория","Круг")):
            cols = [c.name for c in o.users_collection]
            if any("не размещены" in c for c in cols):
                continue
            robot.append(o)
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.name.startswith(('Каркас','Метки','Детали_STL (не')):
            lc.hide_viewport = True
    for area in bpy.context.screen.areas:
        if area.type != "VIEW_3D":
            continue
        sp = area.spaces.active
        sp.shading.type = "SOLID"
        sp.shading.light = "STUDIO"
        sp.shading.color_type = "MATERIAL"
        sp.shading.show_cavity = False
        sp.clip_start = 1.0
        sp.clip_end = 20000.0
        sp.overlay.show_floor = True
        sp.show_region_ui = True
        region = [r for r in area.regions if r.type == "WINDOW"][0]
        bpy.ops.object.select_all(action="DESELECT")
        for o in robot:
            o.select_set(True)
        with bpy.context.temp_override(area=area, region=region):
            bpy.ops.view3d.view_selected()
            # изометрический вид спереди-сбоку
            r3d = area.spaces.active.region_3d
            from mathutils import Euler
            import math
            r3d.view_perspective = "PERSP"
            r3d.view_rotation = Euler((math.radians(65), 0, math.radians(35)), "XYZ").to_quaternion()
            bpy.ops.view3d.view_selected()
        bpy.ops.object.select_all(action="DESELECT")
    return None

bpy.app.timers.register(setup, first_interval=2.0)
