"""Library of flat fasteners, checked on the МОЛНИЯ V7 car.  All of them print lying flat, the layers run along the part, so they bend in the strong direction.
Sizes are in mm.  Slot sizes for the mating parts are given by the *_slot functions.  Only V7 CAD and slicing are proven: nothing has been printed yet.

    flat_post    plastic rivet: flange under the lower part, split arrow clicks on top of a plate, pulls it down (no rattle)
    wall_pin     stands in the floor, shoulder stops the panel from inside, arrow goes through the panel and clicks outside
    end_pin      the same through a wall of the base AND a panel
    c_clip       pushed on from the side, teeth click into pockets, clamps two plates together
"""
import cadquery as cq


def _bx(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def _prism_xz(pts, y0, y1):
    return cq.Workplane("XZ").polyline(pts).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def _prism_yz(pts, x0, x1):
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))


def strain(arm_t, flex, arm_len):
    """Bending strain of a snap arm in %, rule of thumb 1.5 t d / L^2.  Keep below 2 % for PLA."""
    return 150.0 * arm_t * flex / arm_len ** 2


def flat_post(x, y, zf, zr, zl=None, w=9.0, t=3.0, barb=1.4, slit=2.8, flange=7.0, head=5.0, slit_len=28.0, preload=0.2):
    """Rivet in assembly position.  zf = underside of the lower part (flange sits below it), zr / zl = top of the plate at +x / -x of the slot (differ on a sloped plate).
    Slightly short by preload: it pulls the plate down.  Print with print_rot=(("X", 90),)."""
    zl = zr if zl is None else zl
    ztop = max(zr, zl) + head
    zr, zl = zr - preload, zl - preload
    pts = [(x - flange, zf - 2.0), (x + flange, zf - 2.0), (x + flange, zf), (x + w / 2, zf), (x + w / 2, zr), (x + w / 2 + barb, zr + 0.25), (x + w / 2 + barb, zr + 1.2), (x + 2.4, ztop),
           (x - 2.4, ztop), (x - w / 2 - barb, zl + 1.2), (x - w / 2 - barb, zl + 0.25), (x - w / 2, zl), (x - w / 2, zf), (x - flange, zf)]
    q = _prism_xz(pts, y - t / 2, y + t / 2)
    return q.cut(_bx(x - slit / 2, x + slit / 2, y - t, y + t, ztop - slit_len, ztop + 1))


def post_slot_plate(x, y, w=9.0, t=3.0):
    """Slot in the clamped plate, (x0, x1, y0, y1); on a plate sloped by a degrees add T*tan(a) to the length."""
    return x - w / 2 - 0.1, x + w / 2 + 0.1, y - t / 2 - 0.15, y + t / 2 + 0.15


def post_slot_lower(x, y, w=9.0, t=3.0, barb=1.4):
    """Slot in the part under the flange: the arrow with its barbs has to pass through it."""
    return x - w / 2 - barb - 0.1, x + w / 2 + barb + 0.1, y - t / 2 - 0.15, y + t / 2 + 0.15


def _pin(F, Ft, zc, T, n_stop, shoulder):
    """Common profile, (n, z): n = distance outward from the inner face of the panel."""
    pts = [(-8.3, Ft), (-8.3, F), (-8.9, F - 0.3), (-8.9, F - 1.2), (-7.2, F - 5.0), (-5.1, F - 5.0), (-3.4, F - 1.2), (-3.4, F - 0.3), (-4.0, F), (-4.0, Ft), (n_stop, Ft)]
    if shoulder:
        pts += [(n_stop, zc - 5.5), (-0.05, zc - 5.5), (-0.05, zc - 3.0)]
    else:
        pts += [(n_stop, zc - 3.0)]
    pts += [(T, zc - 3.0), (T, zc - 3.5), (T + 0.8, zc - 3.5), (T + 4.0, zc - 1.5), (T + 4.0, zc + 1.5), (T + 0.8, zc + 3.5), (T, zc + 3.5), (T, zc + 3.0)]
    if shoulder:
        pts += [(-0.05, zc + 3.0), (-0.05, zc + 5.5)]
    else:
        pts += [(n_stop, zc + 3.0), (n_stop, zc + 5.5)]
    pts += [(-9.0, zc + 5.5), (-9.0, Ft + 10.0), (-11.0, Ft)]
    w = _prism_yz(pts, -4.0, 4.0)
    w = w.cut(_bx(-5.0, 5.0, -6.85, -5.45, F - 6.0, Ft + 5.0))
    return w.cut(_bx(-5.0, 5.0, n_stop - 2.0, T + 5.0, zc - 0.8, zc + 0.8))


def wall_pin(F, Ft, zc, T=3.0):
    """Pin for a panel with free room behind it.  F, Ft = bottom and top of the floor, zc = height of the arrow, T = panel thickness.  Local n along y, thickness 8 along x.
    Needs 5 mm free under the floor for the foot.  Print with print_rot=(("Y", 90),)."""
    return _pin(F, Ft, zc, T, -3.3, True)


def end_pin(F, Ft, zc, T=3.0, wall=3.0):
    """Pin that goes through a wall of the base and through the panel: the stem stops against the wall."""
    return _pin(F, Ft, zc, T, -wall - 0.05, False)


def pin_window(zc):
    """Window in a panel (half width along it, z0, z1)."""
    return 4.2, zc - 3.2, zc + 3.2


def pin_floor_slot():
    """Slot in the floor, n0 .. n1 from the inner face of the panel, half width 4.2 along it."""
    return -8.4, -3.9


def c_clip(y_edge, z_low, z_high):
    """C clip in assembly position at x = 0, +y side.  y_edge = outer edge of the plates, z_low = underside of the lower plate, z_high = top of the upper plate.
    Pockets for the teeth: y_edge - 2.2 .. y_edge - 0.8, half width 3.7, depth 0.9.  Print with print_rot=(("Y", 90),)."""
    a = y_edge + 0.1
    pts = [(a + 2.1, z_low - 2.2), (a - 2.1, z_low - 2.2), (a - 2.1, z_low + 0.7), (a - 1.8, z_low + 0.7), (a - 1.0, z_low), (a, z_low), (a, z_high), (a - 1.0, z_high), (a - 1.8, z_high - 0.7), (a - 2.1, z_high - 0.7),
           (a - 2.1, z_high + 2.0), (a + 2.1, z_high + 2.0)]
    return _prism_yz(pts, -3.5, 3.5)
