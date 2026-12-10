"""Build the C270/SG92R pan-tilt design using the FreeCAD 1.1 Python runtime."""
import json
from itertools import product
from math import radians, tan
from pathlib import Path

import FreeCAD as App
import Import
import MeshPart
import Part

V = App.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)
OUT = Path(__file__).resolve().parent
PITCH_HEIGHT = 101
PAN_LIMIT = 40
TILT_LIMIT = 35
SERVO_WIDTH = 13.2
SERVO_LONG_MIN, SERVO_LONG_MAX = -6.15, 17.65
SERVO_EARS = (-8.25, 19.75)
HORN_STATIONS = (-8, 8)
HORN_SLOT = 1.3

BASE_COLOR = (0.15, 0.19, 0.24)
FORK_COLOR = (0.13, 0.48, 0.52)
CRADLE_COLOR = (0.15, 0.60, 0.62)
STEEL = (0.64, 0.70, 0.74)
ALUMINUM = (0.82, 0.50, 0.23)
SERVO = (0.16, 0.31, 0.66)
BLACK = (0.07, 0.08, 0.10)
CAMERA = (0.24, 0.27, 0.30)

doc = App.newDocument("C270SG92Gimbal")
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
tilt.setExpression("Placement", f"placement(vector(0; 0; {PITCH_HEIGHT}); rotation(vector(1; 0; 0); Controls.TiltAngle))")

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


# Fixed base. The two open sides give access to the servo lead below the deck.
base = fuse(box(-42, 42, -35, 35, 0, 5),
            box(-35, -19, -11, 11, 4, 31),
            box(19, 35, -11, 11, 4, 31),
            cyl(30, 13, (0, 0, 30)))
base = cut(base, box(-SERVO_WIDTH/2, SERVO_WIDTH/2, SERVO_LONG_MIN, SERVO_LONG_MAX, 26, 36),
           cyl(26.13, 7.2, (0, 0, 36)),
           cyl(25.15, 3.8, (0, 0, 32.4)),
           *(cyl(1.15, 6, (0, y, 29)) for y in SERVO_EARS),
           *(cyl(2.25, 7, (x, y, -1)) for x, y in product((-33, 33), (-26, 26))),
           *(box(x-1.5, x+1.5, 19, 27, -1, 6) for x in (-6, 6)))
part(fixed, "Base", "01 固定台 / Base", base, BASE_COLOR, "01-base.stl")

part(fixed, "PanBearingOuter", "6808-2RS 外輪 / Pan bearing outer race",
     ring(26, 24.05, 7, (0, 0, 36)), STEEL)
part(pan, "PanBearingInner", "6808-2RS 内輪 / Pan bearing inner race",
     ring(21.5, 20, 7, (0, 0, 36)), STEEL)
part(fixed, "PanBearingSeal", "6808-2RS シール / Pan bearing seal",
     ring(24.05, 21.5, 6.5, (0, 0, 36.25)), BLACK)

# Servo reference geometry. Local coordinates put the lower ear face at w=0.
def servo_shapes():
    body = box(-6, 17, -6.1, 6.1, -16.9, 5.4)
    ears = cut(box(-11.5, 23, -6.1, 6.1, 0, 2.3),
               *(cyl(1.1, 4, (y, 0, -0.5)) for y in SERVO_EARS))
    return fuse(body, ears, cyl(4.6, 2.1, (0, 0, 5.3))), cyl(2.35, 2.6, (0, 0, 7.4))


def horn_shapes():
    hub = ring(4.2, 2.35, 1.4, (0, 0, 7.6))
    wing = fuse(box(-11.5, 11.5, -3.6, 3.6, 9, 10),
                cyl(4.2, 1, (0, 0, 9)))
    return cut(fuse(hub, wing), cyl(1.1, 5, (0, 0, 7)),
               *(cyl(1, 2, (y, 0, 8.5)) for y in HORN_STATIONS))


def oriented(shape, placement):
    copy = shape.copy()
    copy.Placement = placement.multiply(copy.Placement)
    return copy


pan_mount = App.Placement(V(0, 0, 32.4), App.Rotation(Z, 90))
# Local u -> +Y, v -> -Z, w -> -X.
tilt_mount = App.Placement(V(58, 0, PITCH_HEIGHT), App.Rotation(Y, -Z, -X, "ZXY"))
tilt_horn_mount = App.Placement(V(58, 0, 0), tilt_mount.Rotation)
servo_body, servo_shaft = servo_shapes()
part(fixed, "PanServo", "SG92R パンサーボ / Pan servo",
     oriented(servo_body, pan_mount), SERVO)
part(fixed, "PanShaft", "パン・スプライン / Pan spline reference",
     oriented(servo_shaft, pan_mount), STEEL)
part(pan, "PanHorn", "金属ホーン / Pan aluminum horn",
     oriented(horn_shapes(), pan_mount), ALUMINUM)

# Printed turntable and fork. The pilot contacts the inner race shoulder only.
right = [(-18,48),(18,48),(24,70),(25,91),(25,112),(-14,112),(-16,91),(-16,72)]
left = [(-18,48),(18,48),(14,68),(11,86),(11,109),(-11,109),(-12,86),(-15,65)]
fork = fuse(box(-64,64,-18,18,45,50),
            prism_x(-64,-58,left), prism_x(58,64,right),
            ring(21.3, 15, 2.1, (0, 0, 43)),
            ring(19.9, 15, 4.25, (0, 0, 39)),
            ring(19.9, 18.65, 3.1, (0, 0, 36)),
            cyl(13, 2.8, (0, 0, 42.4)),
            prism_x(50,59,[(-17,49),(17,49),(15,56),(-15,56)]),
            prism_x(-59,-50,[(-17,49),(17,49),(15,56),(-15,56)]))
fork = cut(fork, cyl(4.2, 8.7, (0, 0, 41.9)),
           *(slot_z(0, y, 41.9, 9.1, 1.15, HORN_SLOT) for y in HORN_STATIONS),
           box(57.5,65,SERVO_LONG_MIN,SERVO_LONG_MAX,
               PITCH_HEIGHT-SERVO_WIDTH/2,PITCH_HEIGHT+SERVO_WIDTH/2),
           *(cyl(1.15, 8, (57, y, PITCH_HEIGHT), X) for y in SERVO_EARS),
           cyl(6.6, 6, (-65, 0, PITCH_HEIGHT), X),
           cyl(4.65, 2, (-59.1, 0, PITCH_HEIGHT), X),
           *(box(x-1.5,x+1.5,10,15,44,51) for x in (-22,22)))
part(pan, "Fork", "02 パンフォーク / Pan fork", fork, FORK_COLOR, "02-pan-fork.stl")
part(pan, "TiltServo", "SG92R チルトサーボ / Tilt servo",
     oriented(servo_body, tilt_mount), SERVO)
part(pan, "TiltShaft", "チルト・スプライン / Tilt spline reference",
     oriented(servo_shaft, tilt_mount), STEEL)
part(tilt, "TiltHorn", "金属ホーン / Tilt aluminum horn",
     oriented(horn_shapes(), tilt_horn_mount), ALUMINUM)
part(pan, "TiltBearingOuter", "624-2RS 外輪 / Tilt bearing outer race",
     ring(6.5, 5.15, 5, (-64,0,PITCH_HEIGHT), X), STEEL)
part(tilt, "TiltBearingInner", "624-2RS 内輪 / Tilt bearing inner race",
     ring(3.1, 2, 5, (-64,0,0), X), STEEL)
part(pan, "TiltBearingSeal", "624-2RS シール / Tilt bearing seal",
     ring(5.15, 3.1, 4.6, (-63.8,0,PITCH_HEIGHT), X), BLACK)

# Tilt cradle. Its origin is the output shaft, with the lens facing -Y.
cheek = [(-8,-33),(15,-33),(14,-22),(13,-9),(13,9),(-13,9),(-13,-9),(-7,-23)]
cradle = fuse(box(-48,48,-8,15,-33,-28),
              prism_x(42,48,cheek), prism_x(-48,-42,cheek),
              prism_x(-23.5,23.5,[(1.65,-29.4),(7.15,-29.4),(7.15,-7.4),(2.85,-7.4),(1.65,-10.2)]))
cradle = cut(cradle, cyl(4.15, 8, (41.5,0,0), X),
             *(slot_x(41.5, y, 0, 8, 1.15, HORN_SLOT) for y in HORN_STATIONS),
             cyl(2.0, 5.6, (-48.1,0,0), X),
             cyl(1.65, 3, (-42.7,0,0), X),
             *(box(x-1.5,x+1.5,0.7,8,-25,-14) for x in (-20,20)),
             *(box(x-1.5,x+1.5,9,13,-34,-27) for x in (25,32)))
part(tilt, "Cradle", "03 C270 クリップ受け / Tilt cradle", cradle, CRADLE_COLOR, "03-tilt-cradle.stl")
part(tilt, "ShoulderScrew", "Ø4×16 M3 金属軸 / Shoulder screw",
     fuse(cyl(3.5,3,(-67,0,0),X),
          cyl(2,16.05,(-64.03,0,0),X),
          cyl(1.48,7.04,(-48.04,0,0),X)), STEEL)
part(tilt, "PivotSpacer", "Ø4×Ø6×11 スペーサー / Pivot spacer",
     ring(3,2.05,11,(-59,0,0),X), STEEL)
part(tilt, "PivotInsert", "M3 熱圧入インサート / Heat-set insert",
     ring(2,1.48,5,(-48,0,0),X), ALUMINUM)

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
part(tilt, "CameraBody", "C270 筐体 / Camera envelope", camera_body, CAMERA)
part(tilt, "CameraFace", "C270 フロントパネル / Camera face",
     round_case(68.8,26.6,1.05,9.2,-16.8), BLACK)
part(tilt, "LensRim", "レンズ枠 / Lens rim", ring(7.24,5.33,1.2,(-15.5,-18,7),Y), CAMERA)
part(tilt, "LensGlass", "C270 レンズ / Lens", cyl(5.33,0.56,(-15.5,-18.43,7),Y), (0.12,0.22,0.29))
part(tilt, "CameraLED", "C270 LED", cyl(1.15,0.35,(-26.3,-17.12,7),Y), (0.38,0.70,0.42))
for index, x in enumerate((11.5,14,16.5), 1):
    part(tilt, f"Mic{index}", f"C270 マイク穴 {index}", cyl(0.46,0.15,(x,-16.95,8.5),Y), CAMERA)
clip = fuse(cyl(5.07,33,(-16.5,-2.5,-6.5),X),
            box(-16.5,16.5,-1.1,1.65,-18.5,-5.5),
            box(-16,16,7.15,10.9,-20.05,-5.55),
            box(-15,15,7.15,9.85,-22.4,-17.2),
            box(-16,16,0.0,9.0,-7.35,-5.55))
part(tilt, "CameraClip", "C270 純正クリップ / Stock clip envelope", clip, CAMERA)
part(tilt, "CableBoot", "C270 USB ブーツ / Cable boot reference",
     cyl(2.6,6,(30, -1.3, 7.4),X), BLACK)


def interference(a, b):
    ab, bb = a.BoundBox, b.BoundBox
    if not ab.intersect(bb):
        return 0
    return a.common(b).Volume


def check():
    """Sweep the independent joints, then sample both joints for the camera sightline."""
    fixed_names = ("Base", "PanBearingOuter", "PanBearingSeal", "PanServo")
    pan_names = ("Fork", "TiltServo", "TiltBearingOuter", "TiltBearingSeal")
    tilt_names = ("Cradle", "TiltHorn", "TiltBearingInner", "ShoulderScrew",
                  "PivotSpacer", "CameraBody", "CameraFace", "LensRim", "LensGlass",
                  "CameraClip", "CableBoot")
    shapes = {obj.Name: obj.Shape for group in (fixed, pan, tilt)
              for obj in group.Group if obj.TypeId == "Part::Feature"}
    # The cradle shares contact planes with the stock clip and horn.
    for receiver in ("CameraBody", "CameraClip", "TiltHorn", "ShoulderScrew"):
        volume = interference(shapes["Cradle"], shapes[receiver])
        assert volume < 0.001, (receiver, volume)
    angles = {"Pan": list(range(-PAN_LIMIT, PAN_LIMIT+1)), "Tilt": list(range(-TILT_LIMIT, TILT_LIMIT+1))}
    report = {"checked_deg": {"pan": [-PAN_LIMIT, PAN_LIMIT], "tilt": [-TILT_LIMIT, TILT_LIMIT]},
              "collision_sweep_step_deg": 1, "pan_poses": len(angles["Pan"]),
              "tilt_poses": len(angles["Tilt"])}
    peak_interference = 0
    for angle in angles["Pan"]:
        motion = App.Placement(V(),App.Rotation(Z,angle))
        for moving, stationary in product(("Fork","PanBearingInner","PanHorn"),fixed_names):
            volume = interference(oriented(shapes[moving],motion),shapes[stationary])
            peak_interference = max(peak_interference, volume)
            assert volume < 0.001,(angle,moving,stationary,volume)
    for angle in angles["Tilt"]:
        motion = App.Placement(V(0,0,PITCH_HEIGHT),App.Rotation(X,angle))
        for moving, stationary in product(tilt_names, pan_names):
            volume = interference(oriented(shapes[moving],motion),shapes[stationary])
            peak_interference = max(peak_interference, volume)
            assert volume < 0.001,(angle,moving,stationary,volume)
    # The upper stage always clears the top of the fixed base even when both axes move.
    min_upper_z = min(oriented(shapes[name], App.Placement(V(0,0,PITCH_HEIGHT),App.Rotation(X,angle))).BoundBox.ZMin
                      for angle, name in product(angles["Tilt"], tilt_names))
    highest_fixed_z = max(shapes[name].BoundBox.ZMax for name in fixed_names)
    assert min_upper_z > highest_fixed_z
    report["tilt_to_fixed_vertical_margin_mm"] = round(min_upper_z-highest_fixed_z,3)
    report["max_interference_mm3"] = round(peak_interference,6)
    rays = 0
    lens = V(-15.5,-18.6,7)
    # Conservative rectangular envelope around the published 55 degree diagonal FOV.
    amplitudes = [tan(radians(27.5))*i/3 for i in range(-3,4)]
    for p, t in product((-PAN_LIMIT,0,PAN_LIMIT),(-TILT_LIMIT,0,TILT_LIMIT)):
        yaw = App.Placement(V(), App.Rotation(Z,p))
        pitch = yaw.multiply(App.Placement(V(0,0,PITCH_HEIGHT), App.Rotation(X,t)))
        blockers = [shapes["Base"], oriented(shapes["Fork"],yaw), oriented(shapes["TiltServo"],yaw),
                    *(oriented(shapes[name],pitch) for name in ("Cradle","CameraClip","TiltHorn","CableBoot"))]
        for u,v in product(amplitudes,amplitudes):
            start = pitch.multVec(lens)
            end = pitch.multVec(lens+V(u,-1,v)*300)
            ray = Part.makeLine(start,end)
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
for feature, filename in printed:
    shape = feature.Shape.copy()
    shape.translate(V(0,0,-shape.BoundBox.ZMin))
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.08, AngularDeflection=0.12, Relative=False)
    assert mesh.isSolid(), f"{filename}: open mesh"
    mesh.write(str(OUT/filename))
    print(filename, mesh.CountFacets, flush=True)
doc.recompute()
doc.saveAs(str(OUT/"C270-SG92-Gimbal.FCStd"))
Import.export([fixed,pan], str(OUT/"C270-SG92-Gimbal.step"))
export_preview()




