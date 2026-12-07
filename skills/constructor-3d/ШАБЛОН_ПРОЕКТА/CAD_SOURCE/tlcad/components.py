"""
Reference models of purchased components (envelope + key interface features).
They are NOT printed - they are used for fit checks, assemblies and renders.
Sources and assumptions: docs/COMPONENT_DATABASE.md
Every function returns a list of (label, cq.Workplane, rgb) in the component's own frame.
"""
import functools

import cadquery as cq

from . import params as P
from .util import COL, box, cyl, rbox


def _u(parts):
    return parts


# ------------------------------------------------------------------ TT gear motor
@functools.lru_cache(maxsize=None)
def tt_motor():
    """Frame: origin on output shaft axis, mid-thickness. +X toward the motor end,
    Y along the output shaft, Z across the 22.5 width."""
    x0 = -P.TT_SHAFT_FROM_END
    L = P.TT_L
    body = box(L - 26, P.TT_GB_THK, P.TT_W, center=(False, True, True)).translate((x0, 0, 0))
    body = body.edges("|Y").fillet(1.0)
    motor = box(26, 15.2, 20.0, center=(False, True, True)).translate((x0 + L - 26, 0, 0))
    clip = box(3.0, P.TT_GB_THK, P.TT_W, center=(False, True, True)).translate((x0 + L - 3, 0, 0))
    tab = box(P.TT_TAB_L, 2.6, 9.0, center=(False, True, True)).translate((x0 - P.TT_TAB_L, 0, 0))
    tab = tab.cut(cyl(P.TT_TAB_HOLE_D, 10, center=True, axis="Y").translate((x0 - 2.4, 0, 0)))
    gb = body.union(tab).union(clip)
    for z in (-P.TT_HOLE_SPACING / 2, P.TT_HOLE_SPACING / 2):
        gb = gb.cut(cyl(P.TT_HOLE_D, 30, center=True, axis="Y").translate(
            (x0 + P.TT_HOLE_FROM_END, 0, z)))
    shaft = None
    for s in (1, -1):
        col = cyl(P.TT_COLLAR_D, P.TT_COLLAR_L, axis="Y")
        d = cyl(P.TT_SHAFT_D, P.TT_SHAFT_LEN, axis="Y").translate((0, P.TT_COLLAR_L, 0))
        d = d.intersect(box(10, 40, P.TT_SHAFT_FLAT, center=True))
        one = col.union(d).translate((0, P.TT_GB_THK / 2, 0))
        one = one.cut(cyl(P.TT_SHAFT_HOLE_D, 8, axis="Y").translate((0, P.TT_GB_THK / 2 + 4, 0)))
        if s < 0:
            one = one.mirror("XZ")
        shaft = one if shaft is None else shaft.union(one)
    term = box(P.TT_MOTOR_END_L, 3, 2.0, center=(False, True, True))
    terms = term.translate((x0 + L, 0, 6)).union(term.translate((x0 + L, 0, -6)))
    return [("gearbox", gb, COL["tt_yellow"]), ("motor", motor, COL["metal"]),
            ("shaft", shaft, COL["tt_yellow"]), ("terminals", terms, COL["metal"])]


# ------------------------------------------------------------------ MG90S
MG_BODY = (22.8, 12.2, 22.7)
MG_SHAFT_X = 5.9            # shaft axis from the near body end
MG_FLANGE_Z = 18.5
MG_FLANGE_T = 2.4
MG_FLANGE_L = 32.5
MG_HOLE_SP = 27.8
MG_TOP_Z = 28.4
MG_SPLINE_TOP = 32.1


@functools.lru_cache(maxsize=None)
def mg90s():
    """Frame: origin at output shaft axis on the body underside; body extends to -X
    (shaft sits near the +X end)."""
    bx, by, bz = MG_BODY
    xc = -(bx / 2 - MG_SHAFT_X)
    body = box(bx, by, bz).translate((xc, 0, 0))
    fl = box(MG_FLANGE_L, by, MG_FLANGE_T).translate((xc, 0, MG_FLANGE_Z))
    for s in (-1, 1):
        fl = fl.cut(cyl(2.0, 10, center=True).translate((xc + s * MG_HOLE_SP / 2, 0, MG_FLANGE_Z)))
        fl = fl.cut(box(2.0, 1.2, 10, center=True).translate((xc + s * (MG_HOLE_SP / 2 + 1.5), 0, MG_FLANGE_Z)))
    top = cyl(11.8, MG_TOP_Z - bz).translate((0, 0, bz))
    small = cyl(6.0, MG_TOP_Z - bz).translate((-8, 0, bz))
    spline = cyl(4.8, MG_SPLINE_TOP - MG_TOP_Z).translate((0, 0, MG_TOP_Z))
    cable = box(4, 3.8, 1.2).translate((xc - bx / 2 - 2, 0, 3))
    return [("servo", body.union(fl).union(top).union(small), COL["servo_black"]),
            ("spline", spline, COL["white"]), ("cable_exit", cable, COL["tl_orange"])]


@functools.lru_cache(maxsize=None)
def mg90s_horn_single():
    """Single-arm horn supplied with the servo, origin at spline top."""
    hub = cyl(7.0, 4.0).translate((0, 0, -3.0))
    arm = (cq.Workplane("XY").moveTo(0, 0).circle(3.5).extrude(1.6)
           .union(cq.Workplane("XY").center(14, 0).circle(2.0).extrude(1.6))
           .union(box(14, 4.0, 1.6, center=(False, True, False))))
    return [("horn", hub.union(arm.translate((0, 0, -0.6))), COL["white"])]


# ------------------------------------------------------------------ HC-SR04
SR_PCB = (45.0, 20.0, 1.6)
SR_CAN_D = 16.0
SR_CAN_H = 12.0
SR_CAN_SP = 26.0


@functools.lru_cache(maxsize=None)
def hcsr04():
    """Frame: PCB in the YZ plane, component side facing +X, origin at PCB centre (back face x=0).
    Header pins point -Z from the bottom edge."""
    w, h, t = SR_PCB
    pcb = box(t, w, h, center=(False, True, True))
    for sy in (-1, 1):
        for sz in (-1, 1):
            pcb = pcb.cut(cyl(1.8, 5, center=True, axis="X").translate((0, sy * 20.5, sz * 8.0)))
    cans = None
    for s in (-1, 1):
        c = cyl(SR_CAN_D, SR_CAN_H, axis="X").translate((t, s * SR_CAN_SP / 2, 0))
        cans = c if cans is None else cans.union(c)
    xtal = box(3.5, 10, 4, center=(False, True, True)).translate((t, 0, 5))
    hdr = box(2.5, 10.2, 2.5, center=(False, True, False)).translate((-2.5, 0, -h / 2 - 2.5))
    pins = box(0.64, 8.3, 6.0, center=(True, True, False)).translate((-1.25, 0, -h / 2 - 8.5))
    return [("pcb", pcb, COL["pcb_blue"]), ("cans", cans, COL["metal"]),
            ("xtal", xtal, COL["metal"]), ("header", hdr.union(pins), COL["black"])]


# ------------------------------------------------------------------ Arduino Nano + IO shield
NANO = (45.0, 18.0, 1.6)
SHIELD = (57.0, 53.0, 1.6)
SHIELD_HOLE_INSET = 3.5
SHIELD_STACK_H = 26.0     # PCB underside -> top of Dupont housings on the 3-pin headers


@functools.lru_cache(maxsize=None)
def nano():
    """Frame: PCB bottom at z=0, USB at +X end."""
    l, w, t = NANO
    pcb = box(l, w, t)
    usb = box(9.2, 7.6, 4.0).translate((l / 2 - 9.2 / 2 + 1.5, 0, t))
    chip = box(7, 7, 1.2).rotate((0, 0, 0), (0, 0, 1), 45).translate((-4, 0, t))
    btn = box(4, 3, 1.8).translate((3, 0, t))
    return [("pcb", pcb, COL["pcb_blue"]), ("usb", usb, COL["metal"]),
            ("ic", chip.union(btn), COL["black"])]


@functools.lru_cache(maxsize=None)
def nano_shield():
    """Nano I/O expansion shield V3 class. Frame: PCB bottom z=0, centred.
    Nano sits in female headers along X with its USB toward +X edge."""
    l, w, t = SHIELD
    pcb = box(l, w, t)
    for sx in (-1, 1):
        for sy in (-1, 1):
            pcb = pcb.cut(cyl(3.0, 5, center=True).translate(
                (sx * (l / 2 - SHIELD_HOLE_INSET), sy * (w / 2 - SHIELD_HOLE_INSET), 0)))
    fem = None
    for sy in (-1, 1):
        f = box(38.1, 2.5, 8.5).translate((1.5, sy * 7.62, t))
        fem = f if fem is None else fem.union(f)
    gvs = None
    for sy in (-1, 1):
        g = box(40.6, 7.6, 11.5).translate((-2, sy * (w / 2 - 6.5), t))
        gvs = g if gvs is None else gvs.union(g)
    dupont = None
    for sy in (-1, 1):
        d = box(40.6, 7.6, 14.0).translate((-2, sy * (w / 2 - 6.5), t + 11.5 - 6.0))
        dupont = d if dupont is None else dupont.union(d)
    jack = box(14.0, 9.0, 11.0).translate((-l / 2 + 7 - 1.5, -w / 2 + 12, t))
    term = box(10.0, 7.5, 10.0).translate((-l / 2 + 6, w / 2 - 16, t))
    nn = [(lab, s.translate((1.5, 0, t + 8.5)), c) for lab, s, c in nano()]
    return [("pcb", pcb, COL["pcb_blue"]), ("female_headers", fem, COL["black"]),
            ("gvs_headers", gvs, COL["tl_yellow"]), ("dupont_envelope", dupont, (0.6, 0.2, 0.7)),
            ("dc_jack", jack, COL["black"]), ("power_terminal", term, COL["pcb_green"])] + \
        [("nano_" + a, b, c) for a, b, c in nn]


# ------------------------------------------------------------------ L9110S (user photo)
L9110 = (29.2, 23.0, 1.6)


@functools.lru_cache(maxsize=None)
def l9110s():
    """Frame: PCB bottom z=0; screw terminals on the -X edge (overhang 1.5), 6-pin header
    exits horizontally on the +X edge."""
    l, w, t = L9110
    pcb = box(l, w, t)
    for sx in (-1, 1):
        for sy in (-1, 1):
            pcb = pcb.cut(cyl(3.0, 5, center=True).translate((sx * (l / 2 - 4.0), sy * (w / 2 - 3.2), 0)))
    term = box(7.5, 20.4, 10.0).translate((-l / 2 + 7.5 / 2 - 1.5, 0, t))
    ics = box(5, 4, 1.7).translate((0, -6, t)).union(box(5, 4, 1.7).translate((0, 6, t)))
    hdr = box(2.5, 15.24, 2.5).translate((l / 2 - 1.5, 0, t))
    pins = box(6.0, 14.0, 0.64).translate((l / 2 + 3, 0, t + 1.0))
    return [("pcb", pcb, COL["pcb_blue"]), ("terminals", term, COL["pcb_green"]),
            ("ics", ics, COL["black"]), ("header", hdr.union(pins), COL["black"])]


# ------------------------------------------------------------------ power
@functools.lru_cache(maxsize=None)
def holder_18650():
    """Single 18650 holder with wires. 77 x 21 x 19 (typ). Frame: bottom z=0, centred."""
    h = rbox(77, 21, 15, r=1).cut(box(71, 18.8, 16).translate((0, 0, 2.5)))
    cell = cyl(18.4, 65.0, axis="X").translate((-32.5, 0, 11.2))
    return [("holder", h, COL["black"]), ("cell", cell, COL["battery"])]


@functools.lru_cache(maxsize=None)
def holder_4aa():
    """4 x AA flat holder (cells along X). 62.5 x 58 x 15.5."""
    h = rbox(62.5, 58, 15.5, r=1).cut(box(57, 56, 16).translate((0, 0, 1.5)))
    cells = None
    for i in range(4):
        c = cyl(14.3, 50.5, axis="X").translate((-25.25, (i - 1.5) * 14.2, 8.3))
        cells = c if cells is None else cells.union(c)
    return [("holder", h, COL["black"]), ("cells", cells, (0.8, 0.6, 0.1))]


@functools.lru_cache(maxsize=None)
def holder_4aaa():
    """4 x AAA flat holder (cells along X). 52 x 47 x 13."""
    h = rbox(52, 47, 13, r=1).cut(box(47, 45, 14).translate((0, 0, 1.5)))
    cells = None
    for i in range(4):
        c = cyl(10.5, 44.5, axis="X").translate((-22.25, (i - 1.5) * 11.2, 6.8))
        cells = c if cells is None else cells.union(c)
    return [("holder", h, COL["black"]), ("cells", cells, (0.8, 0.6, 0.1))]


@functools.lru_cache(maxsize=None)
def tp4056_c():
    """TP4056 + DW01A protection, USB-C. 28 x 17. USB-C at -X end."""
    pcb = box(28, 17, 1.2)
    usb = box(7.4, 9.0, 3.3).translate((-14 + 3.2, 0, 1.2))
    ics = box(5, 4, 1.5).translate((3, 3, 1.2)).union(box(3, 3, 1.2).translate((8, -3, 1.2)))
    return [("pcb", pcb, COL["pcb_blue"]), ("usb_c", usb, COL["metal"]), ("ics", ics, COL["black"])]


@functools.lru_cache(maxsize=None)
def mt3608():
    """MT3608 boost module 36 x 17, trim-pot on top."""
    pcb = box(36, 17, 1.2)
    ind = box(7, 7, 3.2).translate((-5, 0, 1.2))
    pot = box(9.5, 4.5, 5.0).translate((9, -4.5, 1.2))
    return [("pcb", pcb, COL["pcb_blue"]), ("inductor", ind, COL["black"]), ("pot", pot, COL["tl_blue"])]


@functools.lru_cache(maxsize=None)
def slide_switch():
    """SS12F15 slide switch: body 8.6 x 3.6 x 3.6, lever 1.5 x 1.5 x 3 on +Z."""
    b = box(8.6, 3.6, 3.6)
    lever = box(1.5, 1.5, 3.0).translate((0, 0, 3.6))
    pins = box(5.6, 0.6, 3.5).translate((0, 0, -3.5))
    return [("switch", b.union(pins), COL["metal"]), ("lever", lever, COL["black"])]


@functools.lru_cache(maxsize=None)
def reg5v():
    """Optional 5 V buck-boost regulator (Pololu S7V8F5 class, 11.4 x 16.5)."""
    return [("pcb", box(16.5, 11.4, 1.0).union(box(5, 5, 2.5).translate((2, 0, 1.0))), COL["pcb_green"])]


def jst_xh2():
    return [("jst", box(7.5, 5.8, 8.0), COL["white"])]


# ------------------------------------------------------------------ small modules
MINI_PCB = (18.5, 15.0, 1.6)


@functools.lru_cache(maxsize=None)
def ir_module():
    """KY-022 class: VS1838B receiver standing at the +X edge, pins exit at -X edge horizontally."""
    l, w, t = MINI_PCB
    pcb = box(l, w, t)
    rx = box(5.5, 6.5, 7.5).translate((l / 2 - 3.5, 0, t)).union(
        cyl(5.0, 2.5, axis="X").translate((l / 2 - 0.75, 0, t + 4.5)))
    hdr = box(2.5, 7.6, 2.5).translate((-l / 2 + 1.25, 0, t)).union(
        box(6.0, 7.0, 0.64).translate((-l / 2 - 3, 0, t + 1)))
    return [("pcb", pcb, COL["black"]), ("receiver", rx, COL["black"]), ("header", hdr, COL["metal"])]


@functools.lru_cache(maxsize=None)
def buzzer_module():
    """Active buzzer module (KY-012 class) dia 12 x 9.5 buzzer."""
    l, w, t = MINI_PCB
    pcb = box(l, w, t)
    bz = cyl(12, 9.5).translate((2, 0, t))
    hdr = box(2.5, 7.6, 2.5).translate((-l / 2 + 1.25, 0, t)).union(
        box(6.0, 7.0, 0.64).translate((-l / 2 - 3, 0, t + 1)))
    return [("pcb", pcb, COL["black"]), ("buzzer", bz, COL["black"]), ("header", hdr, COL["metal"])]


@functools.lru_cache(maxsize=None)
def led_strip(n=3, pitch=1000 / 60, w=10.0):
    """WS2812B strip segment, 60 LED/m, ~50 mm active. LEDs face +Z. Solder pads at -X end."""
    L = n * pitch
    strip = box(L, w, 0.3, center=(False, True, False))
    leds = None
    for i in range(n):
        l = box(5, 5, 1.6).translate((pitch * (i + 0.5), 0, 0.3))
        leds = l if leds is None else leds.union(l)
    tape = box(L, w, 0.2, center=(False, True, False)).translate((0, 0, -0.2))
    return [("strip", strip.union(tape), COL["white"]), ("leds", leds, (0.95, 0.95, 0.7))]


@functools.lru_cache(maxsize=None)
def ball_16():
    return [("ball", cq.Workplane("XY").sphere(P.CASTER_BALL_D / 2), COL["metal"])]


def all_components():
    return {
        "REF_TT_MOTOR": tt_motor(), "REF_MG90S": mg90s(), "REF_MG90S_HORN": mg90s_horn_single(),
        "REF_HC_SR04": hcsr04(), "REF_ARDUINO_NANO": nano(), "REF_NANO_IO_SHIELD_WITH_NANO": nano_shield(),
        "REF_L9110S": l9110s(), "REF_HOLDER_18650": holder_18650(), "REF_HOLDER_4xAA": holder_4aa(),
        "REF_HOLDER_4xAAA": holder_4aaa(), "REF_TP4056_USBC": tp4056_c(), "REF_MT3608": mt3608(),
        "REF_SLIDE_SWITCH": slide_switch(), "REF_REG_5V": reg5v(), "REF_JST_XH2": jst_xh2(),
        "REF_IR_RECEIVER_KY022": ir_module(), "REF_BUZZER_KY012": buzzer_module(),
        "REF_WS2812B_3LED": led_strip(), "REF_BALL_16": ball_16(),
    }
