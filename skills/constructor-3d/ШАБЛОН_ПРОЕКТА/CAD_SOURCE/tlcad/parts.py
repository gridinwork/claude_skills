"""
DEMO PRODUCT: a box on a base.  It exists to show every rule on a small model: copy it, then replace it with your own parts.
  BASE          flat top on the bed (printed upside down), the skirt rises
  SIDE, FRONT, REAR, LID   inner side on the bed, relief and text on top, colours change only in the top layers, FRONT has a clear lens through the panel
  WALL_PIN, END_PIN, POST  separate flat fasteners, lie flat when printed, layers run along them

This file must provide: build() registers the parts, group(name, explode), GROUPS, refs(), car(with_refs), bx() and the colour constants (RED ... TPU).  Keep the helpers bx, _whole, _cols.
The name of a part in build() must be the name of its group in GROUPS.  The number of copies placed by group() must equal qty.
All shapes are in assembly position unless noted, one side only.
"""
import functools

import cadquery as cq

from . import fasteners as Fa
from . import params as P
from .util import Part, cyl, place, register, text_plane

RED = (0.84, 0.06, 0.09)
BLUE = (0.07, 0.32, 0.88)
LIME = (0.56, 0.89, 0.12)
WHITE = (0.95, 0.95, 0.95)
BLACK = (0.10, 0.10, 0.11)
GREY = (0.30, 0.33, 0.37)
SILVER = (0.77, 0.79, 0.82)
CLEAR = (0.80, 0.92, 1.0)
TPU = (0.12, 0.12, 0.13)
T = P.WALL_T
R = P.RELIEF
X_IN, Y_IN = P.HALF_X + 0.5, P.HALF_Y + 0.5
TOPZ = P.FLOOR_T + P.WALL_H           # underside of the lid
PIN_Z = P.FLOOR_T + P.PIN_ZC
SIDE_PINS = (-30.0, 30.0)
END_PINS = (-20.0, 20.0)
POSTS = ((-35.0, 15.0), (35.0, 15.0), (-35.0, -15.0), (35.0, -15.0))


def bx(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


# ------------------------------------------------------------------ fasteners
@functools.lru_cache(maxsize=None)
def wall_pin():
    return Fa.wall_pin(0.0, P.FLOOR_T, PIN_Z, T)


@functools.lru_cache(maxsize=None)
def post():
    return Fa.flat_post(0.0, 0.0, 0.0, TOPZ + T)


def _pin_at(side, a):
    w = wall_pin()
    if side == "side+":
        return w.translate((a, Y_IN, 0))
    if side == "side-":
        return w.translate((a, Y_IN, 0)).mirror("XZ")
    if side == "front":
        return w.rotate((0, 0, 0), (0, 0, 1), -90).translate((X_IN, a, 0))
    return w.rotate((0, 0, 0), (0, 0, 1), 90).translate((-X_IN, a, 0))


PINS = [("side+", a) for a in SIDE_PINS] + [("side-", a) for a in SIDE_PINS] + [("front", a) for a in END_PINS] + [("rear", a) for a in END_PINS]


# ------------------------------------------------------------------ base: printed upside down, the flat top of the floor lies on the bed
@functools.lru_cache(maxsize=None)
def base():
    hx, hy = P.HALF_X + 0.2, P.HALF_Y + 0.2
    b = bx(-hx, hx, -hy, hy, -P.SKIRT, P.FLOOR_T)
    b = b.cut(bx(-hx + 2.4, hx - 2.4, -hy + 2.4, hy - 2.4, -P.SKIRT - 1, 0.0))
    for y in (-6.0, 6.0):                                            # ribs inside the skirt: the floor does not bend
        b = b.union(bx(-hx, hx, y - 1.2, y + 1.2, -P.SKIRT, 0.1))
    n0, n1 = Fa.pin_floor_slot()
    for a in SIDE_PINS:
        for s in (1, -1):
            y0, y1 = sorted((s * (Y_IN + n0), s * (Y_IN + n1)))
            b = b.cut(bx(a - 4.2, a + 4.2, y0, y1, -1, P.FLOOR_T + 1))
    for a in END_PINS:
        for s in (1, -1):
            x0, x1 = sorted((s * (X_IN + n0), s * (X_IN + n1)))
            b = b.cut(bx(x0, x1, a - 4.2, a + 4.2, -1, P.FLOOR_T + 1))
    for (x, y) in POSTS:
        x0, x1, y0, y1 = Fa.post_slot_lower(x, y)
        b = b.cut(bx(x0, x1, y0, y1, -1, P.FLOOR_T + 1))
    return b


# ------------------------------------------------------------------ panels: inner side on the bed, relief on top
@functools.lru_cache(maxsize=None)
def side():
    x = X_IN - 0.2
    p = bx(-x, x, Y_IN, Y_IN + T, 0.0, TOPZ + P.GROOVE - 0.1)
    h, z0, z1 = Fa.pin_window(PIN_Z)
    for a in SIDE_PINS:
        p = p.cut(bx(a - h, a + h, Y_IN - 1, Y_IN + T + 1, z0, z1))
    stripe = bx(-x + 3, x - 3, Y_IN + T, Y_IN + T + R, 46.0, 52.0)
    return {"body": (p, RED), "stripe": (stripe, LIME)}


def _end_plate(x0, x1):
    y = Y_IN + T
    return bx(x0, x1, -y, y, 0.0, TOPZ - 0.1)


@functools.lru_cache(maxsize=None)
def front():
    xi, xo = X_IN, X_IN + T
    p = _end_plate(xi, xo)
    h, z0, z1 = Fa.pin_window(PIN_Z)
    for a in END_PINS:
        p = p.cut(bx(xi - 1, xo + 1, a - h, a + h, z0, z1))
    zl = 47.0
    # the clear lens goes through the panel and starts on the bed level with it; wider at the bed and on top, so it is locked like a rivet
    lens = cyl(26.0, 1.2, axis="X").translate((xi, 0, zl)).union(cyl(24.0, T - 1.2, axis="X").translate((xi + 1.2, 0, zl))).union(cyl(26.0, R, axis="X").translate((xo, 0, zl)))
    p = p.cut(lens)
    lens = lens.cut(cyl(5.2, 2.2, axis="X").translate((xi - 0.01, 0, zl)))           # empty socket for a 5 mm LED, from behind
    ring = cyl(32.0, R, axis="X").translate((xo, 0, zl)).cut(cyl(26.3, R + 1, axis="X").translate((xo - 0.5, 0, zl)))
    txt = text_plane("ДЕМО", 9.0, R, (xo, 0, 16.0), (0, 1, 0), (1, 0, 0))
    return {"body": (p, RED), "ring": (ring, BLUE), "text": (txt, LIME), "lens": (lens, CLEAR)}


@functools.lru_cache(maxsize=None)
def rear():
    xi, xo = -X_IN, -X_IN - T
    p = _end_plate(xo, xi)
    h, z0, z1 = Fa.pin_window(PIN_Z)
    for a in END_PINS:
        p = p.cut(bx(xo - 1, xi + 1, a - h, a + h, z0, z1))
    txt = text_plane("ДЕМО", 9.0, R, (xo, 0, 16.0), (0, -1, 0), (-1, 0, 0))
    return {"body": (p, RED), "text": (txt, LIME)}


@functools.lru_cache(maxsize=None)
def lid():
    """Lid, local z = 0 is its underside on the bed.  Grooves in the bed side hold the tops of the side walls."""
    hx, hy = X_IN + T + 1.0, Y_IN + T + 1.5
    p = bx(-hx, hx, -hy, hy, 0.0, T)
    for s in (1, -1):
        y0, y1 = sorted((s * (Y_IN - 0.2), s * (Y_IN + T + 0.2)))
        p = p.cut(bx(-hx - 1, hx + 1, y0, y1, -1, P.GROOVE))
    for (x, y) in POSTS:
        x0, x1, y0, y1 = Fa.post_slot_plate(x, y)
        p = p.cut(bx(x0, x1, y0, y1, -1, T + 1))
    stripes = bx(-hx + 4, hx - 4, -5.0, 5.0, T, T + R)
    return {"body": (p, RED), "stripes": (stripes, BLUE)}


# ================================================================== registry
def _whole(d):
    s = None
    for k, (sh, c) in d.items():
        s = sh if s is None else s.union(sh)
    return s


def _cols(d, slots):
    return [(k, sh, c, slots[k]) for k, (sh, c) in d.items()]


def build():
    register(Part("BASE", base(), "base", color=GREY, print_rot=(("X", 180),), notes="Плоский верх пола на столе, юбка растёт вверх."))
    d = side()
    register(Part("SIDE", _whole(d), "body", qty=2, color=RED, print_rot=(("X", 90),), colors=_cols(d, {"body": 1, "stripe": 2}), notes="Внутренняя сторона на столе, рельеф сверху."))
    d = front()
    register(Part("FRONT", _whole(d), "body", color=RED, print_rot=(("Y", -90),), colors=_cols(d, {"body": 1, "ring": 2, "text": 3, "lens": 4}), notes="Внутренняя сторона на столе, стекло насквозь."))
    d = rear()
    register(Part("REAR", _whole(d), "body", color=RED, print_rot=(("Y", 90),), colors=_cols(d, {"body": 1, "text": 2}), notes="Внутренняя сторона на столе, рельеф сверху."))
    d = lid()
    register(Part("LID", _whole(d), "body", color=RED, colors=_cols(d, {"body": 1, "stripes": 2}), notes="Нижняя сторона на столе, рельеф сверху."))
    F = dict(color=GREY, material="PLA", walls=4, infill="40%")
    register(Part("WALL_PIN", wall_pin(), "fasteners", qty=8, print_rot=(("Y", 90),), notes="Лежит плашмя, щёлкает под полом и снаружи панели.", **F))
    register(Part("POST", post(), "fasteners", qty=4, print_rot=(("X", 90),), notes="Лежит плашмя, вставляется снизу, щёлкает сверху крышки.", **F))


# ================================================================== assembly
def lid_tf(s):
    return s.translate((0, 0, TOPZ))


def refs():
    """Bought parts for the interference check and pictures.  The demo has none, see components.py and V7."""
    return []


def group(name, explode=None):
    """Placed items of one part type in the product; explode = (dx, dy, dz) moves them for the manual."""
    e = explode or (0, 0, 0)
    out = []
    def add(lab, sh, col, t=(0, 0, 0)):
        out.append(place(lab, sh, col, (t[0] + e[0], t[1] + e[1], t[2] + e[2])))
    def add_d(lab, d, tf=lambda s: s, mirror=False):
        for k, (sh, c) in d.items():
            add(f"{lab}_{k}", tf(sh), c)
    if name == "BASE":
        add("BASE", base(), GREY)
    elif name == "SIDE":
        for k, (sh, c) in side().items():
            out.append(place(f"SIDE_{k}", sh, c, (e[0], e[1], e[2])))
            out.append(place(f"SIDE_{k}", sh.rotate((0, 0, 0), (0, 0, 1), 180), c, (e[0], -e[1], e[2])))
    elif name == "FRONT":
        add_d("FRONT", front())
    elif name == "REAR":
        add_d("REAR", rear())
    elif name == "LID":
        add_d("LID", lid(), lid_tf)
    elif name == "WALL_PIN":
        for s, a in PINS:
            add("PIN", _pin_at(s, a), GREY)
    elif name == "POST":
        for (x, y) in POSTS:
            add("POST", post().translate((x, y, 0)), GREY)
    else:
        raise KeyError(name)
    return out


GROUPS = ["BASE", "WALL_PIN", "POST", "SIDE", "FRONT", "REAR", "LID"]


def car(with_refs=True):
    it = []
    for g in GROUPS:
        it += group(g)
    return it + (refs() if with_refs else [])
