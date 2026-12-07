"""Шаг C (Blender): основание (отверстия, лапки, залитые прорези) + центральные пластины + сборка."""
import bpy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import *
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W5 = os.path.join(root, "work5"); OUT = os.path.join(root, "out5"); os.makedirs(OUT, exist_ok=True)
reset()
L = imp(os.path.join(root, "src", "left.stl"), "base_left"); R = imp(os.path.join(root, "src", "right.stl"), "base_right")
UL = imp(os.path.join(W5, "left_up_mod.stl"), "up_left"); UR = imp(os.path.join(W5, "right_up_mod.stl"), "up_right")
RTHRU = 1.9                                                                     # все отверстия основания: сквозные d3.8
THRU = lambda x, y: cyl(x, y, RTHRU, -0.5, 9.5)
PILOT = THRU
def remove_pit(o, x, y):      boolean(o, cyl(x, y, 2.1, 2.0, 9.0), "UNION")              # лишнее отверстие d3.59 сверху (глубина 7)
def move_through(o, frm, to):
    boolean(o, cyl(frm[0], frm[1], 2.0, 0.0, 9.0), "UNION"); boolean(o, THRU(*to), "DIFFERENCE")
def move_pocket(o, frm, to):
    boolean(o, cyl(frm[0], frm[1], 1.95, 0.0, 2.0), "UNION"); boolean(o, cyl(frm[0], frm[1], 2.35, 5.5, 9.0), "UNION")
    boolean(o, THRU(*to), "DIFFERENCE")
def move_lug_hole(o, frm, to):
    boolean(o, cyl(frm[0], frm[1], 2.0, 3.0, 9.0), "UNION"); boolean(o, PILOT(*to), "DIFFERENCE")
def open_foot(o, x, y):       boolean(o, THRU(x, y), "DIFFERENCE")      # лапка под центральную нижнюю пластину: отверстие делаем сквозным
def new_lug(o, src_box, dx, hole_old, hole_new, name):
    c = duplicate(o, name); boolean(c, box(*src_box, -1.0, 10.0), "INTERSECT"); move(c, dx, 0.002, 0)
    boolean(c, cyl(hole_old[0] + dx, hole_old[1], 2.0, 0.0, 6.2), "UNION")                 # заделываем отверстие в копии лапки
    boolean(o, c, "UNION"); boolean(o, PILOT(*hole_new), "DIFFERENCE")
# ---- прорези решётки (залитые)
for k in ("L1", "L2"): boolean(L, imp(os.path.join(W5, "slot_%s.stl" % k), "s" + k), "DIFFERENCE")
# ---- левая половина
remove_pit(L, -537.5, -280.75)
move_through(L, (-537.5, -168.35), (-535.5, -170.5))
move_pocket(L, (-387.0, -166.0), (-388.0, -166.1))
move_pocket(L, (-372.0, -166.0), (-372.0, -166.0))
move_lug_hole(L, (-537.0, -295.7), (-539.0, -288.0))
new_lug(L, (-360.0, -338.0, -301.0, -283.5), -27.5, (-350.0, -287.7), (-378.5, -288.0), "lugL")
open_foot(L, -350.0, -287.7)
# ---- правая половина
remove_pit(R, -12.5, -280.75)
move_through(R, (-12.5, -168.25), (-14.5, -170.5))
move_pocket(R, (-163.0, -166.0), (-162.0, -166.1))
move_pocket(R, (-178.0, -166.0), (-178.0, -166.0))
move_lug_hole(R, (-13.0, -295.7), (-11.0, -288.0))
new_lug(R, (-210.0, -190.0, -301.0, -283.5), 27.5, (-200.0, -287.7), (-171.5, -288.0), "lugR")
open_foot(R, -200.0, -287.7)
# ---- срезаем торчащие лапки заподлицо с новым нижним краем накладок (y = -296)
for o in (L, R): boolean(o, box(-560.0, 0.0, -320.0, -296.0, -1.0, 10.0), "DIFFERENCE")
# ---- центральные пластины (по профилю стыка накладок, зазор 0.2)
CU = imp(os.path.join(W5, "gap_up.stl"), "up_center_up"); CD = imp(os.path.join(W5, "gap_down.stl"), "up_center_down")
for (x, y) in ((-372.0, -166.0), (-178.0, -166.0)): boolean(CU, csk(x, y, 9.0, 11.5), "DIFFERENCE")
for (x, y) in ((-350.0, -287.7), (-200.0, -287.7)): boolean(CD, csk(x, y, 9.0, 11.5), "DIFFERENCE")
objs = {"base_left": L, "base_right": R, "up_left": UL, "up_center_up": CU, "up_center_down": CD, "up_right": UR}
cols = {"base_left": (.35, .5, .8), "base_right": (.9, .55, .25), "up_left": (.15, .2, .55), "up_right": (.7, .65, .35), "up_center_up": (.85, .35, .55), "up_center_down": (.85, .45, .2)}
for n, o in objs.items(): color(o, cols[n]); export(o, os.path.join(OUT, n + ".stl"))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Frame2_v2_assembly.blend"))
sc = setup_render()
shot(sc, os.path.join(OUT, "1_top_all.png"), (-275, -227, 500), scale=560, res=(2400, 800))
for name, (x, y) in {"2_left_end_bottom": (-520, -280), "3_left_inner_bottom": (-370, -280), "4_left_top_end": (-380, -172), "5_right_inner_bottom": (-180, -280), "6_right_end_bottom": (-30, -280), "7_right_top_start": (-170, -172)}.items():
    shot(sc, os.path.join(OUT, name + ".png"), (x, y, 500), scale=70, res=(1200, 900))
shot(sc, os.path.join(OUT, "8_iso_bottom_left.png"), (-420, -400, 140), rot=(62, 0, 5), persp=True, fov=40, res=(1800, 1000))
print("DONE")
