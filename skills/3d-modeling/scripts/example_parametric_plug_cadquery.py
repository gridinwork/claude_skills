# Blank plug for Kia Niro 2016-2021 exterior door handle small button switch (OEM 82661-G5000 / 82651-G5000)
# ESTIMATED dimensions: switch body ~30 mm long (listings: 1.18"), width ~21 mm, taken from the product photo.
# Printed in 3 size variants for a fit test. Edit L/W and re-run.
import cadquery as cq, os
out = os.path.dirname(os.path.abspath(__file__))

def plug(L, W, flange_t=1.6, step_t=1.4, stem_d=6.0, snap=0.5):
    # flange (visible outer plate, like the switch's rubber base)
    body = cq.Workplane("XY").rect(L, W).extrude(flange_t).edges("|Z").fillet(2.5)
    # raised second step (mimics original look), flat blank instead of the button
    step = cq.Workplane("XY").workplane(offset=flange_t).rect(L-5, W-5).extrude(step_t).edges("|Z").fillet(2.5)
    step = step.faces(">Z").edges().fillet(0.6)
    # insertion stem under the flange, slightly smaller, with small chamfer + snap ribs
    sl, sw = L-3.0, W-3.0
    stem = cq.Workplane("XY").rect(sl, sw).extrude(-stem_d).edges("|Z").fillet(2.0).faces("<Z").chamfer(0.8)
    rib = (cq.Workplane("XY").workplane(offset=-stem_d+1.2).rect(sl+2*snap, 4).extrude(1.2)
           .faces("<Z").chamfer(0.5))
    ribs = rib.union(rib.rotate((0,0,0),(0,0,1),90).intersect(
        cq.Workplane("XY").workplane(offset=-stem_d).rect(sl+2*snap, sw+2*snap).extrude(stem_d)))
    return body.union(step).union(stem).union(ribs)

for tag, dL, dW in (("small", -1, -1), ("nominal", 0, 0), ("large", 1, 1)):
    m = plug(30+dL, 21+dW)
    cq.exporters.export(m, os.path.join(out, f"Niro_FR_button_blank_{tag}_{30+dL}x{21+dW}.stl"))
    print(tag, "ok")
