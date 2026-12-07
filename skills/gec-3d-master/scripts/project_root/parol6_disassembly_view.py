# Открывает анимацию разборки: камера в 3D-окне, цветные материалы, кадр 1 (пробел = пуск, стрелки = по кадрам).
import bpy
def setup():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                for s in a.spaces:
                    if s.type == "VIEW_3D":
                        s.shading.type = "SOLID"; s.shading.color_type = "MATERIAL"; s.shading.show_cavity = True
                        s.region_3d.view_perspective = "CAMERA"; s.overlay.show_overlays = False
    bpy.context.scene.frame_set(1)
    return None
bpy.app.timers.register(setup, first_interval=1.0)
