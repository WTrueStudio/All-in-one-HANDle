"""Shared poses and drawing routines for seated casino characters."""

from dataclasses import dataclass
from math import ceil, floor, hypot
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps


FRAME = 64
HIP = (32, 47)
ASSETS = Path(__file__).resolve().parents[1] / "demo/public/universal_assets/citizens"

Point = tuple[float, float]


@dataclass(frozen=True)
class Arm:
    shoulder: Point
    elbow: Point
    wrist: Point
    reach_elbow: Point
    reach_wrist: Point


@dataclass(frozen=True)
class View:
    head: Point
    lean: Point
    left: Arm
    right: Arm
    knees: tuple[Point, Point]
    ankles: tuple[Point, Point]
    active_arm: int


# The diagonal views turn the shoulders, hips and feet as well as the head.
# The atlas uses screen directions. The three west-facing views mirror the east-facing rig.
VIEWS = {
    "norte": View(
        (32, 21), (0, -3),
        Arm((23, 33), (17, 41), (17, 34), (17, 38), (18, 32)),
        Arm((41, 33), (47, 41), (47, 34), (47, 34), (47, 24)),
        ((22, 43), (42, 43)), ((23, 53), (41, 53)), 1,
    ),
    "noreste": View(
        (35, 21), (3, -2),
        Arm((25, 30), (23, 36), (30, 30), (25, 34), (33, 28)),
        Arm((39, 36), (43, 41), (48, 37), (47, 35), (54, 29)),
        ((35, 40), (44, 44)), ((38, 51), (44, 55)), 1,
    ),
    "este": View(
        (32, 21), (4, -1),
        Arm((35, 32), (33, 42), (39, 45), (34, 43), (41, 45)),
        Arm((27, 34), (29, 42), (39, 43), (35, 39), (49, 38)),
        ((40, 47), (43, 44)), ((41, 56), (45, 53)), 1,
    ),
    "sureste": View(
        (33, 21), (3, 1),
        Arm((24, 34), (23, 43), (33, 47), (30, 45), (46, 49)),
        Arm((39, 31), (44, 37), (45, 44), (45, 39), (46, 46)),
        ((31, 51), (46, 48)), ((32, 57), (46, 55)), 0,
    ),
    "sur": View(
        (32, 21), (0, 2),
        Arm((23, 33), (19, 42), (23, 48), (22, 43), (25, 49)),
        Arm((41, 33), (45, 42), (41, 48), (45, 44), (39, 54)),
        ((22, 51), (42, 51)), ((22, 57), (42, 57)), 1,
    ),
}

MACHINE_ARMS = {
    "norte": (
        Arm((23, 33), (17, 41), (18, 35), (17, 38), (19, 33)),
        Arm((41, 33), (47, 41), (46, 35), (48, 30), (47, 19)),
    ),
    "sur": (
        Arm((23, 33), (19, 42), (23, 47), (21, 44), (25, 50)),
        Arm((41, 33), (45, 42), (41, 47), (43, 45), (37, 54)),
    ),
}


@dataclass(frozen=True)
class Gesture:
    lean: float
    reach: float
    fingers: float


# Lean, reach and fingers have separate timing. The wrist leads on the way out,
# then the elbow and shoulder fold back before the fingers fully relax.
BET = (
    Gesture(0, 0, 0.25), Gesture(0.16, 0.08, 0.1),
    Gesture(0.38, 0.27, 0), Gesture(0.67, 0.58, 0),
    Gesture(0.94, 0.88, 0.12), Gesture(1, 1, 0.45),
    Gesture(1, 0.98, 1), Gesture(0.78, 0.80, 0.92),
    Gesture(0.52, 0.55, 0.62), Gesture(0.23, 0.28, 0.42),
    Gesture(0.06, 0.08, 0.28), Gesture(0, 0, 0.25),
)
PRESS = (
    Gesture(0, 0, 0.08), Gesture(0.07, 0.03, 0),
    Gesture(0.22, 0.16, 0.16), Gesture(0.47, 0.42, 0.48),
    Gesture(0.75, 0.67, 0.9), Gesture(0.93, 0.92, 1),
    Gesture(1, 1, 1), Gesture(0.88, 0.84, 0.7),
    Gesture(0.64, 0.64, 0.32), Gesture(0.34, 0.36, 0.12),
    Gesture(0.12, 0.14, 0), Gesture(0, 0, 0.08),
)


def shift(point: Point, x: float = 0, y: float = 0) -> Point:
    return point[0] + x, point[1] + y


def between(a: Point, b: Point, fraction: float) -> Point:
    return a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction


def unit(a: Point, b: Point) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = hypot(dx, dy)
    return dx / length, dy / length


@dataclass(frozen=True)
class Patch:
    image: Image.Image
    anchor: Point

    def place(self, canvas, at):
        x = round(at[0] - self.anchor[0])
        y = round(at[1] - self.anchor[1])
        canvas.alpha_composite(self.image, (x, y))


@dataclass(frozen=True)
class UpperBody:
    image: Image.Image
    neck_y: float
    hem_y: float

    def weight(self, y: float) -> float:
        return min(1, max(0, (self.hem_y - y) / (self.hem_y - self.neck_y)))

    def pose(self, dx: float, dy: float) -> Image.Image:
        """Bend a single head-to-waist texture around the seat."""
        posed = Image.new("RGBA", (FRAME, FRAME))
        neck_y = self.neck_y + dy
        left, top, right, bottom = self.image.getbbox()
        for y in range(max(0, floor(top + min(dy, 0))), bottom):
            if y <= neck_y:
                source_y = y - dy
            else:
                stretch = (y - self.hem_y) * (self.hem_y - self.neck_y)
                source_y = self.hem_y + stretch / (self.hem_y - neck_y)
            sample_y = round(source_y)
            if top <= sample_y < bottom:
                row = self.image.crop((left, sample_y, right, sample_y + 1))
                posed.paste(row, (left + round(dx * self.weight(source_y)), y))
        return posed


@dataclass(frozen=True)
class Costume:
    upper: UpperBody
    sleeves: tuple[Image.Image, Image.Image]
    jeans: tuple[Image.Image, Image.Image]
    shoe: Patch
    sleeve_scale: float = 1
    trouser_scale: float = 1


def paint_limb(canvas, texture, points, widths, outline, *, tucked_at_hip=False):
    """Wrap one fabric strip along the two bones, including the bending joint."""
    bones = []
    total_length = 0
    for start, end, r0, r1 in zip(points, points[1:], widths, widths[1:]):
        length = hypot(end[0] - start[0], end[1] - start[1])
        bones.append((start, unit(start, end), r0, r1, length, total_length))
        total_length += length
    pixels = canvas.load()
    texels = texture.load()
    margin = max(widths)
    xs, ys = zip(*points)
    for y in range(max(0, floor(min(ys) - margin)), min(FRAME, ceil(max(ys) + margin) + 1)):
        for x in range(max(0, floor(min(xs) - margin)), min(FRAME, ceil(max(xs) + margin) + 1)):
            closest = 1.0
            uv = None
            for (sx, sy), (dx, dy), r0, r1, length, offset in bones:
                along = (x - sx) * dx + (y - sy) * dy
                if offset > 0 and along > length:
                    continue
                if tucked_at_hip and offset == 0 and along < -1:
                    continue
                projection = max(0, min(length, along))
                fraction = projection / length
                radius = r0 + (r1 - r0) * fraction
                sideways = (x - sx) * dy - (y - sy) * dx
                distance = hypot(sideways, along - projection) / radius
                if distance < closest:
                    closest = distance
                    uv = (sideways / radius, (offset + projection) / total_length, radius)
            if uv is None:
                continue
            across, lengthwise, radius = uv
            tx = round((across + 1) * (texture.width - 1) / 2)
            ty = round(lengthwise * (texture.height - 1))
            if (1 - closest) * radius < 0.65:
                pixels[x, y] = (*outline, 255)
            else:
                pixels[x, y] = texels[tx, ty]


def paint_hand(canvas, elbow, wrist, fingers, pressing, colors):
    # The thumb and fingers change shape as the forearm reaches and releases.
    dx, dy = unit(elbow, wrist)
    outline, skin, light = colors
    extension = 0.6
    if pressing:
        extension = 1.6
    length = 3.2 + fingers * extension
    contour = ((-1.6, -2), (-2.4, 0.4), (-2.2, 2.4), (-1.1, length),
               (0.25, length), (1.25, 2.8), (2.4, 2.4), (2.6, 1.3),
               (1.6, 0.5), (1.6, -2))
    highlight = ((-1.4, 0.5), (-1.4, 2), (-0.8, length - 0.5),
                 (-0.2, length - 0.65), (0.7, 1.4))
    draw = ImageDraw.Draw(canvas)
    for shape, fill, border in ((contour, skin, outline), (highlight, light, None)):
        points = []
        for x, y in shape:
            px = round(wrist[0] + x * dy + y * dx)
            py = round(wrist[1] - x * dx + y * dy)
            points.append((px, py))
        draw.polygon(points, fill=fill, outline=border)


def draw_legs(canvas, view, direction, costume, outline, dx, lean):
    near = 0
    if direction in ("norte", "noreste"):
        near = 1
    scale = costume.trouser_scale
    widths = (4.5 * scale, 3.9 * scale, 2.6 * scale)
    for index in (1 - near, near):
        hip = shift(HIP, 8 * index - 4, -2)
        knee = shift(view.knees[index], dx * 0.24)
        jeans = costume.jeans[1]
        if index == near:
            knee = shift(knee, 0, lean)
            jeans = costume.jeans[0]
        ankle = view.ankles[index]
        costume.shoe.place(canvas, ankle)
        paint_limb(canvas, jeans, (hip, knee, ankle), widths, outline,
                   tucked_at_hip=direction == "este" and index == near)


def draw_frame(direction, gesture, costume, hand_colors, outline, machine):
    view = VIEWS[direction]
    dx = view.lean[0] * gesture.lean
    dy = view.lean[1] * gesture.lean
    canvas = Image.new("RGBA", (FRAME, FRAME))
    draw_legs(canvas, view, direction, costume, outline, dx, gesture.lean)
    active = view.active_arm
    arms = (view.left, view.right)
    if machine:
        arms = MACHINE_ARMS[direction]

    def draw_arm(target, index):
        pose = arms[index]
        weight = costume.upper.weight(pose.shoulder[1])
        shoulder = shift(pose.shoulder, dx * weight, dy * weight)
        if index == active:
            reach = gesture.reach
            fingers = gesture.fingers
            if direction not in ("sur", "este"):
                shoulder = shift(shoulder, 0, -reach * 1.5)
        else:
            reach = gesture.lean * 0.55
            fingers = 0.25
            if direction == "este":
                shoulder = shift(shoulder, -4, 2)
        elbow = between(pose.elbow, pose.reach_elbow, reach)
        wrist = between(pose.wrist, pose.reach_wrist, reach)
        paint_hand(target, elbow, wrist, fingers, machine and index == active, hand_colors)
        scale = costume.sleeve_scale
        widths = (3.4 * scale, 2.8 * scale, 2.2 * scale)
        paint_limb(target, costume.sleeves[index], (shoulder, elbow, wrist), widths, outline)

    if direction != "sur":
        draw_arm(canvas, 1 - active)
    if direction == "norte":
        draw_arm(canvas, active)

    upper = costume.upper.pose(dx, dy)
    canvas.alpha_composite(upper)
    if direction != "norte":
        near_arms = Image.new("RGBA", (FRAME, FRAME))
        if direction == "sur":
            draw_arm(near_arms, 1 - active)
        draw_arm(near_arms, active)
        # A sleeve can occlude the chest, while the face stays in front of it.
        upper_occlusion = upper.getchannel("A")
        neck_y = round(costume.upper.neck_y + dy)
        upper_occlusion.paste(0, (0, neck_y + 1, FRAME, FRAME))
        near_arms.putalpha(ImageChops.multiply(near_arms.getchannel("A"), ImageChops.invert(upper_occlusion)))
        canvas.alpha_composite(near_arms)
    return canvas


def seated_atlas(costumes, hand_colors, outline, finish=None):
    """Match the eight table views and two machine views in people/seats.ts."""
    rows = (
        ("norte", False), ("noreste", False), ("este", False), ("sureste", False),
        ("sur", False), ("sureste", True), ("este", True), ("noreste", True),
        ("norte", False), ("sur", False),
    )
    assert len(BET) == len(PRESS) == 12, "Each seated animation needs 12 frames"
    atlas = Image.new("RGBA", (FRAME * len(BET), FRAME * len(rows)))
    for row, (direction, mirror) in enumerate(rows):
        gestures = BET
        machine = row >= 8
        if machine:
            gestures = PRESS
        costume = costumes[direction]
        if mirror and direction == "este" and "oeste" in costumes:
            # Some characters have a separate left profile for asymmetric clothing.
            costume = costumes["oeste"]
        for col, gesture in enumerate(gestures):
            frame = draw_frame(direction, gesture, costume, hand_colors, outline, machine)
            if finish is not None:
                finish(frame)
            if mirror:
                frame = ImageOps.mirror(frame)
            atlas.paste(frame, (col * FRAME, row * FRAME))
    return atlas
