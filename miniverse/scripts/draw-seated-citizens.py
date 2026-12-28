"""Pose the original casino citizens for each seat, using Pillow."""

import argparse
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageOps

from seated import ASSETS, FRAME, HIP, VIEWS, Costume, Patch, Point, UpperBody, between, seated_atlas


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
        samples = {}
        for col in range(strip.width):
            color = sprite.getpixel((round(x) + col - 2, round(y)))
            if color[3] >= 180:
                samples[col] = color
        for col in range(strip.width):
            nearest = min(samples, key=lambda index: abs(index - col))
            color = samples[nearest]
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
        if y <= neck_y:
            fraction = 0
            sample_y = y + source_y - head_y
            turn_offset = 0.18 * (neck_source - sample_y)
        else:
            fraction = (y - neck_y) / (hem_y - neck_y)
            sample_y = neck_source + fraction * (hem_source - neck_source)
            turn_offset = -1.5 * fraction
        row = round(sample_y)
        if not 0 <= row < FRAME:
            continue
        x_offset = (head_x - source_x) * (1 - fraction) + (HIP[0] - waist_x) * fraction
        if turn_back:
            x_offset += turn_offset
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
    if art.reflect_diagonal_source:
        diagonal = ImageOps.mirror(diagonal)
    sprites = {
        "front": read_frame(walk, 0),
        "back": read_frame(walk, 1),
        "left": read_frame(walk, 2),
        "right": read_frame(walk, 3),
        "working": read_frame(actions, 0),
        "diagonal": diagonal,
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
    shoes = {}
    for direction, cut in art.shoes.items():
        shoes[direction] = patch(sprites[cut.source], cut.bounds, cut.anchor, cut.contour)

    def costume(direction, sleeves, trousers, shoe):
        head = art.heads.get(direction, art.heads["norte"])
        top = art.tops.get(direction, art.tops["norte"])
        pose = direction
        if direction == "oeste":
            # Use the actual left-facing source, then pose it in the canonical right-facing rig.
            pose = "este"
            right = art.tops["este"]
            left_x, top_y, right_x, bottom_y = right.bounds
            contour = []
            for x, y in right.contour:
                contour.append((FRAME - 1 - x, y))
            top = SpriteCut("left", (FRAME - right_x, top_y, FRAME - left_x, bottom_y),
                            contour=tuple(contour))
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
    hand_colors = []
    for point in art.hand_samples:
        hand_colors.append(sprites["right"].getpixel(point)[:3])
    outline = sprites[art.outline_source].getpixel(art.outline_sample)[:3]
    return costumes, hand_colors, outline


def build_atlas(character):
    costumes, hand_colors, outline = load_citizen_costumes(character)
    atlas = seated_atlas(costumes, hand_colors, outline)
    atlas.save(ASSETS / f"{character}_seated_views.png", optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    characters = tuple(CITIZEN_ART)
    parser.add_argument("character", nargs="?", choices=characters,
                        help="Generate one citizen, or omit to generate all four.")
    args = parser.parse_args()
    if args.character:
        characters = (args.character,)
    for character in characters:
        build_atlas(character)
