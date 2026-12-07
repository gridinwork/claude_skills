# Винты из набора владельца: потай 90° (резьба 6/8/10.5/15, полная = резьба+1.5) и круглая головка Ø6x2 (12/20/25/35), гайка M3 (5.5 под ключ, 2.4)
import trimesh, numpy as np
D = "G:/GEC/PAROL/3D/CAD/STL/hardware/"
def rev(pts): return trimesh.creation.revolve(np.array(pts, dtype=float), sections=40)
for T in (6, 8, 10.5, 15):
    tot = T + 1.5
    m = rev([(0, 0), (3.0, 0), (1.5, -1.5), (1.5, -tot), (0, -tot)])   # (радиус, z): головка-конус от z=0 вниз, стержень Ø3
    n = ("%g" % T).replace(".5", "")
    m.export(D + "screw_M3x%s_csk.stl" % n); print("csk", n, m.bounds.round(2).tolist(), m.is_watertight)
for L in (12, 20, 25, 35):
    m = rev([(0, 2), (3.0, 2), (3.0, 0), (1.5, 0), (1.5, -L), (0, -L)])
    m.export(D + "screw_M3x%d_rnd.stl" % L); print("rnd", L, m.is_watertight)
nut = trimesh.creation.cylinder(radius=5.5 / np.sqrt(3), height=2.4, sections=6); nut.apply_translation([0, 0, -1.2])
nut.export(D + "nut_M3_hex.stl"); print("nut ok")
