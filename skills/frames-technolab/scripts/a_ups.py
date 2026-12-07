"""Шаг A (Blender): накладки — нижняя полоса 18 мм, угловые отверстия 3 мм от краёв, отверстия у внутренних концов."""
import bpy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bl_common import *
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
W5 = os.path.join(root, "work5"); os.makedirs(W5, exist_ok=True)
reset()
# (имя, сдвиг в систему основания, толщина z0..z1 после сдвига, старое угловое отверстие, новые отверстия, зона нижней полосы по x)
specs = {
    "left_up":  dict(shift=(2.5, 155.0, 5.0),  z=(9.0, 11.5), old=(-537.25, -280.7), new=[(-539.0, -288.0), (-378.5, -288.0)], zone_x=(-544.0, -368.0)),
    "right_up": dict(shift=(0.5, 159.0, 9.0),  z=(9.0, 11.5), old=(-12.75, -280.7),  new=[(-11.0, -288.0), (-171.5, -288.0)], zone_x=(-180.0, -5.0)),
}
for n, s in specs.items():
    o = imp(os.path.join(root, "src", n + ".stl"), n); move(o, *s["shift"])
    z0, z1 = s["z"]
    boolean(o, cyl(s["old"][0], s["old"][1], 2.9, z0, z1), "UNION")                      # заделываем старое угловое отверстие
    zone = imp(os.path.join(root, "src", n + ".stl"), n + "_zone"); move(zone, *s["shift"])
    boolean(zone, box(s["zone_x"][0], s["zone_x"][1], -293.0, -263.0, z0 - 1, z1 + 1), "INTERSECT")
    move(zone, 0, 1.5, 0)                                                              # нижняя полоса: 16.5 -> 18 мм (внутрь окна)
    boolean(o, zone, "UNION")
    zone2 = imp(os.path.join(root, "src", n + ".stl"), n + "_zone2"); move(zone2, *s["shift"])
    boolean(zone2, box(s["zone_x"][0], s["zone_x"][1], -293.0, -263.0, z0 - 1, z1 + 1), "INTERSECT")
    move(zone2, 0, -4.0, 0)                                                            # нижняя полоса вниз: 18 -> 22 мм (нижний край -296)
    boolean(o, zone2, "UNION")
    for (x, y) in s["new"]: boolean(o, csk(x, y, z0, z1), "DIFFERENCE")
    export(o, os.path.join(W5, n + "_mod.stl")); print("OK", n, len(o.data.vertices))
print("DONE")
