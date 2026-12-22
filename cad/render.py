"""Pictures of the assembly for the build guide: python cad/render.py"""

from __future__ import annotations

from pathlib import Path

import build_parts as parts
import cadquery as cq
import vtk

IMAGES = Path(__file__).resolve().parents[1] / "Images"


def show(items, name: str, eye, target, zoom: float, size=(1500, 900)) -> None:
    renderer = vtk.vtkRenderer()
    renderer.SetBackground(0.93, 0.94, 0.95)
    for shape, colour, opacity in items:
        points, triangles = shape.tessellate(0.15, 0.2)
        data, cells, coords = vtk.vtkPolyData(), vtk.vtkCellArray(), vtk.vtkPoints()
        for point in points:
            coords.InsertNextPoint(*point.toTuple())
        for triangle in triangles:
            cells.InsertNextCell(3, triangle)
        data.SetPoints(coords)
        data.SetPolys(cells)
        normals = vtk.vtkPolyDataNormals()
        normals.SetInputData(data)
        normals.SetFeatureAngle(30)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(normals.GetOutputPort())
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*colour)
        actor.GetProperty().SetOpacity(opacity)
        renderer.AddActor(actor)
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetMultiSamples(8)
    window.SetSize(*size)
    window.AddRenderer(renderer)
    camera = renderer.GetActiveCamera()
    camera.SetFocalPoint(*target)
    camera.SetPosition(*eye)
    camera.SetViewUp(0, 0, 1)
    renderer.ResetCamera()
    camera.Zoom(zoom)
    renderer.ResetCameraClippingRange()
    window.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(window)
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(IMAGES / name))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()


WHITE, DARK, STEEL = (0.92, 0.94, 0.93), (0.16, 0.16, 0.18), (0.62, 0.64, 0.68)
ORANGE, BLUE = (0.93, 0.55, 0.18), (0.25, 0.5, 0.8)


def colour_of(name: str):
    if "servo" in name:
        return DARK
    if "spacer" in name:
        return BLUE
    if "ring" in name and "bearing" not in name or "cap" in name or "tool" in name:
        return ORANGE
    if "link_2" in name or "base" in name:
        return (0.35, 0.36, 0.4)
    return WHITE if "link" in name else STEEL


def joint_section() -> None:
    """The shoulder joint cut open along the servo."""
    solids = parts.arm_solids(0, 0, 90)
    names = [n for n in solids if n.startswith("shoulder")] + ["link_1"]
    keep = cq.Workplane("XY", origin=(10, 40, -50)).rect(130, 80).extrude(200)
    items = []
    for name in [*names, "base"]:
        solid = parts.base() if name == "base" else solids[name]
        items.append((solid.intersect(keep).val(), colour_of(name), 1.0))
    show(items, "cad_joint_section.png", (60, -400, 90), (10, 0, 35), 1.25)


def main() -> None:
    whole = parts.assembly()
    items = []
    for shape, _, location, colour in whole:
        items.append((shape.moved(location), colour.toTuple()[:3], 1.0))
    show(items, "cad_assembly.png", (900, -1300, 1000), (0, 0, 0), 0.95)
    arm = parts.arm_solids(0, 40, 60)
    arm["base"] = parts.base()
    show([(s.val(), colour_of(n), 1.0) for n, s in arm.items()], "cad_arm.png",
         (-300, -700, 420), (150, 100, 30), 1.4)
    head = [(arm[n].val(), colour_of(n), 1.0) for n in ("tool_head", "magnet", "link_3")]
    show(head, "cad_tool_head.png", (500, 60, -260), (0, 0, 0), 1.5)
    joint_section()


if __name__ == "__main__":
    main()
