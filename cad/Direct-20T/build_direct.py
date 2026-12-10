"""Build the C270/MG92B pan-tilt design using the FreeCAD 1.1 Python runtime."""
import json
from itertools import product
from argparse import ArgumentParser
from math import cos, pi, radians, sin, tan
from pathlib import Path

import FreeCAD as App
import Import
import MeshPart
import Part

V = App.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
VROT = App.Rotation()
OUT = Path(__file__).resolve().parent
parser = ArgumentParser(description="Generate a bearing-free MG92B/C270 gimbal")
parser.add_argument("--fit", type=Path, help="Measured round-horn dimensions in JSON")
args = parser.parse_args()
fit = json.loads(args.fit.read_text(encoding="utf-8")) if args.fit else None
PITCH_HEIGHT = 71
PAN_LIMIT, TILT_LIMIT = 40, 35
SERVO_WIDTH = 13.0
SERVO_LONG_MIN, SERVO_LONG_MAX = -6.25, 17.85
SERVO_EARS = (-8.3, 19.7)
# These provisional values reserve space in the layout. No horn mounting
# holes or manufacturing exports are generated without measurements.
HORN_FACE = fit["face_from_ear_mm"] if fit else 12.5
HORN_RADIUS = fit["outside_diameter_mm"]/2 if fit else 11.5
HORN_THICKNESS = fit["thickness_mm"] if fit else 2.6
HORN_DISC = fit.get("disc_thickness_mm", 2.5) if fit else 2.5
HORN_HUB_RADIUS = fit.get("hub_diameter_mm", 9)/2 if fit else 4.5
SPLINE_TEETH = fit.get("spline_teeth", 20) if fit else 20
HORN_HOLES = fit["mounting_holes_xy_mm"] if fit else []
HORN_BOLT_RADIUS = fit["bolt_clearance_mm"]/2 if fit else 0
CENTER_TOOL = fit["center_tool_diameter_mm"]/2 if fit else 3.4
if fit:
    assert HORN_FACE > 8.4 and 0 < HORN_THICKNESS < HORN_FACE
    assert 0 < HORN_BOLT_RADIUS < HORN_RADIUS and HORN_HOLES
    assert all(CENTER_TOOL+HORN_BOLT_RADIUS < (u*u+v*v)**0.5 < HORN_RADIUS-HORN_BOLT_RADIUS
               for u,v in HORN_HOLES), "Horn mounting holes must fit between its center and edge"

PAN_FACE = 9.0
PAN_DECK = PAN_FACE+HORN_FACE
TILT_SERVO_X = 17.0
TILT_CHEEK_X = TILT_SERVO_X+HORN_FACE
CHEEK_THICKNESS = 6
TILT_OUTSIDE = TILT_CHEEK_X+CHEEK_THICKNESS
BASE_COLOR = (0.075, 0.087, 0.11)
FORK_COLOR = (0.085, 0.102, 0.13)
CRADLE_COLOR = (0.11, 0.13, 0.15)
STEEL = (0.64, 0.70, 0.74)
ALUMINUM = (0.82, 0.50, 0.23)
SERVO = (0.16, 0.31, 0.66)
BLACK = (0.07, 0.08, 0.10)
CAMERA = (0.24, 0.27, 0.30)

doc = App.newDocument("C270MG92BDirect")
controls = doc.addObject("App::FeaturePython", "Controls")
controls.Label = "角度設定 / Joint angles"
for name, low, high in (("PanAngle", -PAN_LIMIT, PAN_LIMIT), ("TiltAngle", -TILT_LIMIT, TILT_LIMIT)):
    controls.addProperty("App::PropertyAngle", name, "Motion", f"CAD checked range: {low} to {high} degrees")
    setattr(controls, name, 0)
fixed = doc.addObject("App::Part", "Fixed")
fixed.Label = "固定台 / Fixed base"
pan = doc.addObject("App::Part", "Pan")
pan.Label = "パン / Pan stage"
tilt = doc.addObject("App::Part", "Tilt")
tilt.Label = "チルト / Tilt stage"
pan.addObject(tilt)
pan.setExpression("Placement", "placement(vector(0; 0; 0); rotation(vector(0; 0; 1); Controls.PanAngle))")
tilt.setExpression("Placement", f"placement(vector(0; -12; {PITCH_HEIGHT}); rotation(vector(1; 0; 0); Controls.TiltAngle))")

groups = {}
colors = {}
printed = []


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1-x0, y1-y0, z1-z0, V(x0, y0, z0))


def cyl(radius, depth, xyz, axis=Z):
    return Part.makeCylinder(radius, depth, V(*xyz), axis)


def ring(outer, inner, depth, xyz, axis=Z):
    start = V(*xyz)
    return cyl(outer, depth, xyz, axis).cut(Part.makeCylinder(inner, depth+2, start-axis, axis))


def prism_x(x0, x1, section):
    corners = [V(x0, y, z) for y, z in section]
    return Part.Face(Part.makePolygon(corners + corners[:1])).extrude(V(x1-x0, 0, 0))


def fuse(*shapes):
    return shapes[0].multiFuse(list(shapes[1:])).removeSplitter()


def cut(shape, *tools):
    return shape.cut(list(tools)).removeSplitter()


def part(parent, name, label, shape, color, filename=None):
    assert not shape.isNull() and shape.isValid(), f"Invalid shape: {name}"
    feature = doc.addObject("Part::Feature", name)
    feature.Label = label
    parent.addObject(feature)
    feature.Shape = shape
    if feature.ViewObject:
        feature.ViewObject.ShapeColor = color
    colors[name] = color
    groups[name] = parent
    if filename:
        assert len(shape.Solids) == 1, f"{name} has {len(shape.Solids)} solids"
        printed.append((feature, filename))
    return feature


def slot_x(x, y, z, length, radius, half):
    return fuse(box(x, x+length, y-half, y+half, z-radius, z+radius),
                cyl(radius, length, (x, y-half, z), X),
                cyl(radius, length, (x, y+half, z), X))


def slot_z(x, y, z, depth, radius, half):
    return fuse(box(x-radius, x+radius, y-half, y+half, z, z+depth),
                cyl(radius, depth, (x, y-half, z)),
                cyl(radius, depth, (x, y+half, z)))


def oriented(shape, placement):
    shape = shape.copy()
    shape.Placement = placement.multiply(shape.Placement)
    return shape


def servo_shapes():
    body = box(-5.7,17.1,-6,6,-22.8,4.1)
    ears = cut(box(-11.5,23,-6,6,0,2.25),
               *(cyl(1.1,4,(u,0,-0.5)) for u in SERVO_EARS))
    return fuse(body,ears,cyl(5.55,4.2,(0,0,4))),cyl(2.38,4,(0,0,8.2))


def horn_envelope():
    """Reference envelope and approximate 20T bore; the horn is purchased metal."""
    seat = HORN_FACE-HORN_THICKNESS
    disc_bottom = HORN_FACE-HORN_DISC
    disc = cyl(HORN_RADIUS,HORN_DISC,(0,0,disc_bottom))
    hub = cyl(HORN_HUB_RADIUS,disc_bottom-seat+0.04,(0,0,seat))
    # Polygonal teeth show the requested count without implying a machining profile.
    spline = []
    for i in range(SPLINE_TEETH):
        for fraction,radius in ((0.0,2.43),(0.22,2.43),(0.44,2.73),(0.70,2.73)):
            angle = 2*pi*(i+fraction)/SPLINE_TEETH
            spline.append(V(radius*cos(angle),radius*sin(angle),seat-0.1))
    bore = Part.Face(Part.makePolygon(spline+spline[:1])).extrude(V(0,0,HORN_THICKNESS+0.2))
    return cut(fuse(disc,hub),bore,
               *(cyl(1.25,HORN_DISC+1,(u,v,disc_bottom-0.5)) for u,v in HORN_HOLES))

pan_mount = App.Placement(V(0,0,PAN_DECK),App.Rotation(Y,X,-Z,"ZXY"))
tilt_mount = App.Placement(V(TILT_SERVO_X,0,0),App.Rotation(Z,-Y,X,"ZXY"))
PIVOT = V(0,-12,PITCH_HEIGHT)
fixed_tilt_mount = App.Placement(PIVOT,VROT).multiply(tilt_mount)
body,shaft = servo_shapes()
horn = horn_envelope()

# The bottom openings give access to the pan horn's fasteners.
base = fuse(box(-28,28,-29,29,0,4),cyl(max(HORN_RADIUS+2,14),PAN_FACE-3,(0,0,3)))
base = cut(base,cyl(CENTER_TOOL,PAN_FACE+2,(0,0,-1)),
           *(cyl(2.15,6,(x,y,-1)) for x,y in product((-23,23),(-24,24))),
           *(cyl(HORN_BOLT_RADIUS,PAN_FACE+2,(v,u,-1)) for u,v in HORN_HOLES),
           *(cyl(HORN_BOLT_RADIUS+1.3,4.2,(v,u,-0.2)) for u,v in HORN_HOLES))
part(fixed,"Base","01 台座 / Base",base,BASE_COLOR,"01-base.stl")
part(fixed,"PanHorn","パン・ホーン外形 / Pan horn reference",oriented(horn,pan_mount),ALUMINUM)
part(pan,"PanServo","MG92B パンサーボ / Pan servo",oriented(body,pan_mount),SERVO)
part(pan,"PanShaft","パン出力軸 / Pan shaft",oriented(shaft,pan_mount),STEEL)

# A single triangular cheek transfers tilt load to the pan platform.
z0 = PAN_DECK
side = [(-25,z0+3),(25,z0+3),(25,z0+8),(-3,63),(-5,81),(-9,85),(-20,85),
        (-21,67),(-19,46),(-25,36)]
opening = [(-14,35),(11,35),(-13,56),(-14,55)]
arm = fuse(box(-19,TILT_OUTSIDE,-24.5,25,z0,z0+5),
           prism_x(TILT_CHEEK_X,TILT_OUTSIDE,side),
           cyl(max(HORN_RADIUS,10.5),CHEEK_THICKNESS,(TILT_CHEEK_X,-12,PITCH_HEIGHT),X),
           prism_x(TILT_CHEEK_X-5,TILT_CHEEK_X+0.5,[(-22,z0+4),(22,z0+4),(18,z0+10),(-19,z0+10)]))
arm = cut(arm,prism_x(TILT_CHEEK_X-0.1,TILT_OUTSIDE+0.1,opening),
          box(-SERVO_WIDTH/2,SERVO_WIDTH/2,SERVO_LONG_MIN,SERVO_LONG_MAX,z0-0.1,z0+6),
          *(cyl(0.9,6,(0,u,z0-1)) for u in SERVO_EARS),
          cyl(CENTER_TOOL,CHEEK_THICKNESS+2,(TILT_CHEEK_X-1,-12,PITCH_HEIGHT),X),
          *(cyl(HORN_BOLT_RADIUS,CHEEK_THICKNESS+2,(TILT_CHEEK_X-1,-12-v,PITCH_HEIGHT+u),X)
            for u,v in HORN_HOLES),
          *(box(x-1.45,x+1.45,16,21,z0-0.3,z0+5.3) for x in (-12,12)))
part(pan,"Arm","02 パン台・片持ちアーム / Pan platform and arm",arm,FORK_COLOR,"02-pan-arm.stl")
part(pan,"TiltHorn","チルト・ホーン外形 / Tilt horn reference",oriented(horn,fixed_tilt_mount),ALUMINUM)
part(tilt,"TiltServo","MG92B チルトサーボ / Tilt servo",oriented(body,tilt_mount),SERVO)
part(tilt,"TiltShaft","チルト出力軸 / Tilt shaft",oriented(shaft,tilt_mount),STEEL)

# Stock C270 clip plate with an open underside around the panning servo.
CAM_SHIFT = -20.5
camera_position = App.Placement(V(0,CAM_SHIFT,0),VROT)
clip_plate = prism_x(-21.5,21.5,[(1.65,-29.4),(5.8,-29.4),(7.15,-26.4),
                               (7.15,-7.4),(2.85,-7.4),(1.65,-10.2)])
upright = [(-9.3,-31),(9.3,-31),(9.3,23),(6.5,24.5),(-6.5,24.5),(-9.3,23)]
cradle = fuse(box(-21.5,21.5,-19.8,-16.5,-32,-27.5),
              box(8,21.5,-17.5,9.3,-32,-27.5),
              oriented(clip_plate,camera_position),prism_x(11,TILT_SERVO_X,upright))
cradle = cut(cradle,box(10.8,TILT_SERVO_X+0.2,-SERVO_WIDTH/2,SERVO_WIDTH/2,SERVO_LONG_MIN,SERVO_LONG_MAX),
             *(cyl(0.9,7.5,(10.5,0,u),X) for u in SERVO_EARS),
             *(box(x-1.5,x+1.5,-20,-12,-25,-14) for x in (-19,19)),
             box(17.5,20.5,3.5,8.5,-33,-27))
part(tilt,"Cradle","03 C270クリップ受け / Camera carrier",cradle,CRADLE_COLOR,"03-camera-carrier.stl")


def camera_part(parent,name,label,shape,color):
    return part(parent,name,label,oriented(shape,camera_position),color)

# Approximate C270 shell and clip from the earlier wrist mount.
def round_case(width, height, depth, radius, y):
    x, z = width/2, height/2
    middle = box(-x+radius,x-radius,y,y+depth,7-z,7+z)
    belt = box(-x,x,y,y+depth,7-z+radius,7+z-radius)
    return fuse(middle, belt, *(cyl(radius, depth, (ix*(x-radius), y, 7+iz*(z-radius)), Y)
                                for ix, iz in product((-1,1), repeat=2)))


camera_body = round_case(72.91, 29.5, 19.5, 10.4, -15.75)
# Round the rear lower lip of the housing at the same corner as the reference clip.
camera_body = cut(camera_body, box(-37,37,0,5,-8,-7.3))
camera_part(tilt, "CameraBody", "C270 筐体 / Camera envelope", camera_body, CAMERA)
camera_part(tilt, "CameraFace", "C270 フロントパネル / Camera face",
     round_case(68.8,26.6,1.05,9.2,-16.8), BLACK)
camera_part(tilt, "LensRim", "レンズ枠 / Lens rim", ring(7.24,5.33,1.2,(-15.5,-18,7),Y), CAMERA)
camera_part(tilt, "LensGlass", "C270 レンズ / Lens", cyl(5.33,0.56,(-15.5,-18.43,7),Y), (0.12,0.22,0.29))
camera_part(tilt, "CameraLED", "C270 LED", cyl(1.15,0.35,(-26.3,-17.12,7),Y), (0.38,0.70,0.42))
for index, x in enumerate((11.5,14,16.5), 1):
    camera_part(tilt, f"Mic{index}", f"C270 マイク穴 {index}", cyl(0.46,0.15,(x,-16.95,8.5),Y), CAMERA)
clip = fuse(cyl(5.07,33,(-16.5,-2.5,-6.5),X),
            box(-16.5,16.5,-1.1,1.65,-18.5,-5.5),
            box(-16,16,7.15,10.9,-20.05,-5.55),
            box(-15,15,7.15,9.85,-22.4,-17.2),
            box(-16,16,0.0,9.0,-7.35,-5.55))
camera_part(tilt, "CameraClip", "C270 純正クリップ / Stock clip envelope", clip, CAMERA)
camera_part(tilt, "CableBoot", "C270 USB ブーツ / Cable boot reference",
     cyl(2.6,6,(30, -1.3, 7.4),X), BLACK)


def interference(a, b):
    ab, bb = a.BoundBox, b.BoundBox
    if not ab.intersect(bb):
        return 0
    return a.common(b).Volume


def check():
    """Check the moving stages, intentional mating fits, and optical clearance."""
    groups_of_names = {
        fixed: ("Base","PanHorn"),
        pan: ("Arm","PanServo","TiltHorn"),
        tilt: ("Cradle","TiltServo","CameraBody",
               "CameraFace","LensRim","LensGlass","CameraClip","CableBoot"),
    }
    shapes = {obj.Name: obj.Shape for group in groups_of_names for obj in group.Group
              if obj.TypeId == "Part::Feature"}
    for target in ("TiltServo","CameraBody","CameraClip"):
        volume = interference(shapes["Cradle"],shapes[target])
        assert volume < 0.001, ("cradle",target,volume)

    pan_angles = range(-PAN_LIMIT,PAN_LIMIT+1)
    tilt_angles = range(-TILT_LIMIT,TILT_LIMIT+1)
    pan_shapes, tilt_shapes = groups_of_names[pan], groups_of_names[tilt]
    report = {"checked_deg": {"pan": [-PAN_LIMIT,PAN_LIMIT], "tilt": [-TILT_LIMIT,TILT_LIMIT]},
              "collision_sweep_step_deg": 1, "pan_poses": len(pan_angles),
              "tilt_poses": len(tilt_angles)}
    minimum_z = float("inf")
    peak_interference = 0
    for angle in pan_angles:
        transform = App.Placement(V(),App.Rotation(Z,angle))
        for moving,stationary in product(pan_shapes,groups_of_names[fixed]):
            volume = interference(oriented(shapes[moving],transform),shapes[stationary])
            peak_interference = max(peak_interference,volume)
            assert volume < 0.001,("pan",angle,moving,stationary,volume)
    for angle in tilt_angles:
        transform = App.Placement(PIVOT,App.Rotation(X,angle))
        for moving in tilt_shapes:
            moved = oriented(shapes[moving],transform)
            minimum_z = min(minimum_z,moved.BoundBox.ZMin)
            for stationary in pan_shapes:
                volume = interference(moved,shapes[stationary])
                peak_interference = max(peak_interference,volume)
                assert volume < 0.001,("tilt",angle,moving,stationary,volume)
    clearance = minimum_z-max(shapes[name].BoundBox.ZMax for name in groups_of_names[fixed])
    assert clearance > 0
    report["tilt_to_fixed_vertical_margin_mm"] = round(clearance,3)
    report["max_interference_mm3"] = round(peak_interference,6)
    rays = 0
    lens = V(-15.5,-18.6+CAM_SHIFT,7)
    amplitudes = [tan(radians(27.5))*i/3 for i in range(-3,4)]
    for p,t in product((-PAN_LIMIT,0,PAN_LIMIT),(-TILT_LIMIT,0,TILT_LIMIT)):
        yaw = App.Placement(V(),App.Rotation(Z,p))
        pitch = yaw.multiply(App.Placement(PIVOT,App.Rotation(X,t)))
        blockers = [shapes["Base"],*(oriented(shapes[name],yaw) for name in ("Arm","PanServo")),
                    *(oriented(shapes[name],pitch) for name in ("Cradle","CameraClip","TiltServo","CableBoot"))]
        start = pitch.multVec(lens)
        for u,v in product(amplitudes,amplitudes):
            ray = Part.makeLine(start,pitch.multVec(lens+V(u,-1,v)*300))
            assert all(not shape.section(ray).Vertexes for shape in blockers),(p,t,u,v)
            rays += 1
    report["optical_rays"] = rays
    return report


def export_preview():
    objects = []
    for name, color in colors.items():
        obj = doc.getObject(name)
        shape = oriented(obj.Shape, groups[name].getGlobalPlacement())
        verts, faces = shape.tessellate(0.10)
        objects.append(dict(name=name, color=color, vertices=[list(v) for v in verts], faces=faces))
    (OUT/"preview-mesh.json").write_text(json.dumps(objects), encoding="utf-8")


doc.recompute()
report = check()
print(report, flush=True)
(OUT/"verification.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf-8")
for feature, filename in printed if fit else ():
    shape = feature.Shape.copy()
    shape.translate(V(0,0,-shape.BoundBox.ZMin))
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.08, AngularDeflection=0.12, Relative=False)
    assert mesh.isSolid(), f"{filename}: open mesh"
    mesh.write(str(OUT/filename))
    print(filename, mesh.CountFacets, flush=True)
doc.recompute()
if fit:
    doc.saveAs(str(OUT/"C270-MG92B-Direct.FCStd"))
    Import.export([fixed,pan], str(OUT/"C270-MG92B-Direct.step"))
else:
    doc.Label = "MG92B / C270 – layout pending horn measurements"
    doc.saveAs(str(OUT/"C270-MG92B-Direct-layout.FCStd"))
export_preview()

