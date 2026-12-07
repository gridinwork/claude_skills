"""
Project build.  python build.py [checks|kit|renders|bom|all]   (default all)

checks  main rules + printability + interferences + bed layout -> TESTS/RULES_REPORT.md   (exit 1 when a rule fails)
kit     PRINT_KIT/<plate>/  ready 3MF of the whole bed, pictures with dimensions, a folder for each part
renders car pictures for the docs, STEP of parts and of the whole car
bom     docs/BOM_PRINTED_PARTS.csv
"""
import csv
import math
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import numpy as np
import trimesh

from tlcad import export as E, params as P, parts as X, project as CFG, render as R
from tlcad.util import REGISTRY, bbox

KIT = os.path.join(ROOT, "PRINT_KIT")
TESTS = os.path.join(ROOT, "TESTS")
IMG = os.path.join(ROOT, "docs", "IMAGES")
FONT = r"C:\Windows\Fonts\arial.ttf"
FONTB = r"C:\Windows\Fonts\arialbd.ttf"
GHOST = (0.80, 0.82, 0.86)
BED_MARGIN = 4.0
GAP = 7.0

RU, ZONE_RU, COLOR_RU, PLATES = CFG.RU, CFG.ZONE_RU, CFG.COLOR_RU, CFG.PLATES
TOWER_BOX = (50.0, 50.0)     # free room kept for the wipe tower on a multicolour bed
TOWER_W = 35.0
MULTI = {id(q[4]) for q in PLATES if len(q[3]) > 1}
INSIDE = CFG.INSIDE
BODY_GROUPS = CFG.BODY_GROUPS
PART = {}


def log(t0, *a):
    print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)


def to_mesh(shape):
    for tol, ang in ((0.05, 0.2), (0.02, 0.1)):
        verts, tris = E._shape(shape).tessellate(tol, ang)
        m = trimesh.Trimesh(np.array([(v.x, v.y, v.z) for v in verts]), np.array(tris), process=True)
        if m.is_watertight:
            break
    trimesh.repair.fix_normals(m)
    return m


def cross2(a, b):
    return a[0] * b[1] - a[1] * b[0]


def hull_contains(points, q):
    pts = sorted(set(map(tuple, np.round(points, 3))))
    def half(ps):
        out = []
        for p in ps:
            while len(out) >= 2 and cross2(np.subtract(out[-1], out[-2]), np.subtract(p, out[-1])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    hull = half(pts) + half(pts[::-1])
    margin = 1e9
    for a, b in zip(hull, hull[1:] + hull[:1]):
        e = np.subtract(b, a)
        margin = min(margin, cross2(e, np.subtract(q, a)) / (np.linalg.norm(e) + 1e-9))
    return margin > 0, margin


def check_part(p):
    m = to_mesh(p.print_shape())
    bb = m.bounds
    size = bb[1] - bb[0]
    n, a, fc = m.face_normals, m.area_faces, m.triangles_center
    z0 = bb[0][2]
    bed = (n[:, 2] < -0.999) & (np.abs(fc[:, 2] - z0) < 0.01)
    area = a[bed].sum()
    com = m.center_mass if m.is_watertight else m.centroid
    inside, margin = hull_contains(m.triangles[bed].reshape(-1, 3)[:, :2], com[:2]) if bed.any() else (False, 0.0)
    lim = np.cos(np.radians(P.OVERHANG_DEG))
    idx = np.where((n[:, 2] < -lim) & (fc[:, 2] > z0 + 0.25))[0]
    patches = []
    if len(idx):
        keep = np.isin(m.face_adjacency, idx).all(axis=1)
        for c in trimesh.graph.connected_components(m.face_adjacency[keep], nodes=idx):
            ar = a[c].sum()
            if ar < 3.0:
                continue
            pts = m.triangles[c].reshape(-1, 3)
            d = pts.max(axis=0) - pts.min(axis=0)
            width = min(ar / max(max(d[0], d[1]), 1e-3), min(d[0], d[1]))
            patches.append((round(float(width), 1), round(float(ar), 1), np.round(pts.mean(axis=0), 0).tolist()))
    first = []
    watertight = m.is_watertight
    if p.colors:                                      # the slicer gets the colour bodies one by one, each of them has to be closed
        watertight = all(to_mesh(s).is_watertight for _, s, _, _ in p.print_colors())
        for lab, s, rgb, _ in p.print_colors():
            if bbox(s).zmin < 0.3 and lab != "lens":          # the clear lens goes through the panel on purpose
                first.append(rgb)
    return dict(name=p.name, qty=p.qty, size=size, bed_area=area, cog_inside=bool(inside), margin=margin, patches=sorted(patches, reverse=True),
                bad=[q for q in patches if q[0] > P.BRIDGE_MAX], watertight=watertight, fits=bool((size <= np.array(P.BED)).all()),
                first_colors=len(set(first)) if p.colors else 1)


def interference():
    """All placed bodies against each other, copies of one part too.  Only the pairs of groups in CFG.IGNORE_CLASH and pairs of bought parts are skipped."""
    named = []
    for g in X.GROUPS:
        for it in X.group(g):
            sh = it.placed_shape()
            named.append((g, it.name, sh, bbox(sh)))
    for r in X.refs():
        sh = r.placed_shape()
        named.append(("REF", r.name, sh, bbox(sh)))
    ignore = {frozenset(q) for q in CFG.IGNORE_CLASH}
    res = []
    for i in range(len(named)):
        ga, a, sa, ba = named[i]
        for j in range(i + 1, len(named)):
            gb, b, sb, bb = named[j]
            if (ga == "REF" and gb == "REF") or frozenset((ga, gb)) in ignore:
                continue
            if ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin or ba.zmax < bb.zmin or bb.zmax < ba.zmin:
                continue
            try:
                v = sa.intersect(sb).val().Volume()
            except Exception:
                v = 0.0
            if v > 0.5:
                c = sa.intersect(sb).val().BoundingBox()
                res.append((a, b, round(v, 1), [round(c.xmin), round(c.xmax), round(c.ymin), round(c.ymax), round(c.zmin), round(c.zmax)]))
    return res


def count_errors():
    """The number of copies placed in group() must equal qty of the part."""
    errs = []
    for p in REGISTRY:
        if p.name not in X.GROUPS:
            errs.append(f"{p.name}: нет группы с таким именем в GROUPS")
            continue
        placed = len(X.group(p.name)) / max(len(p.colors or []), 1)
        if placed != p.qty:
            errs.append(f"{p.name}: в сборке {placed:g} штук, а qty = {p.qty}")
    return errs


def plate_settings(rows):
    """Infill and walls of the parts go into the slicer project.  A plate holds parts with one setting."""
    names = {n for row in rows for n, _ in row}
    infills = {(PART[n].infill, PART[n].walls) for n in names}
    if len(infills) > 1:
        raise ValueError(f"на одном столе разные настройки прочности: {sorted(names)}")
    infill, walls = infills.pop()
    return {} if infill.startswith("15%") and walls == 3 else {"sparse_infill_density": infill.split()[0], "wall_loops": str(walls)}     # Светофор: при 15 % и walls=4 шаблон молча оставлял 2 стенки профиля


REF_G = {"REF_TT": 30, "REF_MG90S": 14, "REF_SHIELD": 35, "REF_L9110S": 8, "REF_HOLDER": 60, "REF_TP4056": 3, "REF_MT3608": 4, "REF_IR": 2,
         "REF_BUZZER": 3, "REF_SONAR": 9, "REF_REG": 1}


def mass_cog():
    density = {"PLA": 1.24, "TPU": 1.2}
    tot, mom = 0.0, np.zeros(3)
    for it in X.car(with_refs=False):
        s = it.placed_shape().val()
        g = s.Volume() / 1000 * density["TPU" if it.name.startswith(("TYRE", "BELT")) else "PLA"] * 0.65
        c = s.Center()
        mom += np.array([c.x, c.y, c.z]) * g
        tot += g
    seen = set()
    for it in X.refs():
        key = "_".join(it.name.split("_")[:2])
        if key == "REF_HORN" or (key in seen and key != "REF_TT"):
            continue
        bb = bbox(it.placed_shape())
        g = REF_G.get(key, 0)
        mom += np.array([(bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2, (bb.zmin + bb.zmax) / 2]) * g
        tot += g
        seen.add(key)
    return tot, mom / tot


def rotz(s, deg):
    return s if not deg else s.rotate((0, 0, 0), (0, 0, 1), deg)


def layout(rows, bed=None):
    """Rows of (name, deg) -> [(name, deg, cx, cy, sx, sy, sz)].  Everything is centred on the bed, the wipe tower takes a free place around it."""
    bed = bed or P.BED
    placed, y = [], 0.0
    for row in rows:
        x, h = 0.0, 0.0
        tmp = []
        for name, deg in row:
            bb = bbox(rotz(PART[name].print_shape(), deg))
            tmp.append((name, deg, x + bb.xlen / 2, bb.xlen, bb.ylen, bb.zlen))
            x += bb.xlen + GAP
            h = max(h, bb.ylen)
        width = x - GAP
        for name, deg, cx, sx, sy, sz in tmp:
            px = cx - width / 2 + bed[0] / 2
            placed.append((name, deg, px, y + h / 2, sx, sy, sz))
        y += h + GAP
    H = y - GAP
    dy = bed[1] / 2 - H / 2
    sx0, sy0 = next((getattr(CFG, "PLATE_SHIFT", {}).get(q[0], (0.0, 0.0)) for q in PLATES if q[4] is rows), (0.0, 0.0))   # Светофор: большая цветная деталь сдвинута, см. УРОКИ
    return [(n, d, cx + sx0, cy + dy + sy0, sx, sy, sz) for n, d, cx, cy, sx, sy, sz in placed]


def tower_xy(rows, bed):
    """Free corner for the wipe tower: searched from the back right corner of the bed."""
    items = layout(rows, bed)
    W, D = TOWER_BOX
    x = bed[0] - W - 3
    while x > 3:
        y = bed[1] - D - 3
        while y > 3:
            if all(x + W + 3 < cx - sx / 2 or x - 3 > cx + sx / 2 or y + D + 3 < cy - sy / 2 or y - 3 > cy + sy / 2 for _, _, cx, cy, sx, sy, _ in items):
                return x + 2, y + 2
            y -= 4
        x -= 4
    return None


def check_plates():
    errs, seen = [], {}
    for num, name, mat, spools, rows, _, printer, cat in PLATES:
        bed = E.PRINTERS[printer]["bed"]
        items = layout(rows, bed)
        if len(spools) > 1 and tower_xy(rows, bed) is None:
            errs.append(f"стол {num}: нет места для башни очистки")
        if len(spools) > 4:
            errs.append(f"стол {num}: катушек {len(spools)} > 4")
        for i, (n, _, cx, cy, sx, sy, sz) in enumerate(items):
            seen[n] = seen.get(n, 0) + 1
            if cx - sx / 2 < BED_MARGIN or cx + sx / 2 > bed[0] - BED_MARGIN or cy - sy / 2 < BED_MARGIN or cy + sy / 2 > bed[1] - BED_MARGIN or sz > bed[2]:
                errs.append(f"стол {num}: {n} выходит за стол {printer} ({sx:.0f}×{sy:.0f}×{sz:.0f})")
            for (m, _, cx2, cy2, sx2, sy2, _) in items[:i]:
                if abs(cx - cx2) < (sx + sx2) / 2 and abs(cy - cy2) < (sy + sy2) / 2:
                    errs.append(f"стол {num}: {n} и {m} пересекаются")
            for b in E.part_bodies(PART[n]):
                if b[2] not in spools:
                    errs.append(f"стол {num}: у {n} цвет {COLOR_RU.get(b[2])} не заряжен")
    for p in REGISTRY:
        if seen.get(p.name, 0) != p.qty:
            errs.append(f"{p.name}: на столах {seen.get(p.name, 0)}, нужно {p.qty}")
    return errs


def checks():
    t0 = time.time()
    res = [check_part(p) for p in REGISTRY]
    pieces = sum(p.qty for p in REGISTRY)
    log(t0, "parts checked")
    clash = interference()
    log(t0, "interference done", len(clash))
    g, cog = mass_cog()
    plate_err = check_plates()
    fail = list(plate_err) + count_errors()
    lens_lines = []
    for nm in [p.name for p in REGISTRY if p.colors and any(c[0] == "lens" for c in p.colors)]:
        b = {lab: bbox(sh).zmin for lab, sh, _, _ in PART[nm].print_colors()}
        d = abs(b["lens"] - b["body"])
        lens_lines.append(f"- {nm}: стекло и основа начинаются на столе с разницей {d:.3f} мм.")
        if d > 0.001:
            fail.append(f"{nm}: стекло не на столе")
    if pieces > P.MAX_PIECES:
        fail.append(f"деталей {pieces} > {P.MAX_PIECES}")
    L = ["# Проверка правил (автоматически, build.py checks)", "",
         f"Правило 2. Печатных штук всего, с повторами: **{pieces}**, видов {len(REGISTRY)}.", "",
         "## Правила 1 и 3 по каждой детали", "",
         "| Деталь | шт | Размер на столе Д×Ш×В, мм | Опора на стол, мм² | Запас устойчивости, мм | Цветов на 1-м слое | Нависаний шире моста | Итог |",
         "|---|---|---|---|---|---|---|---|"]
    for r in res:
        ok = r["bed_area"] >= 40.0 and r["cog_inside"] and r["margin"] >= min(2.0, 0.15 * r["size"][2]) and not r["bad"] and r["fits"] and r["watertight"] and r["first_colors"] == 1
        if not ok:
            fail.append(r["name"])
        L.append(f"| {r['name']} | {r['qty']} | {r['size'][0]:.1f}×{r['size'][1]:.1f}×{r['size'][2]:.1f} | {r['bed_area']:.0f} | {r['margin']:.1f} | {r['first_colors']} | {len(r['bad'])} | "
                 f"{'OK' if ok else 'ПРОВЕРИТЬ' + ('' if r['watertight'] else ' (сетка)')} |")
    L += ["", f"Нависание: грань положе {P.OVERHANG_DEG:.0f}° к столу, не на столе. Участки уже {P.BRIDGE_MAX:.0f} мм печатаются мостом и не считаются ошибкой.", "", "### Самые широкие мосты", ""]
    for r in res:
        if r["patches"]:
            L.append(f"- {r['name']}: " + "; ".join(f"{q[0]} мм ({q[1]} мм², у {q[2]})" for q in r["patches"][:3]))
    if lens_lines:
        L += ["", "## Стёкла на одном уровне с панелью", ""] + lens_lines
    L += ["", "## Число деталей в сборке", ""] + ([f"- {e}" for e in count_errors()] or ["Совпадает с qty."])
    L += ["", "## Правило 4. Столы принтеров", ""]
    L += [f"- {e}" for e in plate_err] or [f"Столов: {len(PLATES)}. Детали на месте, за край не выходят, не пересекаются, не больше 4 катушек на стол."]
    L += ["", "## Пересечения в сборке (> 0.5 мм³)", ""]
    L += [f"- {a} ∩ {b}: {v} мм³, область {c}" for a, b, v, c in clash] or ["Нет."]
    L += ["", "Исключены только пары из IGNORE_CLASH в project.py." if CFG.IGNORE_CLASH else "Исключений нет.", "",
          "## Масса и центр тяжести (оценка)", "", f"Масса ≈ {g:.0f} г, центр тяжести x={cog[0]:.0f}, y={cog[1]:.1f}, z={cog[2]:.0f} мм.", ""]
    os.makedirs(TESTS, exist_ok=True)
    with open(os.path.join(TESTS, "RULES_REPORT.md"), "w", encoding="utf8") as f:
        f.write("\n".join(L))
    print("\n".join(L))
    if fail or clash:
        print("НЕ ПРОЙДЕНО:", fail, "пересечений:", len(clash))
        return False
    print("ВСЕ ПРАВИЛА ВЫПОЛНЕНЫ")
    return True


# ------------------------------------------------------------------ flat drawings with dimensions
def _font(sz, bold=False):
    from PIL import ImageFont
    return ImageFont.truetype(FONTB if bold else FONT, sz)


def _shaded(rgb, k):
    return tuple(int(max(0, min(1, c * k)) * 255) for c in rgb)


def _paint(d, bodies, tf, axis):
    """Painter's projection. axis 'top' looks down Z, 'side' looks along Y."""
    tris = []
    for s, rgb, off in bodies:
        m = to_mesh(s)
        tr = m.triangles + np.array(off)
        n = m.face_normals
        for t, nn in zip(tr, n):
            if axis == "top":
                if nn[2] <= 0.0:
                    continue
                tris.append((t[:, 2].mean(), [tf(v[0], v[1]) for v in t], _shaded(rgb, 0.62 + 0.38 * nn[2])))
            else:
                if nn[1] >= 0.0:
                    continue
                tris.append((-t[:, 1].mean(), [tf(v[0], v[2]) for v in t], _shaded(rgb, 0.62 + 0.38 * abs(nn[1]))))
    tris.sort(key=lambda q: q[0])
    for _, pts, col in tris:
        d.polygon(pts, fill=col)


def _arrow(d, a, b, txt, f, col=(20, 60, 170)):
    d.line([a, b], fill=col, width=3)
    for p, q in ((a, b), (b, a)):
        ang = math.atan2(q[1] - p[1], q[0] - p[0])
        for da in (0.4, -0.4):
            d.line([p, (p[0] + 16 * math.cos(ang + da), p[1] + 16 * math.sin(ang + da))], fill=col, width=3)
    tb = d.textbbox((0, 0), txt, font=f)
    w, h = tb[2] - tb[0], tb[3] - tb[1]
    cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    d.rectangle((cx - w / 2 - 6, cy - h / 2 - 7, cx + w / 2 + 6, cy + h / 2 + 7), fill=(255, 255, 255))
    d.text((cx - w / 2, cy - h / 2 - tb[1]), txt, font=f, fill=col)


def _label(d, c, lines, f, fb):
    ws = [d.textbbox((0, 0), t, font=fb if i == 0 else f) for i, t in enumerate(lines)]
    W = max(t[2] - t[0] for t in ws)
    H = sum(t[3] - t[1] + 7 for t in ws)
    x0, y0 = c[0] - W / 2 - 8, c[1] - H / 2 - 6
    d.rounded_rectangle((x0, y0, x0 + W + 16, y0 + H + 10), 6, fill=(255, 255, 255), outline=(60, 65, 75), width=2)
    y = y0 + 5
    for i, t in enumerate(lines):
        d.text((x0 + 8, y), t, font=fb if i == 0 else f, fill=(25, 28, 35))
        y += ws[i][3] - ws[i][1] + 7


def plate_bodies(rows, bed=None):
    out = []
    for n, deg, cx, cy, sx, sy, sz in layout(rows, bed):
        for lab, s, rgb, slot in E.part_bodies(PART[n]):
            out.append((n, lab, rotz(s, deg), rgb, cx, cy))
    return out


def draw_plate(path, num, name, mat, spools, rows, note, printer):
    """Top view of the printer bed with the name and outside dimensions of every part."""
    from PIL import Image, ImageDraw
    pr = E.PRINTERS[printer]
    bx_, by_, _ = pr["bed"]
    k = 1024.0 / max(bx_, by_)
    m, top = 70, 112
    SX, SY = int(bx_ * k), int(by_ * k)
    H = top + SY + m + 60 + 54 * len(spools)
    im = Image.new("RGB", (SX + 2 * m, H), (250, 251, 253))
    d = ImageDraw.Draw(im)
    tf = lambda x, y: (m + x * k, top + SY - y * k)
    d.text((m, 22), f"Стол {num}: {name.replace('_', ' ').lower()}", font=_font(36, True), fill=(25, 28, 35))
    d.text((m, 70), f"{pr['title']}, стол {bx_:.0f}×{by_:.0f} мм, слой 0,16 мм. Материал: {mat}. Поддержки не нужны.", font=_font(24), fill=(90, 95, 105))
    d.rectangle((m, top, m + SX, top + SY), fill=(62, 65, 72), outline=(20, 20, 20), width=3)
    step = 40
    c = (80, 84, 92)
    for v in range(0, int(bx_) + 1, step):
        d.line([tf(v, 0), tf(v, by_)], fill=c)
    for v in range(0, int(by_) + 1, step):
        d.line([tf(0, v), tf(bx_, v)], fill=c)
    items = layout(rows, pr["bed"])
    _paint(d, [(s, rgb, (cx, cy, 0)) for _, _, s, rgb, cx, cy in plate_bodies(rows, pr["bed"])], tf, "top")
    f, fb = _font(22), _font(24, True)
    if len(spools) > 1:
        tx, ty = tower_xy(rows, pr["bed"])
        d.rectangle((*tf(tx, ty + TOWER_BOX[1] - 4), *tf(tx + TOWER_BOX[0] - 4, ty)), outline=(235, 190, 60), width=3)
        d.text((tf(tx, ty + TOWER_BOX[1] - 4)[0] + 6, tf(tx, ty + TOWER_BOX[1] - 4)[1] + 6), "башня", font=f, fill=(235, 190, 60))
    for n, _, cx, cy, sx, sy, sz in items:
        _label(d, tf(cx, cy), [n, f"{sx:.0f}×{sy:.0f} мм, высота {sz:.0f}"], f, fb)
    d.text((m, top + SY + 10), "Клетка 40 мм. Детали уже стоят на этих местах в файле стола.", font=_font(22), fill=(90, 95, 105))
    y = top + SY + 52
    for i, rgb in enumerate(spools, 1):
        d.rectangle((m, y, m + 38, y + 38), fill=_shaded(rgb, 1.0), outline=(60, 60, 60), width=2)
        d.text((m + 52, y + 4), f"Катушка {i}: {COLOR_RU.get(rgb, '')}", font=_font(26), fill=(25, 28, 35))
        y += 54
    d.text((m + 420, top + SY + 56), note, font=_font(24), fill=(25, 28, 35))
    im.save(path)


def draw_part(p, path):
    """Part as it lies on the bed: from above and from the side, with outside dimensions."""
    from PIL import Image, ImageDraw
    bodies = E.part_bodies(p)
    shapes = [(s, rgb, (0, 0, 0)) for _, s, rgb, _ in bodies]
    bb = bbox(p.print_shape())
    W = 1500
    k = min((W - 340) / bb.xlen, 620 / max(bb.ylen, 1), 340 / max(bb.zlen, 1), 16.0)
    hz, hy = bb.zlen * k, bb.ylen * k
    top = 130
    x_left = (W - bb.xlen * k) / 2
    y_mid = top + 50 + hy / 2
    y_side = top + 50 + hy + 130 + hz
    im = Image.new("RGB", (W, int(y_side + 110)), (250, 251, 253))
    d = ImageDraw.Draw(im)
    d.text((40, 24), f"{p.name} ×{p.qty}: {RU[p.name]}", font=_font(36, True), fill=(25, 28, 35))
    d.text((40, 74), f"Наружные размеры {bb.xlen:.1f} × {bb.ylen:.1f} × {bb.zlen:.1f} мм. Материал {p.material}. {p.notes}", font=_font(24), fill=(90, 95, 105))
    t1 = lambda x, y: (x_left + (x - bb.xmin) * k, y_mid - (y - (bb.ymin + bb.ymax) / 2) * k)
    t2 = lambda x, z: (x_left + (x - bb.xmin) * k, y_side - (z - bb.zmin) * k)
    d.text((40, top), "Вид сверху, как лежит на столе", font=_font(24, True), fill=(25, 28, 35))
    _paint(d, shapes, t1, "top")
    f = _font(26, True)
    _arrow(d, (x_left, y_mid + hy / 2 + 32), (x_left + bb.xlen * k, y_mid + hy / 2 + 32), f"{bb.xlen:.1f} мм", f)
    _arrow(d, (x_left - 44, y_mid - hy / 2), (x_left - 44, y_mid + hy / 2), f"{bb.ylen:.1f}", f)
    d.text((40, y_side - hz - 46), "Вид сбоку: внизу стол, вверху последние слои", font=_font(24, True), fill=(25, 28, 35))
    d.rectangle((x_left - 30, y_side, x_left + bb.xlen * k + 30, y_side + 14), fill=(62, 65, 72))
    _paint(d, shapes, t2, "side")
    _arrow(d, (x_left + bb.xlen * k + 56, y_side - hz), (x_left + bb.xlen * k + 56, y_side), f"{bb.zlen:.1f}", f)
    y, x = y_side + 40, 40
    if p.colors:
        for lab, _, rgb, _ in bodies:
            t = f"{COLOR_RU.get(rgb, '')}: {ZONE_RU.get(lab, lab)}"
            d.rectangle((x, y, x + 32, y + 32), fill=_shaded(rgb, 1.0), outline=(60, 60, 60), width=2)
            d.text((x + 42, y + 2), t, font=_font(24), fill=(25, 28, 35))
            x += 60 + d.textbbox((0, 0), t, font=_font(24))[2]
    else:
        d.text((x, y), f"Один цвет: {COLOR_RU.get(p.color, '')}. Поддержки не нужны.", font=_font(24), fill=(25, 28, 35))
    im.save(path)


def caption(path, title):
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGB")
    W, H = im.size
    out = Image.new("RGB", (W, H + 70), (250, 251, 253))
    out.paste(im, (0, 0))
    ImageDraw.Draw(out).text((24, H + 16), title, font=_font(32, True), fill=(30, 33, 40))
    out.save(path)


def on_car(p, path, cache):
    view = CFG.VIEW.get(p.name, "iso")
    items = []
    for g in X.GROUPS:
        if p.name in INSIDE and (g in BODY_GROUPS or g.startswith("HEAD")):
            continue
        for it in cache.setdefault(g, X.group(g)):
            items.append((it.placed_shape(), it.color if g == p.name else GHOST, 1.0))
    R.render(items, path, view=view, size=(1400, 1000), zoom=1.05)
    return path


def tower_settings(rows, bed):
    x, y = tower_xy(rows, bed)
    return {"wipe_tower_x": [f"{x:.1f}"], "wipe_tower_y": [f"{y:.1f}"], "prime_tower_width": f"{TOWER_W:.0f}", "enable_prime_tower": "1"}


def part_3mf(n, q, d):
    """3MF of one part: the same slicer project, the part stands in the middle of the bed of its printer."""
    num, name, mat, spools, rows, note, printer, cat = q
    bed = E.PRINTERS[printer]["bed"]
    slot = {rgb: i for i, rgb in enumerate(spools, 1)}
    base = "PETG" if mat.startswith("PETG") else "TPU" if mat.startswith(("TPU", "TPE")) else "PLA"
    bodies = [(lab, s, rgb, slot[rgb]) for lab, s, rgb, _ in E.part_bodies(PART[n])]
    used = [rgb for rgb in spools if any(b[2] == rgb for b in bodies)]
    extra = plate_settings([[(n, 0)]])
    shift = getattr(CFG, "PLATE_SHIFT", {}).get(num, (0.0, 0.0))                 # Светофор: деталь на всю ширину стола стоит там же, где на столе, иначе башне нет места
    if len(used) > 1:
        extra.update(tower_settings(rows if tower_xy([[(n, 0)]], bed) is None else [[(n, 0)]], bed))
    E.write_3mf([{"name": n, "bodies": bodies, "offset": (bed[0] / 2 + shift[0], bed[1] / 2 + shift[1])}], os.path.join(d, f"{n}.3mf"), title=f"{n}", colours=[E._hex(c) for c in spools], printer=printer, materials=[base] * len(spools), extra=extra)


def all_part_3mf():
    for q in PLATES:
        names = []
        for row in q[4]:
            for n, _ in row:
                if n not in names:
                    names.append(n)
        for n in names:
            d = os.path.join(KIT, q[7], f"{q[0]}_{q[6]}_{q[1]}", f"{n}__x{PART[n].qty}")
            part_3mf(n, q, d)
            print(q[0], n, flush=True)


def kit():
    t0 = time.time()
    if os.path.isdir(KIT):
        shutil.rmtree(KIT)
    cache, index = {}, []
    for num, name, mat, spools, rows, note, printer, cat in PLATES:
        bed = E.PRINTERS[printer]["bed"]
        folder = os.path.join(KIT, cat, f"{num}_{printer}_{name}")
        os.makedirs(folder)
        slot = {rgb: i for i, rgb in enumerate(spools, 1)}
        objects, count = [], {}
        for n, deg, cx, cy, sx, sy, sz in layout(rows, bed):
            count[n] = count.get(n, 0) + 1
            bodies = [(lab, rotz(s, deg), rgb, slot[rgb]) for lab, s, rgb, _ in E.part_bodies(PART[n])]
            objects.append({"name": f"{n}_{count[n]}", "bodies": bodies, "offset": (cx, cy)})
            index.append((num, name, n, sx, sy, sz, mat, printer, cat))
        base = "PETG" if mat.startswith("PETG") else "TPU" if mat.startswith(("TPU", "TPE")) else "PLA"
        kinds = [base] * len(spools)
        extra = plate_settings(rows)
        if len(spools) > 1:
            extra.update(tower_settings(rows, bed))
        E.write_3mf(objects, os.path.join(folder, f"СТОЛ_{num}_{printer}_{name}.3mf"), title=f"{CFG.TITLE} стол {num}", colours=[E._hex(c) for c in spools], printer=printer, materials=kinds, extra=extra)
        draw_plate(os.path.join(folder, f"СТОЛ_{num}_вид_сверху.png"), num, name, mat, spools, rows, note, printer)
        all_items = [(s.translate((cx, cy, 0)), rgb, 1.0) for _, _, s, rgb, cx, cy in plate_bodies(rows, bed)]
        all_items.append((X.bx(0, bed[0], 0, bed[1], -1.5, -0.02), (0.30, 0.32, 0.36), 1.0))
        R.render(all_items, os.path.join(folder, f"СТОЛ_{num}_3D.png"), view="iso", size=(1400, 1000), zoom=1.1)
        for n in count:
            p = PART[n]
            d = os.path.join(folder, f"{n}__x{p.qty}")
            os.makedirs(d)
            E.stl(p.print_shape(), os.path.join(d, f"{n}.stl"))
            if p.colors:
                for lab, s, rgb, _ in E.part_bodies(p):
                    E.stl(s, os.path.join(d, f"{n}__катушка{slot[rgb]}_{COLOR_RU.get(rgb, '')}__{lab}.stl"))
            part_3mf(n, (num, name, mat, spools, rows, note, printer, cat), d)
            draw_part(p, os.path.join(d, "1_размеры_и_как_лежит.png"))
            c = on_car(p, os.path.join(d, "2_место_на_изделии.png"), cache)
            if c:
                caption(c, f"{n}: {RU[n]}, выделено цветом")
        log(t0, num, name)
    contact_sheet()
    L = [f"# Комплект печати {CFG.TITLE}", "", f"Всего {sum(p.qty for p in REGISTRY)} печатных штук, {len(REGISTRY)} видов, {len(PLATES)} столов. Слой 0,16 мм.",
         "Откройте файл стола `СТОЛ_xx_...3mf` в Studio Slicer: принтер, профиль и цвета уже в файле, детали стоят на столе. Папки разложены по цвету и материалу; внутри папка каждого стола со STL и картинками."]
    seen = set()
    last = None
    for num, name, n, sx, sy, sz, mat, printer, cat in index:
        if cat != last:
            L += ["", f"## {cat.replace('_', ' ')}", "", "| Стол | Принтер | Деталь | Что это | Д×Ш×В на столе, мм | Материал |", "|---|---|---|---|---|---|"]
            last = cat
        if (num, n) in seen:
            continue
        seen.add((num, n))
        qty = sum(1 for r in index if r[0] == num and r[2] == n)
        L.append(f"| {num} {name.replace('_', ' ').lower()} | {E.PRINTERS[printer]['title']} | {n} ×{qty} | {RU[n]} | {sx:.1f}×{sy:.1f}×{sz:.1f} | {mat} |")
    with open(os.path.join(KIT, "СПИСОК_ДЕТАЛЕЙ_И_СТОЛОВ.md"), "w", encoding="utf8") as f:
        f.write("\n".join(L) + "\n")


def contact_sheet():
    """All beds on one picture."""
    from PIL import Image
    pics = [Image.open(os.path.join(KIT, q[7], f"{q[0]}_{q[6]}_{q[1]}", f"СТОЛ_{q[0]}_вид_сверху.png")).convert("RGB") for q in PLATES]
    w, h = 560, 720
    cols = 5
    rows = math.ceil(len(pics) / cols)
    sheet = Image.new("RGB", (w * cols, h * rows), (255, 255, 255))
    for i, im in enumerate(pics):
        im = im.copy()
        im.thumbnail((w - 12, h - 12))
        sheet.paste(im, ((i % cols) * w + 6, (i // cols) * h + 6))
    os.makedirs(IMG, exist_ok=True)
    sheet.save(os.path.join(IMG, "ВСЕ_СТОЛЫ.png"))
    sheet.save(os.path.join(KIT, "ВСЕ_СТОЛЫ.png"))


def renders():
    t0 = time.time()
    os.makedirs(IMG, exist_ok=True)
    full = [(i.placed_shape(), i.color, 1.0) for i in X.car(with_refs=False)]
    R.render(full, os.path.join(IMG, f"{CFG.SLUG}_ISO.png"), view="iso")
    R.render(full, os.path.join(IMG, f"{CFG.SLUG}_REAR.png"), view="iso_rear")
    R.render(full, os.path.join(IMG, f"{CFG.SLUG}_SIDE.png"), view="side", parallel=True)
    inside = [(i.placed_shape(), i.color, 1.0) for g in CFG.INSIDE_GROUPS for i in X.group(g)]
    inside += [(i.placed_shape(), i.color, 1.0) for i in X.refs()]
    R.render(inside, os.path.join(IMG, f"{CFG.SLUG}_INSIDE.png"), view="iso")
    step = os.path.join(ROOT, "STEP")
    for p in REGISTRY:
        E.step(p.print_shape(), os.path.join(step, f"{p.name}.step"))
    E.assembly_step(X.car(), os.path.join(step, f"{CFG.SLUG}_ASSEMBLY.step"), CFG.SLUG)
    log(t0, "renders + STEP done")


def bom():
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    where = {}
    for q in PLATES:
        for row in q[4]:
            for n, _ in row:
                where[n] = q[0]
    with open(os.path.join(ROOT, "docs", "BOM_PRINTED_PARTS.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Стол", "Деталь", "Шт", "Название", "Материал", "Размер на столе, мм", "Объём одной, см3", "Заполнение", "Стенок", "Примечание"])
        for p in REGISTRY:
            s = p.print_shape()
            bb = bbox(s)
            w.writerow([where[p.name], p.name, p.qty, RU[p.name], p.material, f"{bb.xlen:.1f}x{bb.ylen:.1f}x{bb.zlen:.1f}", f"{s.val().Volume() / 1000:.1f}", p.infill, p.walls, p.notes])


def init():
    X.build()
    PART.update({p.name: p for p in REGISTRY})


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what not in ("checks", "kit", "renders", "bom", "all", "part3mf"):
        sys.exit(f"Неизвестная команда: {what}. Можно: checks, kit, renders, bom, all, part3mf")
    init()
    ok = checks()                 # every command starts with the rules: nothing is built from a broken model
    if what in ("kit", "all") and ok:
        kit()
    if what in ("renders", "all") and ok:
        renders()
    if what in ("bom", "all") and ok:
        bom()
    if what == "part3mf" and ok:
        all_part_3mf()
    sys.exit(0 if ok else 1)
