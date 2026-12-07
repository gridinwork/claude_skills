"""Плотная расстановка деталей на столе: контуры деталей (вид сверху) ставятся на заданном расстоянии друг от друга
(по умолчанию 2 мм), детали поворачиваются вокруг Z, раскладка как можно компактнее и по центру стола.
Пишет повёрнутые/сдвинутые STL (координаты стола) и схему раскладки; дальше нарезка с arrange=False сохраняет места.
  python scripts/arrange_tight.py a.stl b.stl ... --bed 180 --gap 2 --margin 5 --out data/out/<имя>/arranged"""
import argparse
import math
import struct
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.prepared import prep


def read_stl(path: Path) -> np.ndarray:
    """Треугольники (N, 3, 3) из двоичного или текстового STL."""
    data = path.read_bytes()
    if data[:5].lower() == b"solid" and b"facet" in data[:400]:
        pts = [list(map(float, l.split()[1:4])) for l in data.decode("utf-8", "ignore").splitlines() if l.strip().startswith("vertex")]
        return np.array(pts, dtype=float).reshape(-1, 3, 3)
    n = struct.unpack_from("<I", data, 80)[0]
    rec = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)
    return rec["v"].astype(float)


def write_stl(path: Path, tris: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        f.write(b"arrange_tight".ljust(80, b" ") + struct.pack("<I", len(tris)))
        for t in tris:
            nrm = np.cross(t[1] - t[0], t[2] - t[0])
            nrm = nrm / (np.linalg.norm(nrm) or 1)
            f.write(struct.pack("<12fH", *nrm, *t.ravel(), 0))


def footprint(tris: np.ndarray) -> Polygon:
    """Контур детали сверху: объединение проекций треугольников на XY."""
    polys = [Polygon(t[:, :2]) for t in tris]
    shape = unary_union([p for p in polys if p.is_valid and p.area > 1e-6])
    return shape.buffer(0.05).buffer(-0.05).simplify(0.1)


def place(parts: list[dict], bed: float, gap: float, margin: float, step: float = 1.0, angles=range(0, 360, 15)) -> None:
    """Жадно: крупные первыми; для каждого угла — первая свободная точка снизу-слева; выбираем самую компактную раскладку."""
    placed = []
    for p in sorted(parts, key=lambda q: -q["shape"].area):
        best = None
        blocked = prep(unary_union([q["placed"] for q in placed]).buffer(gap)) if placed else None
        for ang in angles:
            rot = affinity.rotate(p["shape"], ang, origin=(0, 0))
            x0, y0, x1, y1 = rot.bounds
            w, h = x1 - x0, y1 - y0
            if w > bed - 2 * margin or h > bed - 2 * margin:
                continue
            for y in np.arange(margin, bed - margin - h + 1e-9, step):
                hit = None
                for x in np.arange(margin, bed - margin - w + 1e-9, step):
                    cand = affinity.translate(rot, x - x0, y - y0)
                    if blocked is None or not blocked.intersects(cand):
                        hit = cand
                        break
                if hit is not None:
                    allb = unary_union([q["placed"] for q in placed] + [hit]).bounds
                    score = (max(allb[2] - allb[0], allb[3] - allb[1]), (allb[2] - allb[0]) * (allb[3] - allb[1]))
                    if best is None or score < best[0]:
                        best = (score, ang, hit, x - x0, y - y0)
                    break
        if best is None:
            raise SystemExit(f"{p['name']}: не помещается на стол {bed} мм")
        _, p["angle"], p["placed"], p["dx"], p["dy"] = best
        placed.append(p)
    # всю раскладку — в центр стола
    x0, y0, x1, y1 = unary_union([q["placed"] for q in placed]).bounds
    cx, cy = bed / 2 - (x0 + x1) / 2, bed / 2 - (y0 + y1) / 2
    for q in placed:
        q["dx"] += cx
        q["dy"] += cy
        q["placed"] = affinity.translate(q["placed"], cx, cy)


def scheme(parts: list[dict], bed: float, gap: float, png: Path) -> None:
    from PIL import Image, ImageDraw
    k = 4
    img = Image.new("RGB", (int(bed * k), int(bed * k)), (40, 42, 46))
    d = ImageDraw.Draw(img)
    try:  # шрифт с кириллицей (встроенный PIL рисует вместо букв квадраты)
        from PIL import ImageFont
        d.font = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        pass
    for q in parts:
        for g in getattr(q["placed"], "geoms", [q["placed"]]):
            d.polygon([(x * k, (bed - y) * k) for x, y in g.exterior.coords], fill=(220, 120, 40), outline=(255, 255, 255))
        c = q["placed"].centroid
        d.text((c.x * k - 20, (bed - c.y) * k), q["name"][:14], fill=(0, 0, 0))
    d.text((8, 8), f"стол {bed:.0f} мм, зазор {gap} мм", fill=(255, 255, 255))
    img.save(png)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stl", nargs="+", type=Path)
    ap.add_argument("--bed", type=float, default=180)
    ap.add_argument("--gap", type=float, default=2.0, help="зазор между контурами деталей, мм")
    ap.add_argument("--margin", type=float, default=12.0, help="отступ от края стола, мм (у края стол холоднее, а A1 mini 29.10 срывал детали у левого края)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    parts = []
    for f in a.stl:
        t = read_stl(f)
        t = t - [0, 0, t[:, :, 2].min()]                      # на стол
        c = t[:, :, :2].reshape(-1, 2).mean(axis=0)
        t = t - [c[0], c[1], 0]                               # центр контура в 0 — поворот вокруг него
        parts.append({"name": f.stem, "tris": t, "shape": footprint(t)})
    place(parts, a.bed, a.gap, a.margin)
    for q in parts:
        r = math.radians(q["angle"])
        rotm = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
        write_stl(a.out / f"{q['name']}.stl", q["tris"] @ rotm.T + [q["dx"], q["dy"], 0])
        b = q["placed"].bounds
        print(f"{q['name']}: поворот {q['angle']}°, X {b[0]:.1f}–{b[2]:.1f}, Y {b[1]:.1f}–{b[3]:.1f} мм")
    allb = unary_union([q["placed"] for q in parts]).bounds
    min_gap = min((p["placed"].distance(q["placed"]) for i, p in enumerate(parts) for q in parts[i + 1:]), default=0)
    print(f"занято {allb[2] - allb[0]:.1f} × {allb[3] - allb[1]:.1f} мм, наименьший зазор {min_gap:.2f} мм")
    scheme(parts, a.bed, a.gap, a.out / "scheme.png")
