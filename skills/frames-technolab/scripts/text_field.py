"""Рабочее поле для текста на нижней полосе рамки 2: расчёт по реальной геометрии (out5) -> JSON, PNG, MD."""
import warnings; warnings.filterwarnings("ignore")
import trimesh, numpy as np, os, json
from shapely.geometry import Polygon, box, Point, LineString
from shapely.ops import unary_union
from analyze import holes_at
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Circle, Rectangle
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
O = os.path.join(root, "out5")
names = {"up_left": "1 — левая накладка (нижняя полоса)", "up_center_down": "2 — центральная нижняя пластина", "up_right": "3 — правая накладка (нижняя полоса)"}
M = {n: trimesh.load(os.path.join(O, n + ".stl")) for n in names}
def solid(m, z):
    sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); p2, T = sec.to_planar(); out = []
    for poly in p2.polygons_full:
        sh = lambda c: trimesh.transform_points(np.c_[np.array(c), np.zeros(len(c))], T)[:, :2]
        out.append(Polygon(sh(poly.exterior.coords), [sh(r.coords) for r in poly.interiors]).buffer(0))
    return unary_union(out)
ZT = 11.45                      # верхняя поверхность накладок (z=11.5)
STRIP = (-296.0, -274.0)        # нижняя полоса: y
BOT_M, TOP_M = 0.5, 0.5         # отступы снизу и сверху
HOLE_M = 2.0                    # отступ от отверстий (от края фаски)
SEAM_M = 1.0                    # отступ от стыка между деталями (принято по умолчанию)
R_CSK = 2.595                   # радиус фаски на верхней поверхности (d5.19)
strip_box = box(-600, STRIP[0], 100, STRIP[1])
parts = {}
for n in names:
    s = solid(M[n], ZT).intersection(strip_box)
    g = max(s.geoms, key=lambda q: q.area) if hasattr(s, "geoms") else s
    parts[n] = g
    print(n, "верхняя поверхность в полосе: x [%.3f, %.3f] y [%.3f, %.3f]" % (g.bounds[0], g.bounds[2], g.bounds[1], g.bounds[3]))
# отверстия полосы (центры по верхнему сечению d3.19 при z=10.0)
holes = []
for n in names:
    for x, y, c in holes_at(M[n], 10.0, 60):
        if 3.0 <= c <= 3.4 and STRIP[0] <= y <= STRIP[1]: holes.append((round(float(x), 2), round(float(y), 2), n))
holes.sort()
print("отверстия в полосе:", holes)
left_end, right_end = holes[0], holes[-1]
x0 = left_end[0] + R_CSK + HOLE_M; x1 = right_end[0] - R_CSK - HOLE_M
y0 = STRIP[0] + BOT_M; y1 = STRIP[1] - TOP_M
field = box(x0, y0, x1, y1)
# стыки на верхней поверхности: промежутки между деталями
order = ["up_left", "up_center_down", "up_right"]
seams = []
for a, b in zip(order, order[1:]):
    xa = parts[a].bounds[2]; xb = parts[b].bounds[0]; seams.append((round(xa, 3), round(xb, 3)))
print("стыки (края щели на верхней поверхности):", seams)
# запретные зоны
keep = [dict(type="hole", x=x, y=y, r=round(R_CSK + HOLE_M, 3)) for x, y, n in holes]
keep += [dict(type="seam", x0=round(a - SEAM_M, 3), x1=round(b + SEAM_M, 3)) for a, b in seams]
def kz_poly():
    zs = []
    for k in keep:
        if k["type"] == "hole": zs.append(Point(k["x"], k["y"]).buffer(k["r"], 64))
        else: zs.append(box(k["x0"], STRIP[0] - 5, k["x1"], STRIP[1] + 5))
    return unary_union(zs)
KZ = kz_poly()
free = field.difference(KZ)
# свободные интервалы по x для букв на всю высоту поля (21 мм): вычитаем проекции запретных зон
blocked = []
for k in keep:
    if k["type"] == "hole": blocked.append((k["x"] - k["r"], k["x"] + k["r"]))
    else: blocked.append((k["x0"], k["x1"]))
blocked.sort(); iv = []; cur = x0
for a, b in blocked:
    if a > cur: iv.append((cur, min(a, x1)))
    cur = max(cur, b)
if cur < x1: iv.append((cur, x1))
iv = [(round(a, 3), round(b, 3)) for a, b in iv if b - a > 0.05]
def which(xc):
    for n in order:
        if parts[n].bounds[0] <= xc <= parts[n].bounds[2]: return n
    return "?"
iv_info = [dict(x0=a, x1=b, width=round(b - a, 3), part=which((a + b) / 2)) for a, b in iv]
print("свободные интервалы (на всю высоту):", iv_info)
# зона над отверстиями: высота, доступная над запретным кругом
top_zone_h = round(y1 - (holes[0][1] + holes[0][2 - 2 + 1] * 0 + (R_CSK + HOLE_M)), 3) if False else round(y1 - (holes[0][1] + R_CSK + HOLE_M), 3)
data = dict(system="координаты сборки (мм); печатные STL — те же XY, z сдвинут к столу (верх накладок z=2.5)", strip_y=list(STRIP), field=dict(x0=round(x0, 3), x1=round(x1, 3), y0=round(y0, 3), y1=round(y1, 3), width=round(x1 - x0, 3), height=round(y1 - y0, 3)),
            margins=dict(bottom=BOT_M, top=TOP_M, from_end_holes=HOLE_M, from_other_holes=HOLE_M, from_seams=SEAM_M, countersink_radius=R_CSK),
            holes=[dict(x=x, y=y, part=n) for x, y, n in holes], seams=[dict(x_left_part_end=a, x_right_part_start=b) for a, b in seams],
            parts={n: dict(x0=round(parts[n].bounds[0], 3), x1=round(parts[n].bounds[2], 3)) for n in names}, keep_out=keep, free_intervals_full_height=iv_info, height_above_hole_keepout=top_zone_h)
json.dump(data, open(os.path.join(root, "text_field.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# превью
fig, ax = plt.subplots(figsize=(26, 5))
for n, col in zip(order, ("#3050c0", "#e07040", "#c0b060")):
    g = parts[n]; ax.add_patch(MP(np.array(g.exterior.coords), closed=True, fc=col, ec="k", lw=0.6, alpha=0.45))
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec="green", lw=1.6))
for k in keep:
    if k["type"] == "hole": ax.add_patch(Circle((k["x"], k["y"]), k["r"], fc="red", ec="red", alpha=0.25)); ax.plot(k["x"], k["y"], "r+")
    else: ax.add_patch(Rectangle((k["x0"], STRIP[0]), k["x1"] - k["x0"], STRIP[1] - STRIP[0], fc="red", alpha=0.25, ec="none"))
for a, b in iv: ax.add_patch(Rectangle((a, y0 - 1.2), b - a, 0.6, fc="green", ec="none"))
ax.set_xlim(-545, -5); ax.set_ylim(-299, -271); ax.set_aspect("equal"); ax.grid(True, lw=0.25)
ax.set_title("Рабочее поле для текста (зелёный контур), запретные зоны (красный), свободные интервалы на всю высоту (зелёные полосы)")
fig.savefig(os.path.join(root, "text_field_preview.png"), dpi=70, bbox_inches="tight")
