"""Shared geometry helpers and the part registry."""
import math
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

import cadquery as cq

from . import params as P

# ------------------------------------------------------------------ colours
COL = {
    "tl_grey": (0.30, 0.33, 0.37),
    "tl_blue": (0.10, 0.45, 0.85),
    "tl_orange": (1.00, 0.50, 0.05),
    "tl_red": (0.85, 0.08, 0.10),
    "tl_yellow": (1.00, 0.80, 0.05),
    "white": (0.95, 0.95, 0.95),
    "black": (0.08, 0.08, 0.09),
    "tpu": (0.12, 0.12, 0.13),
    "clear": (0.75, 0.90, 1.00),
    "pcb_blue": (0.05, 0.25, 0.60),
    "pcb_green": (0.05, 0.40, 0.15),
    "metal": (0.70, 0.70, 0.72),
    "tt_yellow": (1.00, 0.85, 0.10),
    "servo_blue": (0.15, 0.30, 0.80),
    "servo_black": (0.12, 0.12, 0.12),
    "battery": (0.20, 0.55, 0.25),
    "cream": (0.98, 0.93, 0.80),
    "iris": (0.10, 0.55, 0.95),
}


def box(x, y, z, center=(True, True, False)):
    return cq.Workplane("XY").box(x, y, z, centered=center)


def rbox(x, y, z, r=P.EDGE_R, rz=None, center=(True, True, False)):
    """Box with vertical edges rounded r and (optionally) top/bottom edges rz."""
    w = cq.Workplane("XY").box(x, y, z, centered=center)
    r = min(r, x / 2 - 0.01, y / 2 - 0.01)
    if r > 0:
        w = w.edges("|Z").fillet(r)
    if rz:
        try:
            w = w.faces(">Z or <Z").edges().fillet(rz)
        except Exception:
            pass
    return w


def cyl(d, h, center=False, axis="Z"):
    w = cq.Workplane("XY").circle(d / 2).extrude(h)
    if center:
        w = w.translate((0, 0, -h / 2))
    return orient(w, axis)


def orient(w, axis):
    if axis == "Z":
        return w
    if axis == "X":
        return w.rotate((0, 0, 0), (0, 1, 0), 90)
    if axis == "Y":
        return w.rotate((0, 0, 0), (1, 0, 0), -90)
    raise ValueError(axis)


def hex_prism(af, h, axis="Z", vertex_up=True, center=True):
    """Hexagonal prism, across-flats af. For horizontal axes the vertex points up (+Z)
    so the hole roof prints as a 60deg self-supporting peak."""
    d = af / math.cos(math.radians(30))
    w = cq.Workplane("XY").polygon(6, d).extrude(h)
    if center:
        w = w.translate((0, 0, -h / 2))
    if axis == "Z":
        return w
    if axis == "X":
        # after rotating about Y, polygon vertex at +X of XY plane maps to -Z ...
        w = w.rotate((0, 0, 0), (0, 1, 0), 90)
        if vertex_up:
            return w  # polygon(6) has a vertex on +X -> becomes vertex on -Z / +Z
        return w.rotate((0, 0, 0), (1, 0, 0), 30)
    if axis == "Y":
        w = w.rotate((0, 0, 0), (1, 0, 0), -90)
        # vertex on +X stays +X; rotate 90 about Y so vertex goes to Z
        w = w.rotate((0, 0, 0), (0, 1, 0), 90)
        if vertex_up:
            return w
        return w.rotate((0, 0, 0), (0, 1, 0), 30)
    raise ValueError(axis)


def slot2d(wp, length, width):
    return wp.slot2D(length, width)


def text3d(txt, size, depth, font="Arial", kind="bold"):
    return cq.Workplane("XY").text(txt, size, depth, font=font, kind=kind,
                                   halign="center", valign="center", combine=False)


def safe_fillet(w, selector, r):
    try:
        f = w.edges(selector).fillet(r)
        return f if f.val().isValid() else w
    except Exception:
        return w


def safe_chamfer(w, selector, c):
    """45deg chamfer - used on every edge that touches the print bed (fillets there overhang)."""
    try:
        f = w.edges(selector).chamfer(c)
        return f if f.val().isValid() else w
    except Exception:
        return w


def bbox(w):
    s = w.val() if isinstance(w, cq.Workplane) else w
    return s.BoundingBox()


# ------------------------------------------------------------------ part registry
@dataclass
class Part:
    name: str                      # e.g. "M01_TT_MOTOR_HALF"
    shape: object                  # cq.Workplane in ASSEMBLY/native orientation
    folder: str                    # module folder, e.g. "03_MODULES/MOTORS"
    material: str = "PLA"          # PLA / PETG / TPU / PLA-TRANSLUCENT / PETG-TRANSLUCENT / REF
    color: Tuple[float, float, float] = COL["tl_grey"]
    qty: int = 1
    printable: bool = True
    print_rot: Tuple = ()          # sequence of (axis, deg) applied for print orientation
    supports: str = "none"
    notes: str = ""
    colors: Optional[List] = None  # multicolour: list of (label, cq shape, rgb, filament_slot)
    infill: str = "15% gyroid"
    walls: int = 3

    def print_shape(self):
        s = self.shape
        for ax, deg in self.print_rot:
            v = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[ax]
            s = s.rotate((0, 0, 0), v, deg)
        bb = bbox(s)
        return s.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))

    def print_colors(self):
        out = []
        if not self.colors:
            return out
        bb0 = None
        rot = []
        for lab, s, rgb, slot in self.colors:
            for ax, deg in self.print_rot:
                v = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[ax]
                s = s.rotate((0, 0, 0), v, deg)
            rot.append((lab, s, rgb, slot))
        full = self.print_shape()
        # recompute translation the same way as print_shape
        s = self.shape
        for ax, deg in self.print_rot:
            v = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[ax]
            s = s.rotate((0, 0, 0), v, deg)
        bb = bbox(s)
        t = (-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin)
        for lab, s, rgb, slot in rot:
            out.append((lab, s.translate(t), rgb, slot))
        return out


REGISTRY: List[Part] = []


def register(part: Part) -> Part:
    for p in REGISTRY:
        if p.name == part.name:
            REGISTRY.remove(p)
            break
    REGISTRY.append(part)
    return part


@dataclass
class Placed:
    """A part (or reference component) placed in an assembly."""
    name: str
    shape: object
    color: Tuple[float, float, float]
    loc: Tuple = ((0, 0, 0), None)  # translation, optional list of rotations
    kind: str = "part"              # part / ref / body

    def placed_shape(self):
        s = self.shape
        t, rots = self.loc
        for (ax, deg) in (rots or []):
            v = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[ax]
            s = s.rotate((0, 0, 0), v, deg)
        return s.translate(t)


def place(name, shape, color, t=(0, 0, 0), rots=None, kind="part"):
    return Placed(name, shape, color, (t, rots), kind)


def text_plane(txt, size, depth, origin, xdir, normal, kind="bold"):
    """Text on an arbitrary plane: reads along xdir, extruded 'depth' along normal from origin."""
    pl = cq.Plane(origin=origin, xDir=xdir, normal=normal)
    return cq.Workplane(pl).text(txt, size, depth, combine=False, halign="center", valign="center",
                                 font="Arial", kind=kind)
