"""blender -b -P blender_scene.py [-- render]   builds BLENDER/<SLUG>.blend: the assembled car flies apart stage by stage and comes back."""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "BLENDER")
HOLD0, STEP, FLY, HOLD1 = 36, 7, 22, 72          # frames: start pause, between stages, one flight, pause when apart
man = json.load(open(os.path.join(OUT, "manifest.json"), encoding="utf8"))
n = len(man["stages"])
APART = HOLD0 + STEP * (n - 1) + FLY             # everything is apart
BACK0 = APART + HOLD1
END = BACK0 + STEP * (n - 1) + FLY + HOLD0


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def material(col, glass):
    key = "M_%02x%02x%02x_%d" % (int(col[0] * 255), int(col[1] * 255), int(col[2] * 255), glass)
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    linear = [min(1.0, c ** 1.6 + 0.04) for c in col]
    b.inputs["Base Color"].default_value = (*linear, 1)
    b.inputs["Roughness"].default_value = 0.42
    m.diffuse_color = (*linear, 0.45 if glass else 1.0)
    if glass:
        b.inputs["Alpha"].default_value = 0.45
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    return m


def key_loc(o, frame, v):
    o.location = v
    o.keyframe_insert("location", frame=frame)


def main():
    clear()
    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = "MILLIMETERS"
    sc.frame_start, sc.frame_end = 1, END
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.fps = 24
    cols = {}
    for e in man["items"]:
        bpy.ops.wm.stl_import(filepath=os.path.join(OUT, "meshes", e["file"]))
        o = bpy.context.selected_objects[0]
        o.name = e["name"]
        o.data.materials.clear()
        o.data.materials.append(material(e["color"], e["glass"]))
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        cname = e["group"]
        c = cols.get(cname)
        if c is None:
            c = bpy.data.collections.new(cname)
            sc.collection.children.link(c)
            cols[cname] = c
        for parent in o.users_collection:
            parent.objects.unlink(o)
        c.objects.link(o)
        if e["stage"] >= 0:
            s = e["stage"]
            t0 = HOLD0 + STEP * s
            b0 = BACK0 + STEP * (n - 1 - s)
            key_loc(o, 1, (0, 0, 0))
            key_loc(o, t0, (0, 0, 0))
            key_loc(o, t0 + FLY, e["flight"])
            key_loc(o, b0, e["flight"])
            key_loc(o, b0 + FLY, (0, 0, 0))
    # floor, light, camera
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(man["center"][0], man["center"][1], man["center"][2] - man["size"] * 0.5))
    fl = bpy.context.object
    fl.name = "FLOOR"
    fm = bpy.data.materials.new("floor")
    fm.diffuse_color = (0.85, 0.87, 0.90, 1)
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.65, 0.70, 1)
    fl.data.materials.append(fm)
    bpy.ops.object.light_add(type="SUN", location=(300, -300, 800), rotation=(math.radians(40), math.radians(10), math.radians(30)))
    bpy.context.object.data.energy = 3.0
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.88, 0.93, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    bpy.ops.object.empty_add(location=tuple(man["center"]))
    pivot = bpy.context.object
    pivot.name = "CAM_PIVOT"
    bpy.ops.object.camera_add(location=(0, 0, 0))
    cam = bpy.context.object
    cam.parent = pivot
    k = man["size"] / 266.0
    cam.location = (620 * k, -780 * k, 430 * k)
    d = Vector((0, 0, 0)) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 50
    cam.data.clip_start, cam.data.clip_end = 5, 20000
    sc.camera = cam
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert("rotation_euler", frame=1)
    pivot.rotation_euler = (0, 0, math.radians(360))
    pivot.keyframe_insert("rotation_euler", frame=END)
    for fc in pivot.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    # viewport: colours of the materials, through the camera
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces[0]
                sp.shading.type = "SOLID"
                sp.shading.color_type = "MATERIAL"
                sp.shading.show_shadows = True
                sp.shading.show_cavity = True
                sp.clip_start, sp.clip_end = 5, 20000
                sp.overlay.show_relationship_lines = False
                sp.overlay.show_extras = False
                sp.overlay.show_floor = False
                sp.overlay.show_axis_x = sp.overlay.show_axis_y = False
                sp.region_3d.view_perspective = "CAMERA"
    sc.frame_set(1)
    # video settings
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_shadows = True
    sc.display.shading.shadow_intensity = 0.18
    sc.display.shading.show_cavity = True
    sc.display.render_aa = "8"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.image_settings.file_format = "FFMPEG"
    sc.render.ffmpeg.format = "MPEG4"
    sc.render.ffmpeg.codec = "H264"
    sc.render.ffmpeg.constant_rate_factor = "HIGH"
    sc.render.filepath = os.path.join(OUT, man["slug"] + "_разборка.mp4")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, man["slug"] + ".blend"))
    print("SAVED frames", END, "apart at", APART)
    if "render" in sys.argv:
        bpy.ops.render.render(animation=True)
        print("RENDERED")


main()

