"""Off-screen VTK renderer for documentation images."""
import os

import cadquery as cq
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
import numpy as np

VIEWS = {
    # camera direction (from focal point toward camera), view-up
    "iso": ((1.0, -1.1, 0.75), (0, 0, 1)),
    "iso_rear": ((-1.0, -1.1, 0.8), (0, 0, 1)),
    "iso_left": ((0.9, 1.1, 0.7), (0, 0, 1)),
    "front": ((1, 0, 0.0001), (0, 0, 1)),
    "side": ((0, -1, 0.0001), (0, 0, 1)),
    "top": ((0.0001, 0, 1), (1, 0, 0)),
    "bottom": ((0.3, -0.5, -1), (1, 0, 0)),
    "under": ((0.001, 0, -1), (1, 0, 0)),
}


def _shape(s):
    if isinstance(s, cq.Workplane):
        vals = [v for v in s.vals() if isinstance(v, cq.Shape)]
        return cq.Compound.makeCompound(vals) if len(vals) != 1 else vals[0]
    return s


def to_polydata(shape, tol=0.08, ang=0.25):
    s = _shape(shape)
    verts, tris = s.tessellate(tol, ang)
    if not tris:
        return None
    pts = np.array([(v.x, v.y, v.z) for v in verts], dtype=np.float64)
    tr = np.array(tris, dtype=np.int64)
    cells = np.hstack([np.full((len(tr), 1), 3, dtype=np.int64), tr]).ravel()
    pd = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    vp.SetData(numpy_to_vtk(pts, deep=True))
    pd.SetPoints(vp)
    ca = vtk.vtkCellArray()
    ca.SetCells(len(tr), numpy_to_vtkIdTypeArray(cells, deep=True))
    pd.SetPolys(ca)
    nm = vtk.vtkPolyDataNormals()
    nm.SetInputData(pd)
    nm.SetFeatureAngle(35)
    nm.SplittingOn()
    nm.Update()
    return nm.GetOutput()


def render(items, path, view="iso", size=(1600, 1000), title=None, zoom=1.0,
           opacity_map=None, edges=True, parallel=False, cam=None, bg=((0.96, 0.97, 0.99), (0.80, 0.85, 0.92))):
    """items: list of (shape, rgb) or (shape, rgb, opacity)."""
    ren = vtk.vtkRenderer()
    ren.SetBackground(*bg[1])
    ren.SetBackground2(*bg[0])
    ren.GradientBackgroundOn()
    for it in items:
        shape, rgb = it[0], it[1]
        op = it[2] if len(it) > 2 else 1.0
        pd = to_polydata(shape)
        if pd is None:
            continue
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(pd)
        a = vtk.vtkActor()
        a.SetMapper(m)
        pr = a.GetProperty()
        pr.SetColor(*rgb)
        pr.SetOpacity(op)
        pr.SetSpecular(0.25)
        pr.SetSpecularPower(25)
        pr.SetAmbient(0.18)
        pr.SetDiffuse(0.85)
        ren.AddActor(a)
        if edges and op > 0.5:
            fe = vtk.vtkFeatureEdges()
            fe.SetInputData(pd)
            fe.BoundaryEdgesOff()
            fe.ManifoldEdgesOff()
            fe.NonManifoldEdgesOff()
            fe.FeatureEdgesOn()
            fe.SetFeatureAngle(40)
            em = vtk.vtkPolyDataMapper()
            em.SetInputConnection(fe.GetOutputPort())
            em.ScalarVisibilityOff()
            ea = vtk.vtkActor()
            ea.SetMapper(em)
            ea.GetProperty().SetColor(*(c * 0.35 for c in rgb))
            ea.GetProperty().SetLineWidth(1.2)
            ren.AddActor(ea)
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetMultiSamples(8)
    rw.AddRenderer(ren)
    rw.SetSize(*size)
    ren.ResetCamera()
    c = ren.GetActiveCamera()
    fp = np.array(c.GetFocalPoint())
    dist = c.GetDistance()
    d, up = cam if cam else VIEWS[view]
    d = np.array(d, dtype=float)
    d /= np.linalg.norm(d)
    c.SetPosition(*(fp + d * dist))
    c.SetViewUp(*up)
    if parallel:
        c.ParallelProjectionOn()
    ren.ResetCamera()
    c.Zoom(1.15 * zoom)
    ren.ResetCameraClippingRange()
    lk = vtk.vtkLightKit()
    lk.AddLightsToRenderer(ren)
    if title:
        t = vtk.vtkTextActor()
        t.SetInput(title)
        tp = t.GetTextProperty()
        tp.SetFontSize(26)
        tp.SetColor(0.1, 0.12, 0.2)
        tp.BoldOn()
        t.SetPosition(20, size[1] - 45)
        ren.AddActor2D(t)
    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wr.SetFileName(path)
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    rw.Finalize()
    return path
