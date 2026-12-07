# Библиотека винтов DIN 912 (цилиндрическая головка, шестигранный шлиц): STL и STEP. Низ головки на z=0, головка вверх, стержень вниз.
import os, math, cadquery as cq
BASE = "G:/GEC/PAROL/3D/CAD"
STLD = BASE + "/STL/hardware"; STEPD = BASE + "/models_STEP"
HEAD = {"M2": (3.8, 2.0, 1.5), "M3": (5.5, 3.0, 2.5), "M4": (7.0, 4.0, 3.0), "M5": (8.5, 5.0, 4.0)}
D = {"M2": 2.0, "M3": 3.0, "M4": 4.0, "M5": 5.0}
LENS = {"M2": [4, 5, 6, 8, 10, 12], "M3": [6, 8, 10, 12, 14, 16, 20, 25, 30, 35, 40], "M4": [8, 10, 12, 14, 16, 20, 25, 30, 35, 40, 50], "M5": [12, 16, 20, 25]}
def screw(t, L):
    hd, hk, hs = HEAD[t]
    h = cq.Workplane("XY").circle(hd / 2).extrude(hk)
    sh = cq.Workplane("XY").workplane(offset=-L).circle(D[t] / 2).extrude(L)
    s = h.union(sh)
    return s.cut(cq.Workplane("XY").workplane(offset=hk - 1.5).polygon(6, hs / math.cos(math.radians(30))).extrude(1.5))
def grub(t, L):
    return cq.Workplane("XY").workplane(offset=-L).circle(D[t] / 2).extrude(L)
n = 0
for t, ls in LENS.items():
    for L in ls:
        nm = f"screw_{t}x{L}"
        if os.path.exists(f"{STLD}/{nm}.stl"): continue
        s = screw(t, L)
        cq.exporters.export(s, f"{STLD}/{nm}.stl", tolerance=0.05, angularTolerance=0.1)
        cq.exporters.export(s, f"{STEPD}/{nm}.step"); n += 1
for t, L in (("M3", 4), ("M4", 6)):
    nm = f"grub_{t}x{L}"
    s = grub(t, L)
    cq.exporters.export(s, f"{STLD}/{nm}.stl", tolerance=0.05, angularTolerance=0.1); cq.exporters.export(s, f"{STEPD}/{nm}.step"); n += 1
print("generated", n)
