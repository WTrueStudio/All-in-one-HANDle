"""Draw the new visitors from authored pixel shapes. Inputs are palettes and joints."""
from dataclasses import dataclass
from math import sin, tau

from PIL import Image, ImageColor, ImageDraw, ImageOps

import seated
from seated import ASSETS, FRAME


INK = "#231927"
OUTLINE = ImageColor.getrgb(INK)


@dataclass(frozen=True)
class Design:
    skin: tuple[str, str, str]
    hair: tuple[str, str, str]
    jacket: tuple[str, str, str]
    trousers: tuple[str, str, str]
    trim: str
    shoe: str
    jaw: int


DESIGNS = {
    "lucia": Design(("#b36e59", "#cf9176", "#f0b797"), ("#35283c", "#53364d", "#8d5060"),
                    ("#204858", "#2f6d79", "#4b9396"), ("#503a3d", "#795444", "#9d7660"),
                    "#d8aa60", "#64404b", 6),
    "kenji": Design(("#a87157", "#d09b76", "#f4c095"), ("#363638", "#545552", "#a49c88"),
                    ("#393d32", "#5a6547", "#899166"), ("#282832", "#424455", "#65667b"),
                    "#d5b987", "#504740", 5),
    "amina": Design(("#875042", "#b57354", "#db9869"), ("#282131", "#423047", "#674358"),
                    ("#432d48", "#6e446f", "#93658b"), ("#594950", "#826a62", "#ae8c73"),
                    "#ebc781", "#684445", 6),
    "kwame": Design(("#613b39", "#935b44", "#bb805d"), ("#28202a", "#3b2b32", "#57414a"),
                    ("#72392f", "#ac6339", "#d89755"), ("#253440", "#394f5b", "#608080"),
                    "#e6d3ac", "#593e43", 7),
}


# Original crown shapes drawn directly on the 64px sprite grid.
HAIRLINES = {
    "lucia": ((-8, -2), (-7, -6), (-4, -8), (1, -9), (5, -7), (7, -5), (7, -2),
              (5, -3), (2, -5), (0, -4), (-3, -1), (-5, 1), (-5, 5), (-8, 3)),
    "kenji": ((-7, -3), (-7, -6), (-5, -8), (-1, -9), (2, -8), (5, -8), (7, -6),
              (7, -3), (4, -4), (2, -5), (-3, -5), (-5, -3), (-6, 2), (-8, 0)),
    "amina": ((-8, -2), (-8, -5), (-6, -6), (-6, -8), (-3, -8), (-2, -9), (2, -9),
              (3, -8), (6, -8), (6, -6), (8, -5), (7, -2), (5, -3), (3, -5), (0, -4),
              (-2, -2), (-4, -1), (-5, 4), (-7, 5), (-8, 3)),
    "kwame": ((-7, -2), (-7, -6), (-5, -6), (-5, -8), (-3, -8), (-2, -9), (2, -9),
              (3, -8), (6, -8), (6, -6), (7, -5), (7, -2), (5, -3), (3, -4), (-4, -4), (-6, -2), (-7, 1)),
}


def head(draw, name, design, center, facing):
    cx, cy = center
    shade, skin, light = design.skin
    dark, hair, gleam = design.hair
    back = facing in ("norte", "noreste")
    quarter_back = facing == "noreste"
    side = facing == "este"
    diagonal = facing == "sureste"

    def coordinates(points):
        absolute = []
        for x, y in points:
            absolute.append((round(cx + x), round(cy + y)))
        return absolute

    def shape(points, color, outline=None):
        draw.polygon(coordinates(points), fill=color, outline=outline)

    def edge(points, color):
        draw.line(coordinates(points), fill=color)

    if back:
        shape(((-7, -3), (-5, -7), (-1, -8), (4, -7), (7, -4), (8, 0),
               (7, 4), (4, 7), (-4, 7), (-7, 4), (-8, 0)), shade, INK)
        if quarter_back:
            shape(((5, -5), (7, -3), (8, 1), (8, 4), (6, 6), (4, 5)), skin, INK)
        else:
            edge(((-7, 0), (-7, 3)), skin)
            edge(((7, 0), (7, 3)), skin)
        hair_back = []
        for x, y in HAIRLINES[name]:
            hair_back.append((x, y))
            if len(hair_back) > 6 and y >= -3:
                break
        if quarter_back:
            hair_back.extend(((6, 1), (5, 4)))
        else:
            hair_back.extend(((7, 2), (5, 5)))
        hair_back.extend(((3, 7), (-3, 7), (-6, 5), (-7, 2)))
        shape(hair_back, dark, INK)
        shape(((-6, -5), (-3, -7), (2, -7), (5, -6), (5, -3), (2, -1), (-2, 0), (-5, -2)), hair)
    elif side:
        shape(((-6, -4), (-3, -7), (4, -7), (6, -4), (6, 0), (8, 2), (6, 3),
               (6, 5), (4, 7), (1, 7), (-3, 5), (-6, 1)), shade, INK)
        shape(((0, -3), (3, -5), (5, -3), (5, 0), (7, 2), (5, 3), (5, 5),
               (3, 6), (1, 6), (0, 4)), light)
        shape(((-4, -1), (-2, -2), (-1, 0), (-2, 2), (-4, 2)), skin)
    elif diagonal:
        shape(((-7, -4), (-3, -7), (4, -7), (7, -4), (7, 0), (8, 2), (7, 4),
               (5, 7), (2, 8), (-2, 7), (-5, 5), (-7, 2)), skin, INK)
        shape(((-3, -4), (3, -5), (6, -3), (6, 0), (7, 2), (5, 3), (5, 5),
               (2, 7), (-1, 6), (-3, 4)), light)
    else:
        chin = 4
        if design.jaw <= 5:
            chin = 3
        shape(((-7, -4), (-4, -7), (4, -7), (7, -4), (7, 3), (chin, 7),
               (1, 8), (-2, 8), (-chin, 7), (-7, 3)), skin, INK)
        shape(((-4, -4), (4, -4), (5, -1), (4, 3), (3, 6), (0, 7),
               (-3, 6), (-5, 3), (-5, -1)), light)
        edge(((-7, 0), (-7, 2)), shade)
        edge(((7, 0), (7, 2)), shade)

    if not back:
        shape(HAIRLINES[name], dark, INK)
        shape(((-6, -5), (-4, -7), (0, -8), (4, -7), (5, -5), (1, -6),
               (-2, -5), (-4, -3)), hair)

    if name == "amina":
        for x, y in ((-6, -3), (-5, -6), (-2, -7), (1, -7), (4, -6), (-5, 0), (-4, 2)):
            shape(((x - 1, y), (x, y - 1), (x + 1, y), (x, y + 1)), hair)
            edge(((x - 1, y - 1), (x, y - 1)), gleam)
    elif name == "kwame":
        for x, y in ((-5, -6), (-3, -7), (-1, -6), (1, -7), (3, -6), (5, -6)):
            edge(((x, y), (x + 1, y - 1)), gleam)
    else:
        edge(((-5, -6), (-3, -7), (1, -7), (4, -6)), gleam)
        if name == "lucia":
            edge(((-6, -3), (-5, -4)), design.trim)
        if name == "kenji":
            edge(((-6, -3), (-6, -1)), gleam)
    if back:
        if name == "amina" and quarter_back:
            edge(((7, 3), (7, 4)), design.trim)
        return

    if name == "kwame":
        shape(((-5, 4), (-3, 5), (0, 5), (2, 5), (5, 3), (5, 5), (3, 7),
               (0, 7), (-3, 6), (-5, 5)), hair)
    if side:
        eyes = (4, )
        nose, mouth, ear_x = 5, 4, -2
    elif diagonal:
        eyes = (-1, 4)
        nose, mouth, ear_x = 2, 2, -5
    else:
        eyes = (-3, 3)
        nose, mouth, ear_x = 0, 0, -5
    for eye_x in eyes:
        edge(((eye_x - 1, -1), (eye_x + 1, -1)), dark)
        edge(((eye_x - 1, 0), (eye_x + 1, 0)), "#f6dec3")
        edge(((eye_x, 0), (eye_x, 1)), INK)
        if name == "kenji":
            edge(((eye_x - 2, -1), (eye_x - 2, 2), (eye_x + 2, 2), (eye_x + 2, -1)), "#795f4c")
    if name == "kenji" and not side:
        edge(((eyes[0]+2, 0), (eyes[1]-2, 0)), dark)
    edge(((nose, 2), (nose + 1, 3)), shade)
    lip_color = shade
    if name == "kwame":
        lip_color = "#bd785d"
    edge(((mouth - 1, 5), (mouth + 1, 5)), lip_color)
    if name == "amina":
        edge(((ear_x, 2), (ear_x, 3)), design.trim)
    elif name == "lucia":
        edge(((-4, 3), (-3, 3)), skin)


def shade_pixels(image):
    """Add subtle fixed shading clusters to authored hair and fabrics."""
    pixels = image.load()
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = pixels[x, y]
            if not a or max(r, g, b) < 56:
                continue
            cluster = ((x // 2 * 17 + y // 2 * 19 + x * y) % 9) - 4
            lighting = -2
            if x % 9 < 4 and y % 11 < 6:
                lighting = 3
            channels = []
            for value in (r, g, b):
                channels.append(min(255, max(0, value + cluster + lighting)))
            pixels[x, y] = (*channels, a)
    return image


def upper_body(name, design, facing):
    view = seated.VIEWS[facing]
    image = Image.new("RGBA", (FRAME, FRAME))
    draw = ImageDraw.Draw(image)
    cx, cy = view.head
    x0, y0 = view.left.shoulder
    x1, y1 = view.right.shoulder
    shadow, cloth, highlight = design.jacket
    hem = 49
    back = facing in ("norte", "noreste")
    side = facing == "este"
    waist_left, waist_right = 26, 37
    if side:
        waist_left = 27
    if name in ("kenji", "kwame"):
        waist_right = 38
    draw.polygon(((x0 - 1, y0), (cx - 5, cy + 8), (cx + 5, cy + 8), (x1 + 1, y1),
                   (x1, y1 + 5), (waist_right, hem - 2), (35, hem), (28, hem),
                   (waist_left, hem - 2), (x0 + 1, y0 + 5)), cloth, INK)
    draw.polygon(((x1 - 1, y1 + 1), (waist_right - 1, hem - 2), (34, hem - 2), (34, y1 + 4)), shadow)
    draw.polygon(((x0 + 2, y0 + 2), (x0 + 4, y0 + 2), (29, 42), (waist_left + 1, 44), (waist_left + 1, 38)), highlight)
    draw.polygon(((waist_left + 1, 45), (31, 46), (waist_right - 2, 44),
                   (waist_right - 2, 47), (29, 48)), shadow)

    neck_x = cx
    if side:
        neck_x += 2
    elif facing in ("sureste", "noreste"):
        neck_x += 1
    draw.polygon(((neck_x - 3, cy + 6), (neck_x + 3, cy + 6), (neck_x + 3, cy + 10),
                   (neck_x - 3, cy + 10)), design.skin[0])
    if back:
        draw.polygon(((cx - 5, cy + 9), (cx, cy + 11), (cx + 5, cy + 9), (cx + 4, cy + 12),
                       (cx, cy + 13), (cx - 4, cy + 12)), shadow, INK)
        draw.line((round(cx - 3), round(cy + 11), round(cx), round(cy + 12), round(cx + 3), round(cy + 11)),
                  fill=highlight)
        if name == "kwame":
            draw.line((28, 46, 36, 46), fill=design.trim)
    else:
        collar = cx + 1
        if side:
            collar += 2
        if name == "lucia":
            draw.polygon(((collar - 3, cy + 9), (collar + 3, cy + 10), (collar + 2, cy + 12),
                           (collar + 1, cy + 17), (collar - 1, cy + 18), (collar - 1, cy + 12)), design.trim, shadow)
            draw.line((collar, 38, collar - 1, 46), fill=shadow)
        elif name == "amina":
            draw.polygon(((collar - 4, cy + 10), (collar + 3, cy + 10), (collar, cy + 13)), design.trim, shadow)
            draw.line((collar + 4, 34, collar + 1, 39, collar - 2, 44), fill=highlight)
            draw.line((29, 45, 36, 45), fill=shadow)
        elif name == "kenji":
            draw.polygon(((collar - 4, cy + 9), (collar - 1, cy + 12), (collar, cy + 18),
                           (collar - 4, cy + 15), (collar - 3, cy + 13)), highlight, shadow)
            draw.polygon(((collar + 3, cy + 9), (collar + 4, cy + 12), (collar, cy + 17), (collar + 1, cy + 11)),
                    design.trim, shadow)
            for y in (40, 43, 46):
                draw.point((collar, y), fill=design.trim)
        else:
            draw.polygon(((collar - 4, cy + 9), (collar, cy + 12), (collar + 4, cy + 9),
                           (collar + 3, cy + 13), (collar, cy + 14), (collar - 3, cy + 12)), design.trim, shadow)
            draw.line((collar, 36, collar, 46), fill=shadow)
            draw.line((collar + 1, 37, collar + 1, 40), fill=highlight)
        draw.line((waist_left + 2, 43, waist_left + 4, 42), fill=shadow)
    head(draw, name, design, (cx, cy + 2), facing)
    return seated.UpperBody(shade_pixels(image), cy + 10, hem)


def fabric(colors, cuff=None):
    dark, mid, light = colors
    image = Image.new("RGBA", (5, 15), mid)
    draw = ImageDraw.Draw(image)
    draw.line((0, 2, 0, 8), fill=light)
    draw.line((4, 3, 4, 10), fill=dark)
    draw.line((1, 1, 1, 4, 2, 6), fill=light)
    draw.point((2, 3), fill=light)
    draw.point((1, 10), fill=light)
    draw.line((3, 7, 2, 8, 2, 10), fill=dark)
    if cuff:
        draw.line((0, 12, 4, 12), fill=dark)
        draw.line((1, 13, 3, 13), fill=cuff)
        draw.line((0, 14, 4, 14), fill=dark)
    return shade_pixels(image)


def costume(name, design, direction):
    cuff = design.jacket[0]
    if name in ("kwame", "kenji"):
        cuff = design.trim
    sleeve = fabric(design.jacket, cuff)
    denim = fabric(design.trousers)
    boot = Image.new("RGBA", (9, 6))
    draw = ImageDraw.Draw(boot)
    tip = 6
    if direction in ("este", "sureste", "noreste"):
        tip = 8
    draw.polygon(((2, 0), (6, 0), (6, 2), (tip, 3), (tip, 5), (1, 5), (0, 3)), fill=design.shoe, outline=INK)
    draw.line((2, 4, tip - 1, 4), fill=design.trousers[2])
    upper = upper_body(name, design, direction)
    shoe = seated.Patch(boot, (3, 1))
    return seated.Costume(upper, (sleeve, sleeve), (denim, denim), shoe, 0.9, 0.93)


def close_sleeve_seams(frame, shade):
    """Cover tiny enclosed cracks where the sleeve crosses the opaque jacket."""
    mask = frame.getchannel("A")
    ImageDraw.floodfill(mask, (0, 0), 128, border=255)
    pixels = frame.load()
    color = (*ImageColor.getrgb(shade), 255)
    for y in range(32, 46):
        x = 20
        while x <= 44:
            if mask.getpixel((x, y)):
                x += 1
                continue
            start = x
            while x < FRAME - 1 and mask.getpixel((x, y)) == 0:
                x += 1
            if x - start <= 3 and mask.getpixel((start - 1, y)) == 255 and mask.getpixel((x, y)) == 255:
                for seam_x in range(start, x):
                    pixels[seam_x, y] = color
    return frame


def standing(costume, design, direction, phase, talking=False):
    view = seated.VIEWS[direction]
    canvas = Image.new("RGBA", (FRAME, FRAME))
    stride = sin(phase * tau)
    side = direction == "este"
    bob = -abs(stride)
    arm_colors = (INK, *design.skin[1:])
    for index, sign in ((1, 1), (0, -1)):
        along = stride * sign
        x = 32 + sign * 4
        step = 0
        if side:
            x = 32 + sign * 2
            step = along * 4
        knee = (x + step, 53)
        ankle = (x + 2 * step, 59 - max(0, along * 4))
        costume.shoe.place(canvas, ankle)
        seated.paint_limb(canvas, costume.jeans[index], ((x, 46), knee, ankle), (4.1, 3.3, 2.4), OUTLINE)
    canvas.alpha_composite(costume.upper.pose(0, bob))
    for index, arm in enumerate((view.left, view.right)):
        sx, sy = arm.shoulder
        swing = stride
        if index == 1:
            swing = -stride
        if side:
            elbow = (sx + 3 * swing, 40)
            wrist = (elbow[0] + 3 * swing, 46 - abs(swing) * 2)
        else:
            elbow = (sx + (index * 2 - 1) * 2, 40)
            wrist = (elbow[0], 46 - abs(swing) * 2)
        if talking and index == 1:
            wrist = (elbow[0] + 4, 37)
        seated.paint_hand(canvas, elbow, wrist, 0.15, False, arm_colors)
        seated.paint_limb(canvas, costume.sleeves[index], ((sx, sy + bob), elbow, wrist),
                          (3, 2.45, 1.9), OUTLINE)
    return close_sleeve_seams(canvas, design.jacket[0])


def build(name, design):
    costumes = {}
    for direction in seated.VIEWS:
        costumes[direction] = costume(name, design, direction)

    def finish(frame):
        close_sleeve_seams(frame, design.jacket[0])

    atlas = seated.seated_atlas(costumes, (INK, *design.skin[1:]), OUTLINE, finish)
    atlas.save(ASSETS / f"{name}_seated_views.png", optimize=True)

    walk = Image.new("RGBA", (4 * FRAME, 4 * FRAME))
    actions = Image.new("RGBA", walk.size)
    idle = standing(costumes["sur"], design, "sur", 0)
    sleeping = standing(costumes["este"], design, "este", 0).transpose(Image.Transpose.ROTATE_270)
    for col in range(4):
        x = col * FRAME
        phase = col / 4
        front = standing(costumes["sur"], design, "sur", phase)
        back = standing(costumes["norte"], design, "norte", phase)
        right = standing(costumes["este"], design, "este", phase)
        walk.paste(front, (x, 0))
        walk.paste(back, (x, FRAME))
        walk.paste(ImageOps.mirror(right), (x, 2 * FRAME))
        walk.paste(right, (x, 3 * FRAME))

        talking = standing(costumes["sur"], design, "sur", phase, talking=True)
        actions.paste(atlas.crop((3 * x, 0, 3 * x + FRAME, FRAME)), (x, 0))
        actions.paste(sleeping, (x, FRAME))
        actions.paste(talking, (x, 2 * FRAME))
        actions.paste(idle, (x, 3 * FRAME))
    walk.save(ASSETS / f"{name}_walk.png", optimize=True)
    actions.save(ASSETS / f"{name}_actions.png", optimize=True)


if __name__ == "__main__":
    for name, design in DESIGNS.items():
        build(name, design)
