import sys; sys.path.insert(0, "G:/GEC/PAROL/3D/tools/assembly_skill")
import bpy, asm_ui
try: asm_ui.unregister()
except Exception: pass
asm_ui.register()
print("PANEL_OK: вкладка «Сборка» в боковой панели (клавиша N)")
