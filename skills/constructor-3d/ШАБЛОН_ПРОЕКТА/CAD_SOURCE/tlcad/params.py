"""All dimensions of the project, mm.  Global frame: X = forward, Y = left, Z = up.  Change sizes here, not in STL."""

# ---------------------------------------------------------------- printing
BED = (330.0, 320.0, 325.0)    # largest printer; each plate has its own printer in project.py
MAX_PIECES = 60                # guard, keep the real count as low as the rules allow
OVERHANG_DEG = 40.0            # faces flatter than this (from horizontal) count as overhang
BRIDGE_MAX = 15.0              # a downward patch narrower than this prints as a bridge

# ---------------------------------------------------------------- shared (used by util.py and components.py, bought parts)
EDGE_R = 1.5
CASTER_BALL_D = 16.0
TT_GB_THK = 18.8
TT_W = 22.5
TT_L = 64.2
TT_SHAFT_FROM_END = 11.2
TT_TAB_L = 5.0
TT_TAB_HOLE_D = 2.8
TT_HOLE_FROM_END = 31.8
TT_HOLE_SPACING = 17.5
TT_HOLE_D = 3.0
TT_SHAFT_D = 5.4
TT_SHAFT_FLAT = 3.6
TT_SHAFT_LEN = 7.9
TT_COLLAR_D = 7.2
TT_COLLAR_L = 1.1
TT_SHAFT_HOLE_D = 1.9
TT_MOTOR_END_L = 4.0

# ---------------------------------------------------------------- demo product: a box on a base
HALF_X, HALF_Y = 60.0, 40.0    # inner faces of the panels are half + 0.5
FLOOR_T = 3.0
SKIRT = 10.0                   # the skirt under the floor gives room for the feet of the pins
WALL_T = 3.0                   # every panel has this thickness, relief starts above it
WALL_H = 60.0                  # underside of the lid above the floor
GROOVE = 1.2                   # the tops of the walls sit in this groove under the lid
RELIEF = 0.8
PIN_ZC = 30.0
