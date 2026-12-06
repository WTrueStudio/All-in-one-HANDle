"""Pose the original casino citizens for each seat, using Pillow."""

import argparse
from dataclasses import dataclass
from math import ceil, floor, hypot
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps


FRAME = 64
HIP = (32, 47)
ASSETS = Path(__file__).resolve().parents[1] / "demo/public/universal_assets/citizens"
CHARACTERS = ("morty", "dexter", "nova", "rio")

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
        x, y = (round(value - pivot) for value, pivot in zip(at, self.anchor))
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
            source_y = y - dy if y <= neck_y else self.hem_y + (
                (y - self.hem_y) * (self.hem_y - self.neck_y) / (self.hem_y - neck_y)
            )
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


def read_frame(sheet, row, col=0):
    x, y = col * FRAME, row * FRAME
    return sheet.crop((x, y, x + FRAME, y + FRAME))


def extract(sprite, box, polygon=None):
    if polygon is None:
        return sprite.crop(box)
    masked = sprite.copy()
    mask = Image.new("L", sprite.size)
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    masked.putalpha(ImageChops.multiply(sprite.getchannel("A"), mask))
    return masked.crop(box)


def patch(sprite, box, anchor, polygon=None):
    left, top, _, _ = box
    return Patch(extract(sprite, box, polygon), (anchor[0] - left, anchor[1] - top))


def fabric_strip(sprite, start, end):
    """Sample across an original sleeve or trouser leg, away from empty pixels."""
    rows = end[1] - start[1] + 1
    strip = Image.new("RGBA", (5, rows))
    for row in range(rows):
        x, y = between(start, end, row / (rows - 1))
        samples = [sprite.getpixel((round(x) + dx, round(y))) for dx in range(-2, 3)]
        opaque = [index for index, rgba in enumerate(samples) if rgba[3] >= 180]
        for col in range(strip.width):
            color = samples[min(opaque, key=lambda index: abs(index - col))]
            strip.putpixel((col, row), (*color[:3], 255))
    return strip


@dataclass(frozen=True)
class SpriteCut:
    source: str
    bounds: tuple[int, int, int, int]
    anchor: Point = (0, 0)
    contour: tuple[Point, ...] | None = None


@dataclass(frozen=True)
class FabricCut:
    source: str
    start: Point
    end: Point


@dataclass(frozen=True)
class CitizenArt:
    heads: dict[str, SpriteCut]
    tops: dict[str, SpriteCut]
    front_sleeves: tuple[FabricCut, FabricCut]
    back_sleeves: tuple[FabricCut, FabricCut]
    profile_sleeve: FabricCut
    front_trousers: tuple[FabricCut, FabricCut]
    profile_trousers: tuple[FabricCut, FabricCut]
    shoes: dict[str, SpriteCut]
    hand_samples: tuple[Point, Point, Point]
    outline_sample: Point
    hem: int
    sleeve_scale: float
    trouser_scale: float
    diagonal_column: int = 0
    reflect_diagonal_source: bool = False
    outline_source: str = "right"


# The crops follow each original model's hair, neckline and garment seams.
CITIZEN_ART = {
    "morty": CitizenArt(
        heads={
            "sur": SpriteCut("front", (20, 8, 41, 31), (31, 20),
                              ((20, 8), (41, 8), (41, 23), (36, 27), (34, 30),
                               (28, 30), (25, 27), (21, 24), (20, 20))),
            "norte": SpriteCut("working", (22, 17, 42, 38), (31, 28),
                                ((22, 17), (41, 17), (41, 33), (37, 37), (25, 37), (22, 33))),
            "este": SpriteCut("right", (21, 9, 43, 34), (32, 21),
                               ((21, 9), (42, 9), (42, 24), (39, 28), (36, 30),
                                (34, 33), (25, 33), (21, 31))),
            "oeste": SpriteCut("left", (20, 9, 42, 34), (31, 21),
                                ((20, 9), (41, 9), (41, 21), (41, 28), (40, 32),
                                 (36, 33), (30, 33), (26, 31), (23, 28), (20, 24))),
            "sureste": SpriteCut("diagonal", (22, 9, 44, 30), (32, 21),
                                  ((22, 9), (43, 9), (43, 23), (39, 26), (35, 28),
                                   (29, 29), (24, 26), (22, 23))),
        },
        tops={
            "sur": SpriteCut("front", (22, 27, 40, 45), contour=(
                (25, 27), (36, 27), (39, 31), (37, 37), (37, 43), (34, 44), (25, 44), (23, 42), (24, 37), (22, 32))),
            "norte": SpriteCut("working", (21, 36, 42, 61), contour=(
                (25, 36), (37, 36), (41, 40), (40, 48), (41, 55),
                (39, 59), (36, 60), (26, 60), (23, 58), (21, 53), (22, 43))),
            "este": SpriteCut("right", (21, 27, 37, 47), contour=(
                (25, 27), (33, 27), (34, 30), (36, 33), (36, 43),
                (34, 45), (29, 46), (24, 44), (25, 35), (22, 32), (21, 30))),
            "sureste": SpriteCut("diagonal", (22, 25, 41, 48), contour=(
                (25, 25), (37, 25), (40, 31), (38, 37), (39, 43),
                (36, 46), (25, 46), (23, 43), (24, 36), (22, 31))),
        },
        front_sleeves=(FabricCut("front", (24, 32), (21, 42)), FabricCut("front", (39, 32), (42, 43))),
        back_sleeves=(FabricCut("back", (24, 32), (19, 44)), FabricCut("back", (38, 32), (43, 44))),
        profile_sleeve=FabricCut("right", (27, 33), (24, 45)),
        front_trousers=(FabricCut("front", (27, 46), (27, 58)), FabricCut("front", (35, 46), (34, 53))),
        profile_trousers=(FabricCut("right", (31, 46), (35, 58)), FabricCut("right", (28, 47), (27, 56))),
        shoes={
            "sur": SpriteCut("front", (23, 59, 31, 64), (27, 60),
                             ((24, 59), (30, 59), (30, 63), (23, 63), (23, 61))),
            "norte": SpriteCut("back", (23, 58, 33, 64), (28, 59),
                               ((25, 58), (31, 58), (32, 62), (30, 63), (24, 63), (23, 61))),
            "este": SpriteCut("right", (33, 59, 43, 64), (36, 60), ((34, 59), (37, 59), (42, 61), (42, 63), (34, 63))),
        },
        hand_samples=((28, 47), (26, 46), (24, 46)),
        outline_sample=(29, 9),
        hem=3, sleeve_scale=1, trouser_scale=1, reflect_diagonal_source=True, outline_source="front",
    ),
    "dexter": CitizenArt(
        heads={
            "sur": SpriteCut("front", (23, 9, 41, 29), (32, 20),
                              ((23, 9), (40, 9), (40, 22), (36, 27), (32, 28), (27, 26), (23, 22))),
            "norte": SpriteCut("working", (22, 14, 41, 33), (31, 24),
                                ((22, 14), (40, 14), (40, 28), (36, 32), (25, 32), (22, 28))),
            "este": SpriteCut("right", (24, 9, 42, 31), (32, 20),
                               ((24, 9), (41, 9), (41, 24), (36, 28), (34, 30), (26, 30), (24, 25))),
            "oeste": SpriteCut("left", (23, 10, 41, 31), (32, 21),
                                ((23, 10), (40, 10), (40, 26), (37, 30), (28, 30), (23, 25))),
            "sureste": SpriteCut("diagonal", (23, 9, 41, 29), (32, 21),
                                  ((23, 9), (40, 9), (40, 24), (35, 28), (27, 28), (23, 24))),
        },
        tops={
            "sur": SpriteCut("front", (22, 24, 41, 46), contour=(
                (26, 24), (37, 24), (40, 29), (38, 35), (38, 43), (35, 45), (26, 45), (25, 40), (25, 34), (22, 29))),
            "norte": SpriteCut("working", (21, 30, 43, 56), contour=(
                (26, 30), (36, 30), (40, 35), (40, 42), (39, 51), (37, 55), (26, 55), (23, 52), (23, 42), (22, 36))),
            "este": SpriteCut("right", (24, 24, 38, 46), contour=(
                (27, 24), (35, 25), (37, 29), (36, 38), (37, 44), (33, 45), (26, 44), (24, 39))),
            "sureste": SpriteCut("diagonal", (22, 24, 41, 46), contour=(
                (27, 24), (37, 24), (40, 29), (38, 36), (39, 43), (35, 45), (26, 45), (25, 38), (24, 32))),
        },
        front_sleeves=(FabricCut("front", (23, 30), (21, 43)), FabricCut("front", (40, 30), (42, 43))),
        back_sleeves=(FabricCut("back", (23, 30), (21, 43)), FabricCut("back", (40, 30), (42, 43))),
        profile_sleeve=FabricCut("right", (28, 30), (28, 44)),
        front_trousers=(FabricCut("front", (29, 46), (29, 58)), FabricCut("front", (35, 46), (35, 53))),
        profile_trousers=(FabricCut("right", (32, 47), (37, 58)), FabricCut("right", (29, 47), (22, 56))),
        shoes={
            "sur": SpriteCut("front", (26, 58, 33, 64), (29, 60), ((28, 58), (32, 59), (32, 63), (26, 63))),
            "norte": SpriteCut("back", (25, 59, 32, 64), (28, 61)),
            "este": SpriteCut("right", (34, 58, 45, 64), (37, 60), ((35, 58), (40, 59), (44, 60), (44, 63), (35, 63))),
        },
        hand_samples=((26, 47), (29, 47), (28, 47)),
        outline_sample=(26, 43),
        hem=2, sleeve_scale=0.93, trouser_scale=0.93, diagonal_column=1,
    ),
    "nova": CitizenArt(
        heads={
            "sur": SpriteCut("front", (17, 9, 44, 30), (31, 20),
                              ((17, 9), (43, 9), (43, 27), (36, 28), (33, 29), (28, 29), (25, 28), (17, 28))),
            "norte": SpriteCut("back", (18, 9, 44, 29), (31, 19),
                                ((18, 9), (43, 9), (43, 26), (37, 28), (25, 28), (18, 26))),
            "noreste": SpriteCut("working", (16, 20, 42, 43), (30, 31),
                                  ((16, 20), (41, 20), (41, 37), (38, 41), (32, 42), (22, 42), (16, 38))),
            "este": SpriteCut("right", (17, 10, 43, 33), (32, 21),
                               ((17, 10), (42, 10), (42, 23), (39, 27), (36, 31), (31, 32), (27, 31), (17, 28))),
            "oeste": SpriteCut("left", (20, 10, 45, 33), (32, 21),
                                ((20, 10), (44, 10), (44, 28), (37, 30), (35, 32), (28, 32), (25, 29), (20, 25))),
            "sureste": SpriteCut("diagonal", (18, 10, 45, 33), (32, 20),
                                  ((18, 10), (44, 10), (44, 30), (36, 32), (28, 32), (18, 30))),
        },
        tops={
            "sur": SpriteCut("front", (22, 26, 43, 45), contour=(
                (24, 26), (38, 26), (41, 32), (38, 36), (40, 43), (37, 44), (26, 44), (24, 43), (25, 37), (22, 33))),
            "norte": SpriteCut("back", (21, 26, 42, 46), contour=(
                (23, 26), (39, 26), (41, 31), (37, 36), (39, 42), (34, 44), (26, 45), (22, 43), (24, 36), (21, 31))),
            "noreste": SpriteCut("working", (19, 39, 37, 58), contour=(
                (22, 39), (35, 39), (36, 44), (34, 49), (34, 54), (31, 57), (22, 56), (20, 53), (19, 45))),
            "este": SpriteCut("right", (23, 28, 39, 47), contour=(
                (27, 28), (36, 28), (38, 33), (37, 39), (36, 44), (30, 46), (25, 46), (24, 41), (23, 34))),
            "sureste": SpriteCut("diagonal", (21, 26, 42, 46), contour=(
                (24, 26), (39, 26), (41, 32), (37, 36), (38, 43), (34, 45), (27, 45), (25, 42), (25, 36), (22, 32))),
        },
        front_sleeves=(FabricCut("front", (24, 30), (22, 45)), FabricCut("front", (38, 31), (42, 44))),
        back_sleeves=(FabricCut("back", (24, 29), (21, 44)), FabricCut("back", (38, 29), (42, 44))),
        profile_sleeve=FabricCut("right", (26, 32), (23, 44)),
        front_trousers=(FabricCut("front", (29, 42), (30, 58)), FabricCut("front", (35, 42), (35, 57))),
        profile_trousers=(FabricCut("right", (32, 44), (37, 57)), FabricCut("right", (31, 45), (23, 57))),
        shoes={
            "sur": SpriteCut("front", (32, 58, 39, 64), (35, 60), ((33, 58), (37, 58), (38, 63), (32, 63))),
            "norte": SpriteCut("back", (27, 58, 33, 64), (29, 60)),
            "este": SpriteCut("right", (34, 58, 45, 64), (37, 60), ((35, 58), (39, 59), (44, 59), (44, 63), (35, 63))),
        },
        hand_samples=((24, 47), (23, 47), (23, 45)),
        outline_sample=(26, 40),
        hem=1, sleeve_scale=0.82, trouser_scale=0.89,
    ),
    "rio": CitizenArt(
        heads={
            "sur": SpriteCut("front", (22, 9, 41, 29), (32, 20),
                              ((22, 9), (40, 9), (40, 23), (36, 27), (34, 28), (28, 28), (24, 25), (22, 22))),
            "norte": SpriteCut("working", (22, 15, 42, 35), (32, 25),
                                ((22, 15), (41, 15), (41, 30), (36, 34), (28, 34), (22, 30))),
            "este": SpriteCut("right", (23, 9, 42, 32), (32, 20),
                               ((23, 9), (41, 9), (41, 24), (37, 28), (35, 31), (26, 31), (23, 26))),
            "oeste": SpriteCut("left", (23, 8, 42, 32), (31, 20),
                                ((23, 8), (41, 8), (41, 26), (38, 30), (31, 31), (26, 28), (23, 24))),
            "sureste": SpriteCut("diagonal", (22, 9, 42, 30), (32, 20),
                                  ((22, 9), (41, 9), (41, 25), (36, 29), (28, 29), (22, 25))),
        },
        tops={
            "sur": SpriteCut("front", (22, 25, 42, 44), contour=(
                (26, 25), (37, 25), (41, 30), (38, 35), (38, 42), (35, 43), (27, 43), (24, 41), (25, 34), (22, 30))),
            "norte": SpriteCut("working", (20, 33, 44, 62), contour=(
                (26, 33), (37, 33), (43, 39), (42, 47), (40, 56), (37, 60),
                (26, 60), (23, 56), (22, 47), (20, 40))),
            "este": SpriteCut("right", (23, 24, 39, 44), contour=(
                (27, 24), (36, 25), (38, 31), (37, 39), (38, 42), (34, 43), (26, 43), (24, 37), (23, 30))),
            "sureste": SpriteCut("diagonal", (22, 24, 42, 46), contour=(
                (26, 24), (38, 24), (41, 29), (39, 36), (39, 43), (36, 45), (27, 45), (24, 41), (25, 34), (22, 29))),
        },
        front_sleeves=(FabricCut("front", (23, 29), (21, 41)), FabricCut("front", (40, 29), (42, 41))),
        back_sleeves=(FabricCut("back", (23, 29), (21, 41)), FabricCut("back", (40, 29), (42, 41))),
        profile_sleeve=FabricCut("right", (27, 29), (25, 42)),
        front_trousers=(FabricCut("front", (28, 43), (28, 55)), FabricCut("front", (35, 43), (35, 54))),
        profile_trousers=(FabricCut("right", (32, 44), (36, 57)), FabricCut("right", (28, 45), (24, 56))),
        shoes={
            "sur": SpriteCut("front", (32, 58, 39, 64), (35, 60), ((33, 58), (37, 58), (38, 63), (32, 63))),
            "norte": SpriteCut("back", (26, 58, 33, 64), (29, 60)),
            "este": SpriteCut("right", (34, 58, 45, 64), (37, 60), ((35, 58), (39, 59), (44, 60), (44, 63), (34, 63))),
        },
        hand_samples=((23, 44), (24, 45), (25, 45)),
        outline_sample=(29, 43),
        hem=1, sleeve_scale=0.96, trouser_scale=0.96, reflect_diagonal_source=True,
    ),
}


def bind_upper(sprite, head, top, direction, hem, *, mirror=False, turn_back=False):
    """Fit one source silhouette to the seated neck and hips before animation."""
    mask = Image.new("L", sprite.size)
    draw = ImageDraw.Draw(mask)
    for cut in (head, top):
        if cut.contour:
            draw.polygon(cut.contour, fill=255)
        else:
            left, top_edge, right, bottom = cut.bounds
            draw.rectangle((left, top_edge, right - 1, bottom - 1), fill=255)
    source = sprite.copy()
    source.putalpha(ImageChops.multiply(sprite.getchannel("A"), mask))
    source_x, source_y = head.anchor
    waist_x = (top.bounds[0] + top.bounds[2] - 1) / 2
    if mirror:
        source = ImageOps.mirror(source)
        source_x = FRAME - 1 - source_x
        waist_x = FRAME - 1 - waist_x

    head_x, head_y = VIEWS[direction].head
    neck_source = head.bounds[3] - 1
    hem_source = top.bounds[3] - 1
    neck_y = head_y + neck_source - source_y
    hem_y = HIP[1] + hem
    texture = Image.new("RGBA", (FRAME, FRAME))
    for y in range(round(hem_y) + 1):
        above_neck = y <= neck_y
        fraction = 0 if above_neck else (y - neck_y) / (hem_y - neck_y)
        sample_y = y + source_y - head_y if above_neck else neck_source + fraction * (hem_source - neck_source)
        row = round(sample_y)
        if not 0 <= row < FRAME:
            continue
        x_offset = (head_x - source_x) * (1 - fraction) + (HIP[0] - waist_x) * fraction
        if turn_back:
            x_offset += 0.18 * (neck_source - sample_y) if above_neck else -1.5 * fraction
        texture.paste(source.crop((0, row, FRAME, row + 1)), (round(x_offset), y))
    return UpperBody(texture, neck_y, hem_y)


def add_nova_straps(sprites):
    # Her walking sprite includes the satchel strap. Retain its leather pixels
    # on the matching green fabric in the two original diagonal source poses.
    transfers = (
        ("front", "diagonal", (26, 30, 40, 43),
         ((26, 30), (30, 30), (33, 34), (38, 38), (39, 42), (35, 41), (32, 37), (27, 33)),
         (26, 33)),
        ("back", "working", (23, 29, 39, 44),
         ((35, 29), (38, 29), (36, 33), (33, 37), (29, 40), (25, 43), (23, 42), (27, 38), (32, 34)),
         (20, 43)),
    )
    for source, target, bounds, contour, (left, top) in transfers:
        strap = extract(sprites[source], bounds, contour)
        shirt = sprites[target]
        for y in range(strap.height):
            for x in range(strap.width):
                red, green, blue, alpha = strap.getpixel((x, y))
                shirt_red, shirt_green, _, shirt_alpha = shirt.getpixel((x + left, y + top))
                if alpha >= 128 and red > green > blue and shirt_alpha >= 128 and shirt_green > shirt_red:
                    shirt.putpixel((x + left, y + top), (red, green, blue, alpha))


def load_citizen_costumes(character):
    art = CITIZEN_ART[character]
    walk = Image.open(ASSETS / f"{character}_walk.png").convert("RGBA")
    actions = Image.open(ASSETS / f"{character}_actions.png").convert("RGBA")
    diagonal = read_frame(actions, 3, art.diagonal_column)
    sprites = {
        "front": read_frame(walk, 0),
        "back": read_frame(walk, 1),
        "left": read_frame(walk, 2),
        "right": read_frame(walk, 3),
        "working": read_frame(actions, 0),
        "diagonal": ImageOps.mirror(diagonal) if art.reflect_diagonal_source else diagonal,
    }
    if character == "nova":
        add_nova_straps(sprites)

    def strip(cut):
        return fabric_strip(sprites[cut.source], cut.start, cut.end)

    front_sleeves = tuple(map(strip, art.front_sleeves))
    back_sleeves = tuple(map(strip, art.back_sleeves))
    side_sleeves = (front_sleeves[1], strip(art.profile_sleeve))
    front_trousers = tuple(map(strip, art.front_trousers))
    side_trousers = tuple(map(strip, art.profile_trousers))
    shoes = {direction: patch(sprites[cut.source], cut.bounds, cut.anchor, cut.contour)
             for direction, cut in art.shoes.items()}

    def costume(direction, sleeves, trousers, shoe):
        head = art.heads.get(direction, art.heads["norte"])
        top = art.tops.get(direction, art.tops["norte"])
        pose = direction
        if direction == "oeste":
            # Use the actual left-facing source, then pose it in the canonical right-facing rig.
            pose = "este"
            right = art.tops["este"]
            left_x, top_y, right_x, bottom_y = right.bounds
            top = SpriteCut("left", (FRAME - right_x, top_y, FRAME - left_x, bottom_y),
                            contour=tuple((FRAME - 1 - x, y) for x, y in right.contour))
        if head.source != top.source:
            raise ValueError(f"{character} {direction} upper body must come from one native frame")
        upper = bind_upper(sprites[head.source], head, top, pose, art.hem,
                           mirror=direction == "oeste",
                           turn_back=direction == "noreste" and direction not in art.heads)
        return Costume(upper, sleeves, trousers, shoes[shoe], art.sleeve_scale, art.trouser_scale)

    costumes = {
        "norte": costume("norte", back_sleeves, front_trousers, "norte"),
        "noreste": costume("noreste", back_sleeves, side_trousers, "este"),
        "este": costume("este", side_sleeves, side_trousers, "este"),
        "oeste": costume("oeste", side_sleeves, side_trousers, "este"),
        "sureste": costume("sureste", front_sleeves, side_trousers, "este"),
        "sur": costume("sur", front_sleeves, front_trousers, "sur"),
    }
    hand_colors = tuple(sprites["right"].getpixel(point)[:3] for point in art.hand_samples)
    outline = sprites[art.outline_source].getpixel(art.outline_sample)[:3]
    return costumes, hand_colors, outline


def paint_limb(canvas, texture, points, widths, outline, *, tucked_at_hip=False):
    """Wrap one fabric strip along the two bones, including the bending joint."""
    joint_lengths = [hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    total_length = sum(joint_lengths)
    bones = []
    previous_length = 0
    for start, end, r0, r1, length in zip(points, points[1:], widths, widths[1:], joint_lengths):
        bones.append((start, unit(start, end), r0, r1, length, previous_length))
        previous_length += length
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
            pixels[x, y] = (*outline, 255) if (1 - closest) * radius < 0.65 else texels[tx, ty]


def paint_hand(canvas, elbow, wrist, fingers, pressing, colors):
    # The thumb and fingers change shape as the forearm reaches and releases.
    dx, dy = unit(elbow, wrist)
    outline, skin, light = colors
    length = 3.2 + fingers * (1.6 if pressing else 0.6)
    contour = ((-1.6, -2), (-2.4, 0.4), (-2.2, 2.4), (-1.1, length),
               (0.25, length), (1.25, 2.8), (2.4, 2.4), (2.6, 1.3),
               (1.6, 0.5), (1.6, -2))
    highlight = ((-1.4, 0.5), (-1.4, 2), (-0.8, length - 0.5),
                 (-0.2, length - 0.65), (0.7, 1.4))
    draw = ImageDraw.Draw(canvas)
    for shape, fill, border in ((contour, skin, outline), (highlight, light, None)):
        points = [(round(wrist[0] + x * dy + y * dx), round(wrist[1] - x * dx + y * dy))
                  for x, y in shape]
        draw.polygon(points, fill=fill, outline=border)


def draw_frame(direction, gesture, costume, hand_colors, outline, machine=False):
    view = VIEWS[direction]
    dx, dy = (axis * gesture.lean for axis in view.lean)
    support = gesture.lean * 0.55
    canvas = Image.new("RGBA", (FRAME, FRAME))
    arms = MACHINE_ARMS[direction] if machine else (view.left, view.right)
    weights = [costume.upper.weight(pose.shoulder[1]) for pose in arms]
    shoulders = [shift(pose.shoulder, dx * weight, dy * weight) for pose, weight in zip(arms, weights)]
    active = view.active_arm
    if direction not in ("sur", "este"):
        shoulders[active] = shift(shoulders[active], 0, -gesture.reach * 1.5)

    def draw_arm(target, index):
        pose = arms[index]
        reach = gesture.reach if index == active else support
        shoulder = shoulders[index]
        if direction == "este" and index != active:
            # The far shoulder sits behind the chest in a true side view.
            shoulder = shift(shoulder, -4, 2)
        elbow = between(pose.elbow, pose.reach_elbow, reach)
        wrist = between(pose.wrist, pose.reach_wrist, reach)
        fingers = gesture.fingers if index == active else 0.25
        paint_hand(target, elbow, wrist, fingers, machine and index == active, hand_colors)
        paint_limb(target, costume.sleeves[index], (shoulder, elbow, wrist),
                   tuple(width * costume.sleeve_scale for width in (3.4, 2.8, 2.2)), outline)

    near = 1 if direction in ("norte", "noreste") else 0
    for index in (1 - near, near):
        hip = shift(HIP, -4 if index == 0 else 4, -2)
        knee = shift(view.knees[index], dx * 0.24, gesture.lean if index == near else 0)
        ankle = view.ankles[index]
        costume.shoe.place(canvas, ankle)
        # In profile the near thigh starts under the hoodie, forward of the backrest.
        paint_limb(canvas, costume.jeans[0 if index == near else 1], (hip, knee, ankle),
                   tuple(width * costume.trouser_scale for width in (4.5, 3.9, 2.6)),
                   outline, tucked_at_hip=direction == "este" and index == near)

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


def build_atlas(character):
    # Keep the row order in sync with seatedRows in demo/src/seatedPreview.ts.
    rows = (("norte", False), ("noreste", False), ("este", False), ("sureste", False),
            ("sur", False), ("sureste", True), ("este", True), ("noreste", True),
            ("norte", False), ("sur", False))
    costumes, hand_colors, outline = load_citizen_costumes(character)
    atlas = Image.new("RGBA", (FRAME * len(BET), FRAME * len(rows)))
    for row, (direction, mirror) in enumerate(rows):
        machine = row >= 8
        costume = costumes["oeste" if direction == "este" and mirror else direction]
        for col, gesture in enumerate(PRESS if machine else BET):
            frame = draw_frame(direction, gesture, costume, hand_colors, outline, machine)
            if mirror:
                frame = ImageOps.mirror(frame)
            atlas.paste(frame, (col * FRAME, row * FRAME))

    atlas.save(ASSETS / f"{character}_seated_views.png", optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character", nargs="?", choices=CHARACTERS,
                        help="Generate one citizen, or omit to generate all four.")
    args = parser.parse_args()
    for character in (args.character,) if args.character else CHARACTERS:
        build_atlas(character)
