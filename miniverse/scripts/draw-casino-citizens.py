"""Draw the casino cast at the dimensions used by Miniverse's sprite renderer."""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


FRAME = 64
OUTPUT = Path(__file__).resolve().parents[1] / "demo/public/worlds/casino/citizens"
INK = "#17131d"
SKINS = (
    ("#f2bf9e", "#c78168", "#8d5148"),
    ("#e0a375", "#ab664e", "#70403d"),
    ("#b97752", "#874939", "#512f30"),
    ("#925940", "#653b32", "#3b252b"),
    ("#ffcfad", "#d6937d", "#9d5a58"),
)
HAIR = (
    ("#282330", "#4c414b", "#77616b"),
    ("#4d2b28", "#754130", "#ac6950"),
    ("#39232a", "#64404a", "#9b5151"),
    ("#79727e", "#b3a5a9", "#e0ccc4"),
    ("#764b36", "#ba8050", "#e5aa65"),
)
BLACK = ("#2b2838", "#454150", "#635968")
WINE = ("#68203b", "#a03852", "#cb5a69")
TROUSERS = ("#292532", "#343144", "#524658")
CREAM = "#ead9c5"
GOLD = "#e7bb72"


@dataclass(frozen=True)
class Person:
    name: str
    skin: int
    hair: int
    cut: str
    detail: str = ""
    look: str = "tux"
    hat: str = ""


STAFF = (
    Person("iris", 2, 0, "bun", "stud"),
    Person("leo", 0, 1, "swept", "beard"),
    Person("mina", 3, 0, "curls", "glasses"),
    Person("gael", 1, 3, "short", "moustache"),
    Person("alma", 4, 2, "bob", "stud"),
    Person("hugo", 2, 0, "shaved", "beard"),
)
VISITORS = (
    Person("ada", 2, 0, "braid", "stud", "dress"),
    Person("bruno", 4, 1, "swept", "beard", "suit"),
    Person("celia", 0, 4, "bob", "", "tux"),
    Person("dario", 3, 0, "shaved", "glasses", "blazer"),
    Person("elena", 4, 2, "bun", "stud", "dress"),
    Person("felix", 1, 3, "short", "moustache", "tux"),
    Person("gala", 3, 0, "curls", "stud", "suit"),
    Person("hector", 2, 0, "short", "beard", "blazer"),
    Person("ines", 0, 3, "bob", "glasses", "dress"),
    Person("joel", 4, 4, "swept", "", "suit"),
    Person("lara", 1, 2, "braid", "stud", "tux"),
    Person("mateo", 3, 1, "curls", "moustache", "suit"),
    Person("nora", 2, 1, "bun", "glasses", "blazer"),
    Person("oscar", 0, 3, "shaved", "beard", "tux"),
    Person("amelia", 4, 0, "bob", "stud", "evening"),
    Person("biel", 1, 4, "short", "moustache", "velvet", "cap"),
    Person("carla", 3, 0, "curls", "", "wrap"),
    Person("demian", 2, 1, "swept", "beard", "sport", "fedora"),
    Person("elsa", 0, 3, "bun", "glasses", "wrap"),
    Person("ferran", 4, 2, "short", "", "sport"),
    Person("hana", 1, 0, "braid", "stud", "evening"),
    Person("jan", 3, 0, "shaved", "glasses", "velvet"),
    Person("maya", 2, 2, "curls", "stud", "wrap"),
    Person("nadim", 2, 0, "short", "beard", "velvet", "fedora"),
    Person("olivia", 4, 4, "swept", "", "evening"),
    Person("pablo", 1, 3, "swept", "glasses", "sport", "cap"),
)

STAFF_ROLES = ("personal", "seguridad", "dealer", "descanso")
DIRECTIONS = ("south", "north", "west", "east")
SEATED_VIEWS = ("north", "northeast", "east", "southeast", "south",
                "southwest", "west", "northwest", "north", "south")


def points(x, y, offsets):
    return [(x + dx, y + dy) for dx, dy in offsets]


def draw_head(draw, person, x, y, direction):
    face, shade, deep = SKINS[person.skin]
    dark, base, shine = HAIR[person.hair]
    profile = direction == "east"
    back = direction in ("north", "northeast")
    diagonal = direction in ("northeast", "southeast")
    if person.cut in ("bob", "braid", "bun"):
        tail = person.cut == "braid"
        bottom = 17 if tail else 12
        draw.rounded_rectangle((x - 11, y - 10, x + 7, y + bottom), 3, fill=dark, outline=INK)
        if tail or person.cut == "bun":
            draw.rounded_rectangle((x - 13, y - 6, x - 8, y + (16 if tail else 2)), 2, fill=base, outline=INK)

    face_outline = (
        ((-8, -9), (3, -9), (8, -4), (8, 0), (10, 2), (8, 4), (7, 8), (2, 10), (-5, 9), (-9, 4), (-10, -4))
        if profile or diagonal else
        ((-7, -9), (7, -9), (10, -4), (10, 4), (7, 8), (3, 10), (-4, 10), (-8, 7), (-10, 3), (-10, -4))
    )
    draw.polygon(points(x, y, face_outline), fill=shade, outline=INK)
    if not back:
        draw.polygon(points(x, y, ((-7, -5), (4, -7), (7, -4), (7, 1), (8, 3),
                                    (5, 7), (1, 8), (-4, 7), (-7, 4))), fill=face)
        eyes = (4,) if profile else (-3, 5) if diagonal else (-5, 4)
        for dx in eyes:
            draw.line((x + dx, y, x + dx, y + 2), fill=INK)
        mouth_x = x + (5 if profile else 2 if diagonal else 0)
        draw.line((mouth_x - 1, y + 6, mouth_x + 1, y + 6), fill=deep)
        if person.detail == "glasses":
            for dx in eyes:
                draw.rectangle((x + dx - 2, y - 1, x + dx + 2, y + 3), outline=INK)
            if len(eyes) == 2:
                draw.line((x + eyes[0] + 2, y + 1, x + eyes[1] - 2, y + 1), fill=INK)
        if person.detail in ("beard", "moustache"):
            draw.line((mouth_x - 2, y + 5, mouth_x + 2, y + 5), fill=dark, width=2)
            if person.detail == "beard":
                draw.line((mouth_x - 3, y + 7, mouth_x + 2, y + 8), fill=dark, width=2)
    if person.cut == "shaved":
        draw.line((x - 8, y - 4, x - 8, y + 2), fill=deep, width=2)
        if back:
            draw.arc((x - 9, y - 7, x + 9, y + 9), 10, 165, fill=deep, width=2)
        return

    top = -11 if person.cut in ("curls", "swept") else -9
    hem = 6 if back else 0 if profile else -2
    shape = ((-10, -5), (-7, top), (4, top), (9, -7), (9, -3),
             (4, -4), (0, -6), (-3, -2), (-7, hem), (-10, 3))
    if back:
        shape = ((-10, -5), (-7, top), (4, top), (9, -7), (10, 2), (6, 8), (-6, 8), (-10, 4))
    draw.polygon(points(x, y, shape), fill=dark, outline=INK)
    draw.line(points(x, y, ((-8, -5), (-5, top + 2), (3, top + 2), (6, -7))), fill=base, width=2)
    if person.cut == "curls":
        for offset in (-7, -3, 1, 5):
            draw.rectangle((x + offset, y - 10 + offset % 3, x + offset + 2, y - 8 + offset % 3), fill=base)
            draw.point((x + offset, y - 9 + offset % 3), fill=shine)
    elif person.cut in ("bob", "braid", "swept"):
        draw.line(points(x, y, ((-6, -7), (-3, -9), (3, -9))), fill=shine)
    if person.detail == "stud" and not back:
        draw.rectangle((x - 8, y + 4, x - 7, y + 5), fill=GOLD)


def limb(draw, path, width, palette):
    draw.line(path, width=width + 2, fill=INK, joint="curve")
    draw.line(path, width=width, fill=palette[0], joint="curve")
    draw.line([(x - 1, y) for x, y in path], width=max(1, width // 3), fill=palette[1], joint="curve")


def draw_hat(draw, hat, x, y, facing):
    profile = facing in ("east", "southeast", "northeast")
    if hat == "cap":
        draw.polygon(points(x, y, ((-10, -5), (-9, -9), (-5, -12), (4, -12), (9, -9), (10, -5))),
                     fill=WINE[0], outline=INK)
        edge = 13 if profile else 11
        draw.line((x - 10, y - 5, x + edge, y - 5), fill=INK, width=3)
        draw.line((x - 7, y - 10, x + 5, y - 10), fill=WINE[1])
    else:
        draw.rounded_rectangle((x - 8, y - 14, x + 8, y - 5), 2, fill=BLACK[0], outline=INK)
        draw.line((x - 7, y - 7, x + 7, y - 7), fill=WINE[1], width=2)
        draw.rounded_rectangle((x - 12, y - 6, x + 12, y - 3), 1, fill=BLACK[1], outline=INK)


def draw_outfit(draw, person, role, x, y, hip, direction, hands, knees, feet):
    back = direction in ("north", "northeast")
    profile = direction == "east"
    face, shade, _ = SKINS[person.skin]
    visitor = role == "cliente"
    look = person.look if visitor else ""
    red = role in ("dealer", "descanso") or look in ("dress", "suit", "wrap", "velvet")
    jacket = WINE if red else BLACK
    sleeves = BLACK if role == "dealer" else jacket
    width = 8 if profile else 11

    for (kx, ky), (fx, fy), side in zip(knees, feet, (-1, 1)):
        limb(draw, [(x + side * 4, hip - 3), (kx, ky), (fx, fy)], 6, TROUSERS)
        tip = 5 if profile else 3
        draw.rounded_rectangle((fx - 3, fy - 1, fx + tip, fy + 2), 1, fill=INK)
        draw.line((fx - 1, fy, fx + tip - 1, fy), fill="#695363")
    if look in ("dress", "evening", "wrap"):
        hem = 14 if look == "evening" else 11
        draw.polygon(points(x, hip, ((-6, -7), (6, -7), (10, hem - 3), (8, hem),
                                      (-8, hem), (-10, hem - 3))), fill=jacket[0], outline=INK)
        draw.line((x - 5, hip - 2, x - 7, hip + hem - 3), fill=jacket[1], width=2)

    for side, (hx, hy) in zip((-1, 1), hands):
        ax = x + side * (width - 1)
        limb(draw, [(ax, y + 5), ((ax + hx) // 2, (y + hy) // 2 + 4), (hx, hy - 1)], 5, sleeves)
        if role in ("dealer", "personal") or look == "tux":
            draw.line((hx - 2, hy - 3, hx + 2, hy - 3), fill=CREAM)
        draw.rounded_rectangle((hx - 2, hy - 2, hx + 2, hy + 2), 1, fill=shade, outline=INK)
        draw.point((hx, hy), fill=face)

    torso = [(x - width, y + 3), (x - 5, y), (x + 5, y), (x + width, y + 3),
             (x + width - 2, hip - 1), (x + 5, hip + 1), (x - 6, hip + 1), (x - width + 2, hip)]
    draw.polygon(torso, fill=jacket[0], outline=INK)
    draw.line((x - width + 2, y + 5, x - width + 3, hip - 2), fill=jacket[1], width=2)
    draw.line((x + width - 1, y + 5, x + width - 3, hip - 2), fill=INK)
    neck = x + (3 if profile else 1 if direction == "southeast" else 0)
    draw.rectangle((neck - 3, y - 2, neck + 3, y + 3), fill=shade, outline=INK)
    if back:
        draw.line((x, y + 3, x, hip - 1), fill=INK)
        draw.line((x - 5, y + 2, x + 4, y + 2), fill=jacket[2])
    else:
        shirt = CREAM if role in ("dealer", "personal") or look in ("tux", "sport") else BLACK[0]
        draw.polygon(points(neck, y + 2, ((-5, 0), (5, 0), (0, 11))), fill=shirt)
        draw.line(points(neck, y + 3, ((-7, 0), (-5, 5), (0, 11))), fill=jacket[2])
        draw.line((neck, y + 13, neck, hip - 2), fill=INK)
        if role == "dealer" or look == "tux":
            draw.polygon(points(neck, y + 4, ((-4, -2), (0, 0), (4, -2), (4, 2), (0, 1), (-4, 2))), fill=INK)
        if role == "personal":
            draw.line((neck, y + 4, neck, y + 9), width=2, fill=WINE[1])
        if role == "seguridad":
            draw.polygon(points(x + 5, y + 6, ((-2, -2), (2, -2), (2, 0), (0, 2), (-2, 0))), fill=GOLD)
        elif role == "personal":
            draw.line((x + 5, y + 6, x + 8, y + 6), fill=GOLD)
        elif role != "descanso":
            draw.point((neck + 2, hip - 3), fill=GOLD)
        if look == "evening":
            draw.arc((neck - 5, y - 2, neck + 5, y + 8), 0, 180, fill=GOLD)
        elif look == "wrap":
            draw.line((neck - 5, y + 2, neck + 4, hip - 2), fill=jacket[2], width=2)
            draw.line((x - 6, hip - 1, x + 6, hip - 1), fill=GOLD)
        elif look == "sport":
            draw.line((neck - 3, y + 3, neck + 4, y + 3), fill=WINE[2], width=2)
            draw.line((neck + 4, y + 4, neck + 3, y + 10), fill=WINE[1], width=2)
        elif look == "velvet":
            for dx in (-3, 4):
                for dy in (10, 14):
                    draw.point((x + dx, y + dy), fill=GOLD)


def pose(person, role, direction, frame, seated=False, machine=False):
    mirrors = {"west": "east", "northwest": "northeast", "southwest": "southeast"}
    facing = mirrors.get(direction, direction)
    sprite = Image.new("RGBA", (FRAME, FRAME))
    draw = ImageDraw.Draw(sprite)
    profile = facing == "east"
    turned = facing in ("northeast", "southeast")
    if seated:
        reach = (0, 0, 1, 3, 5, 7, 7, 6, 4, 2, 0, 0)[frame]
        front = facing in ("south", "southeast")
        x = 32 + (reach // 3 if profile or turned else 0)
        y = 31 + (reach // 3 if front else -reach // 4)
        hip = 47
        knees = [(x - 8, 49), (x + 8, 49)] if not profile else [(x + 4, 49), (x + 10, 48)]
        feet = [(kx + (4 if profile else 0), ky + 8) for kx, ky in knees]
        arm_y = y + (14 if front else 7)
        hands = [(x - 12, arm_y), (x + 12 + (reach if profile else 0),
                                  arm_y + (reach if front else -reach * (2 if machine else 1)))]
    else:
        step = (0, 1, 0, -1)[frame]
        x, y, hip = 32, 29 - abs(step), 46
        if profile:
            feet = [(x - 1 - step * 6, 60), (x + 3 + step * 6, 61)]
            hands = [(x - 5 + step * 5, 43), (x + 4 - step * 5, 44)]
        else:
            feet = [(x - 5, 60 - step * 2), (x + 5, 60 + step * 2)]
            hands = [(x - 13, 43 + step * 3), (x + 13, 43 - step * 3)]
        knees = [((x + fx) // 2, 52) for fx, _ in feet]
    draw_outfit(draw, person, role, x, y, hip, facing, hands, knees, feet)
    head_x = x + (2 if profile or turned else 0)
    draw_head(draw, person, head_x, y - 11, facing)
    if person.hat:
        draw_hat(draw, person.hat, head_x, y - 11, facing)
    return ImageOps.mirror(sprite) if facing != direction else sprite


def build_atlas(person, roles):
    movement = Image.new("RGBA", (FRAME * 4, FRAME * len(DIRECTIONS) * len(roles)))
    for outfit_index, role in enumerate(roles):
        for row, direction in enumerate(DIRECTIONS):
            for frame in range(4):
                movement.alpha_composite(pose(person, role, direction, frame),
                                         (frame * FRAME, (outfit_index * len(DIRECTIONS) + row) * FRAME))
    movement.save(OUTPUT / f"{person.name}_walk.png", optimize=True)
    if roles == ("cliente",):
        seated = Image.new("RGBA", (FRAME * 12, FRAME * len(SEATED_VIEWS)))
        for row, direction in enumerate(SEATED_VIEWS):
            for frame in range(12):
                seated.alpha_composite(pose(person, "cliente", direction, frame, seated=True, machine=row >= 8),
                                       (frame * FRAME, row * FRAME))
        seated.save(OUTPUT / f"{person.name}_seated_views.png", optimize=True)


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for character in STAFF:
        build_atlas(character, STAFF_ROLES)
    for character in VISITORS:
        build_atlas(character, ("cliente",))
