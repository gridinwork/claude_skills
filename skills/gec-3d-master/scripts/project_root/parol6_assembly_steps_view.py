# Открывает пошаговую сборку: вид из камеры, цвета объектов, кадр 1 (пробел = пуск, стрелки = по кадрам, маркеры на шкале = шаги).
import bpy
def setup():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                for s in a.spaces:
                    if s.type == "VIEW_3D":
                        s.shading.type = "SOLID"; s.shading.light = "STUDIO"; s.shading.color_type = "OBJECT"; s.shading.show_cavity = False
                        s.region_3d.view_perspective = "CAMERA"; s.overlay.show_overlays = False
    bpy.context.scene.frame_set(1)
    return None
bpy.app.timers.register(setup, first_interval=1.0)
