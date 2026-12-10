"""Build the C270/MG92B pan-tilt design using the FreeCAD 1.1 Python runtime."""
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
VROT = App.Rotation()
OUT = Path(__file__).resolve().parent
PITCH_HEIGHT = 74
PAN_LIMIT = 40
TILT_LIMIT = 35
SERVO_WIDTH = 13.0
SERVO_LONG_MIN, SERVO_LONG_MAX = -6.25, 17.85
SERVO_EARS = (-8.3, 19.7)
HORN_STATIONS = (-8, 8)
FLANGE_HOLES = tuple(product((-5, 5), repeat=2))
PAN_DECK = 25.3
TILT_SERVO_X = 16.7
TILT_CHEEK_X = TILT_SERVO_X + 15.3
HORN_SLOT = 1.3

BASE_COLOR = (0.075, 0.087, 0.11)
FORK_COLOR = (0.085, 0.102, 0.13)
CRADLE_COLOR = (0.11, 0.13, 0.15)
STEEL = (0.64, 0.70, 0.74)
ALUMINUM = (0.82, 0.50, 0.23)
SERVO = (0.16, 0.31, 0.66)
BLACK = (0.07, 0.08, 0.10)
CAMERA = (0.24, 0.27, 0.30)

doc = App.newDocument("C270MG92BGimbal")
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


# The fixed pan horn sits on a short boss. The servo body turns with the fork.
base = fuse(box(-28,28,-29,29,0,4), cyl(24,10,(0,0,3)), cyl(12.4,7,(0,0,3)))
base = cut(base, cyl(13,7,(0,0,4)),
           cyl(21.13,8,(0,0,6)),
           # Rebuild the central pad after hollowing the collar.
           *(cyl(2.15,6,(x,y,-1)) for x,y in product((-23,23),(-24,24))))
base = fuse(base,cyl(12.4,7,(0,0,3)))
base = cut(base,cyl(4.1,12,(0,0,-1)),
           *(cyl(1.65,12,(x,y,-1)) for x,y in FLANGE_HOLES),
           *(cyl(2.95,2.5,(x,y,-0.2)) for x,y in FLANGE_HOLES),
           cyl(19.7,2.02,(0,0,3.99)).cut(cyl(12.45,3,(0,0,3.8))))
part(fixed,"Base","01 固定ベース / Base",base,BASE_COLOR,"01-base.stl")
part(fixed,"PanBearingOuter","6806-2RS 外輪 / Pan bearing outer race",
     ring(21,19.4,7,(0,0,6)),STEEL)
part(fixed,"PanBearingSeal","6806-2RS シール / Pan bearing seal",
     ring(19.4,16.45,6.5,(0,0,6.25)),BLACK)
part(pan,"PanBearingInner","6806-2RS 内輪 / Pan bearing inner race",
     ring(16.45,15,7,(0,0,6)),STEEL)

# The servo datum describes the bottom face of both mounting tabs.
def servo_shapes():
    # Ear underside is w=0. A=35, C=31, F=22.8 in the manufacturer drawing.
    body = box(-5.7,17.1,-6,6,-22.8,4.1)
    ears = cut(box(-11.5,23,-6,6,0,2.25),
               *(cyl(1.1,4,(u,0,-0.5)) for u in SERVO_EARS))
    top = cyl(5.55,4.2,(0,0,4.0))
    shaft = cyl(2.38,4,(0,0,8.2))
    return fuse(body,ears,top),shaft


def horn_shape():
    # Stock MG92B-compatible spline; simplified horn envelope.
    hub = ring(4.0,2.38,2.4,(0,0,8.5))
    wings = fuse(box(-11.5,11.5,-3.6,3.6,10.7,12.3),cyl(4.0,1.6,(0,0,10.7)))
    return cut(fuse(hub,wings),cyl(1.12,5,(0,0,8)),
               *(cyl(1.05,3,(u,0,10.3)) for u in HORN_STATIONS))


def flange_shape():
    # One coaxial aluminum flange couples the stock horn to each frame plate.
    # The M2 heads recess below the mounting face; the frame uses four M3 bolts.
    flange = cyl(12,3,(0,0,12.3))
    holes = [cyl(3.25,4,(0,0,12.0))]
    for x,y in FLANGE_HOLES:
        holes.append(cyl(1.25,4,(x,y,12.0)))
    for u in HORN_STATIONS:
        hole = slot_z(0,u,12.1,4,1.10,HORN_SLOT)
        recess = slot_z(0,u,13.7,2,2.0,HORN_SLOT)
        rotation = App.Placement(V(),App.Rotation(Z,90))
        holes.extend((oriented(hole,rotation),oriented(recess,rotation)))
    return cut(flange,*holes)


def oriented(shape,placement):
    copy = shape.copy()
    copy.Placement = placement.multiply(copy.Placement)
    return copy


PIVOT = V(0,-12,PITCH_HEIGHT)
pan_mount = App.Placement(V(0,0,PAN_DECK),App.Rotation(Y,X,-Z,"ZXY"))
tilt_mount = App.Placement(V(TILT_SERVO_X,0,0),App.Rotation(Z,-Y,X,"ZXY"))
pitch_horn_mount = App.Placement(PIVOT,VROT).multiply(tilt_mount)
servo_body, servo_shaft = servo_shapes()
horn = horn_shape()
part(fixed,"PanHorn","金属ホーン / Fixed pan horn",oriented(horn,pan_mount),ALUMINUM)
part(fixed,"PanFlange","アルミ円板 / Pan aluminum flange",oriented(flange_shape(),pan_mount),ALUMINUM)
part(pan,"PanServo","MG92B パンサーボ / Rotating pan servo",oriented(servo_body,pan_mount),SERVO)
part(pan,"PanShaft","パン出力軸 / Pan shaft",oriented(servo_shaft,pan_mount),STEEL)

# The sloped open cheeks follow the reference photo, with the pan servo between them.
left = [(-24,28.3),(25,28.3),(25,33),(-6,69),(-16,81),(-23,81),(-26,71),(-26,32)]
right = [(-24,28.3),(25,28.3),(25,33),(-6,69),(-8,86),(-10,88),(-23,88),(-26,76),(-26,32)]
opening = [(-15.5,35),(12,35),(-14.5,59),(-15.5,58)]
fork = fuse(box(-28.5,36,-26,25,PAN_DECK,PAN_DECK+4),
            prism_x(-28.5,-23.5,left),prism_x(32,36,right),
            cyl(7.8,6,(-29.5,-12,PITCH_HEIGHT),X),
            cyl(10.8,4,(TILT_CHEEK_X,-12,PITCH_HEIGHT),X))
collar = fuse(ring(14.9,12.9,7.05,(0,0,6)),
              ring(16.25,12.9,0.45,(0,0,13)),
              ring(20,12.9,1,(0,0,13.35)),
              ring(20,18.6,11,(0,0,14.3)),
              box(-24.7,-16.3,-10,10,19,25.3),
              box(16.3,24.7,-10,10,19,25.3))
collar_fasteners = tuple(product((-19,19),(-6,6)))
collar = cut(collar,box(-7.8,7.8,-13,24.2,20.7,25.4),*(cyl(1.95,5,(x,y,21.0)) for x,y in collar_fasteners))
part(pan,"PanCollar","04 ベアリングカラー / Pan bearing collar",collar,FORK_COLOR,"04-pan-collar.stl")
fork = cut(fork,prism_x(-30.5,-23.2,[(-30,37),(-26,37),(-20.25,46),(-20.25,92),(-30,92)]),
           prism_x(31.8,37,[(-30,37),(-26,37),(-19.95,46),(-19.95,92),(-30,92)]),
           prism_x(-29.5,-23.2,opening),prism_x(31.8,37,opening),
           box(-SERVO_WIDTH/2,SERVO_WIDTH/2,SERVO_LONG_MIN,SERVO_LONG_MAX,PAN_DECK-0.1,PAN_DECK+5),
           *(slot_z(0,u,PAN_DECK-1,6,1.15,0.45) for u in SERVO_EARS),
           *(cyl(1.65,6,(x,y,PAN_DECK-1)) for x,y in collar_fasteners),
           cyl(6.6,6,(-30.5,-12,PITCH_HEIGHT),X),
           cyl(4.65,2,(-24.6,-12,PITCH_HEIGHT),X),
           cyl(3.4,5,(31.7,-12,PITCH_HEIGHT),X),
           *(cyl(1.65,5,(31.7,-12+y,PITCH_HEIGHT+z),X) for y,z in FLANGE_HOLES),
           *(box(x-1.45,x+1.45,16,21,PAN_DECK-0.3,PAN_DECK+4.3) for x in (-13,13)))
part(pan,"Fork","02 三角フォーク / Pan fork",fork,FORK_COLOR,"02-pan-fork.stl")
part(pan,"TiltHorn","金属ホーン / Fixed tilt horn",oriented(horn,pitch_horn_mount),ALUMINUM)
part(pan,"TiltFlange","アルミ円板 / Tilt aluminum flange",oriented(flange_shape(),pitch_horn_mount),ALUMINUM)
part(pan,"TiltBearingOuter","624-2RS 外輪 / Tilt outer race",
     ring(6.5,5.15,5,(-29.5,-12,PITCH_HEIGHT),X),STEEL)
part(pan,"TiltBearingSeal","624-2RS シール / Tilt bearing seal",
     ring(5.15,3.1,4.6,(-29.3,-12,PITCH_HEIGHT),X),BLACK)
part(tilt,"TiltBearingInner","624-2RS 内輪 / Tilt inner race",
     ring(3.1,2,5,(-29.5,0,0),X),STEEL)

# The moving camera carrier holds the servo body and the stock C270 clip.
CAM_SHIFT = -20.5
camera_position = App.Placement(V(0,CAM_SHIFT,0),VROT)
clip_plate = prism_x(-21.5,21.5,[(1.65,-29.4),(5.8,-29.4),(7.15,-26.4),
                               (7.15,-7.4),(2.85,-7.4),(1.65,-10.2)])
upright = [(-9.3,-31),(9.3,-31),(9.3,23),(6.5,24.5),(-6.5,24.5),(-9.3,23)]
pivot_side = [(-8,-31),(8,-31),(7,-8),(7,8),(-7,8),(-7,-6)]
carrier = fuse(box(-21.5,21.5,-19.8,-16.5,-32,-27.5),
               box(-21.5,-8,-17.5,9.3,-32,-27.5),box(8,21.5,-17.5,9.3,-32,-27.5),
               oriented(clip_plate,camera_position),prism_x(11,TILT_SERVO_X,upright),
               prism_x(-13.5,-9.65,pivot_side),box(-13.5,-6.5,-5,5,-4.8,4.8))
carrier = cut(carrier,box(10.8,TILT_SERVO_X+0.2,-SERVO_WIDTH/2,SERVO_WIDTH/2,SERVO_LONG_MIN,SERVO_LONG_MAX),
              *(cyl(1.15,8,(10,0,u),X) for u in SERVO_EARS),
              cyl(2.0,5.6,(-13.6,0,0),X),cyl(1.65,2.0,(-8.15,0,0),X),
              *(box(x-1.5,x+1.5,-20,-12,-25,-14) for x in (-19,19)),
              *(box(x-1.45,x+1.45,3.5,8.5,-33,-27) for x in (-19,19)))
part(tilt,"Cradle","03 C270 クリップ受け / Camera carrier",carrier,CRADLE_COLOR,"03-camera-carrier.stl")
part(tilt,"TiltServo","MG92B チルトサーボ / Rotating tilt servo",oriented(servo_body,tilt_mount),SERVO)
part(tilt,"TiltShaft","チルト出力軸 / Tilt shaft",oriented(servo_shaft,tilt_mount),STEEL)
part(tilt,"ShoulderScrew","Ø4×16 M3 金属軸 / Shoulder screw",
     fuse(cyl(3.5,3,(-32.5,0,0),X),cyl(2,16.05,(-29.53,0,0),X),
          cyl(1.48,7.04,(-13.54,0,0),X)),STEEL)
part(tilt,"PivotSpacer","Ø4×Ø6×11 スペーサー / Pivot spacer",
     ring(3,2.05,11,(-24.5,0,0),X),STEEL)
part(tilt,"PivotInsert","M3 熱圧入インサート / Heat-set insert",
     ring(2,1.48,5,(-13.5,0,0),X),ALUMINUM)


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
        fixed: ("Base","PanBearingOuter","PanBearingSeal","PanHorn","PanFlange"),
        pan: ("Fork","PanCollar","PanServo","PanBearingInner","TiltHorn","TiltFlange","TiltBearingOuter","TiltBearingSeal"),
        tilt: ("Cradle","TiltServo","TiltBearingInner","ShoulderScrew","PivotSpacer","CameraBody",
               "CameraFace","LensRim","LensGlass","CameraClip","CableBoot"),
    }
    shapes = {obj.Name: obj.Shape for group in groups_of_names for obj in group.Group
              if obj.TypeId == "Part::Feature"}
    for target in ("TiltServo","CameraBody","CameraClip","ShoulderScrew"):
        volume = interference(shapes["Cradle"],shapes[target])
        assert volume < 0.001, ("cradle",target,volume)
    assert interference(shapes["TiltServo"],shapes["ShoulderScrew"]) < 0.001
    assert interference(shapes["Fork"],shapes["PanServo"]) < 0.001
    assert interference(shapes["PanCollar"],shapes["PanServo"]) < 0.001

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
        blockers = [shapes["Base"],*(oriented(shapes[name],yaw) for name in ("Fork","PanServo")),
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
for feature, filename in printed:
    shape = feature.Shape.copy()
    shape.translate(V(0,0,-shape.BoundBox.ZMin))
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.08, AngularDeflection=0.12, Relative=False)
    assert mesh.isSolid(), f"{filename}: open mesh"
    mesh.write(str(OUT/filename))
    print(filename, mesh.CountFacets, flush=True)
doc.recompute()
doc.saveAs(str(OUT/"C270-MG92B-Compact.FCStd"))
Import.export([fixed,pan], str(OUT/"C270-MG92B-Compact.step"))
flange = doc.addObject("Part::Feature", "MachinedFlange")
flange.Shape = oriented(flange_shape(),App.Placement(V(0,0,-12.3),VROT))
Import.export([flange], str(OUT/"05-aluminum-flange.step"))
export_preview()
















