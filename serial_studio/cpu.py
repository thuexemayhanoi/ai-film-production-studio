"""Local illustrated animatics with procedural sets, characters and audio."""

import array
import hashlib
import math
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps


WIDTH, HEIGHT = 768, 432
SAMPLE_RATE = 16_000
VOICES = frozenset(('awb', 'kal', 'kal16', 'rms', 'slt'))
INK = (16, 25, 30)
CLOUD = (227, 229, 211)
SKY = (19, 34, 52)
TIDE = (32, 64, 71)
GOLD = (245, 190, 114)


def _seed(key):
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], 'big')


def _tone(first, second, balance):
    return tuple(int(a * (1 - balance) + b * balance) for a, b in zip(first, second))


def _color(value, fallback):
    if value is None:
        return fallback
    try:
        if isinstance(value, str):
            return ImageColor.getcolor(value, 'RGB')
        if len(value) == 3 and all(type(channel) is int and 0 <= channel <= 255 for channel in value):
            return tuple(value)
    except (TypeError, ValueError):
        pass
    raise ValueError(f'Invalid RGB color: {value!r}')


def _scene_palette(location, lighting):
    sky, horizon, water, light = {
        'twilight': (SKY, (110, 128, 132), TIDE, GOLD),
        'moonlight': ((12, 23, 41), (65, 97, 124), (27, 57, 75), (177, 220, 222)),
        'storm': ((24, 28, 46), (83, 100, 107), (37, 55, 67), (182, 214, 208)),
        'lantern': ((27, 33, 44), (94, 90, 82), (41, 65, 71), (254, 184, 99)),
        'dawn': ((61, 76, 107), (231, 163, 126), (87, 115, 126), (255, 226, 166)),
        'warning': ((37, 22, 38), (138, 75, 76), (62, 55, 75), (252, 117, 81)),
    }.get(lighting, (SKY, (110, 128, 132), TIDE, GOLD))
    custom = location.get('palette', {})
    if not isinstance(custom, dict):
        raise ValueError('Location palette must be a mapping')
    return tuple(_color(custom.get(key), fallback) for key, fallback in zip(
        ('sky', 'horizon', 'water', 'accent'), (sky, horizon, water, light),
    ))


def _vertical_gradient(top, bottom):
    line = Image.new('RGB', (1, HEIGHT))
    line.putdata([_tone(top, bottom, y / (HEIGHT - 1)) for y in range(HEIGHT)])
    return line.resize((WIDTH, HEIGHT))


def _exterior(draw, kind, palette, rng):
    sky, horizon, water, light = palette
    for _ in range(62):
        x, y = rng.randrange(WIDTH), rng.randrange(12, 183)
        draw.point((x, y), fill=_tone(sky, CLOUD, rng.uniform(.3, .7)))
    moon_x = 564 if kind == 'shore' else 206
    moon_y = 92 if kind == 'shore' else 78
    for radius, mix in ((70, .11), (51, .16), (37, .21), (25, .25), (17, .9)):
        draw.ellipse((moon_x - radius, moon_y - radius, moon_x + radius, moon_y + radius),
                     fill=_tone(horizon, light, mix))
    shade = _tone(sky, horizon, .28)
    distant = [(x, 220 - rng.randrange(4, 29)) for x in range(0, WIDTH + 30, 27)]
    draw.polygon(distant + [(WIDTH, 260), (0, 260)], fill=shade)
    for y in range(237, HEIGHT):
        draw.line((0, y, WIDTH, y), fill=_tone(water, INK, .57 * (y - 237) / 195))
    reflection = _tone(water, light, .29)
    for i in range(36):
        y = rng.randrange(239, 370)
        x = moon_x + rng.randrange(-90, 90)
        draw.line((x, y, x + 4 + i % 18, y), fill=reflection)
    if kind == 'tower':
        rock = _tone(water, INK, .73)
        draw.polygon([(0, 365), (155, 354), (312, 317), (578, 273), (660, 279),
                      (704, 296), (768, 303), (768, 432), (0, 432)], fill=rock)
        draw.polygon([(530, 284), (550, 112), (588, 112), (615, 289)], fill=(154, 147, 128), outline=INK)
        draw.polygon([(575, 114), (588, 112), (615, 289), (589, 289)], fill=(102, 107, 105))
        for y in (141, 152, 186, 197, 230, 241, 269):
            left = 550 - int((y - 112) * .116)
            right = 588 + int((y - 112) * .147)
            draw.line((left, y, right, y), fill=(105, 102, 94))
        draw.rectangle((560, 245, 578, 288), fill=INK)
        draw.rectangle((542, 82, 598, 115), fill=_tone(sky, light, .35), outline=INK, width=3)
        draw.rectangle((549, 89, 591, 109), fill=light, outline=INK, width=2)
        draw.line((569, 83, 569, 114), fill=INK, width=3)
        draw.polygon([(535, 85), (569, 62), (605, 85)], fill=shade, outline=INK)
        draw.line((545, 110, 599, 110), fill=INK, width=2)
        draw.line((515, 295, 628, 295), fill=_tone(rock, light, .18), width=2)
    else:
        for side, x in enumerate((82, 173, 615, 705)):
            y = 247 + side % 2 * 12
            draw.line((x, y - 55, x, y + 54), fill=INK, width=6)
            draw.line((x + 1, y - 55, x + 1, y + 50), fill=_tone(INK, light, .34), width=2)
            if side in (0, 3):
                draw.line((x, y - 54, x + 17, y - 54), fill=INK, width=3)
                draw.ellipse((x + 12, y - 59, x + 22, y - 49), fill=light, outline=INK)
        draw.polygon([(0, 308), (175, 283), (331, 310), (498, 329), (768, 320),
                      (768, 432), (0, 432)], fill=_tone(water, INK, .74))
        for i in range(11):
            x = i * 80 - 18
            draw.line((x, 393, x + 140, 333), fill=_tone(INK, water, .7), width=2)
        draw.line((0, 381, 768, 381), fill=_tone(INK, light, .22), width=2)
    for i in range(75):
        x, y = rng.randrange(WIDTH), rng.randrange(332, HEIGHT)
        draw.line((x, y, x + rng.randrange(2, 23), y), fill=_tone(INK, water, .50))


def _interior(draw, kind, palette, rng):
    sky, horizon, water, light = palette
    wall = _tone(INK, horizon, .47)
    draw.polygon([(0, 0), (115, 34), (638, 11), (768, 0), (768, 346),
                  (633, 310), (133, 310), (0, 353)], fill=wall, outline=INK)
    for x in range(14, WIDTH, 46):
        draw.line((x, 0, x, 310 + abs(x - 384) // 20), fill=_tone(wall, sky, .5), width=2)
    draw.rectangle((124, 17, 136, 317), fill=INK)
    draw.rectangle((627, 12, 641, 319), fill=INK)
    for i in range(8):
        y = 326 + i * 4 + i * i
        draw.line((0, y, WIDTH, y), fill=_tone(wall, INK, .48), width=2)
    if kind == 'stairwell':
        for i in range(12):
            x, y = 160 + 37 * i, 290 - 15 * i
            draw.polygon([(x, y), (x + 194, y - 5), (x + 196, y + 11), (x, y + 16)],
                         fill=_tone(wall, horizon, .20 + i * .024), outline=INK)
        draw.line((147, 267, 606, 75), fill=_tone(INK, light, .28), width=7)
        for i in range(7):
            x = 153 + i * 65
            draw.line((x, 280 - i * 24, x, 265 - i * 28), fill=INK, width=5)
        draw.ellipse((334, 49, 430, 144), fill=INK, outline=_tone(wall, light, .36), width=5)
        draw.ellipse((348, 63, 416, 131), fill=_tone(sky, light, .6))
        draw.line((382, 60, 382, 134), fill=INK, width=4)
    else:
        draw.rounded_rectangle((466, 45, 604, 196), radius=12, fill=INK, outline=_tone(wall, light, .35), width=6)
        draw.rounded_rectangle((476, 54, 594, 186), radius=8, fill=sky)
        draw.rectangle((476, 127, 594, 179), fill=water)
        for y in (121, 125, 141, 151, 166):
            draw.line((477, y, 593, y), fill=_tone(water, horizon, .73))
        draw.line((535, 53, 535, 189), fill=INK, width=6)
        draw.line((476, 114, 594, 114), fill=INK, width=6)
        draw.polygon([(55, 256), (250, 228), (402, 249), (385, 276), (55, 288)],
                     fill=_tone(wall, light, .25), outline=INK)
        draw.rectangle((107, 280, 125, 361), fill=INK)
        draw.rectangle((326, 279, 346, 359), fill=INK)
        _prop(draw, 'radio', 264, 248, .70, light, 0)
        draw.line((187, 0, 187, 100), fill=INK, width=4)
        draw.polygon([(163, 127), (172, 101), (201, 101), (214, 127)], fill=INK)
        draw.line((171, 127, 208, 127), fill=light, width=5)
    for _ in range(105):
        x, y = rng.randrange(WIDTH), rng.randrange(130, 411)
        draw.point((x, y), fill=_tone(wall, INK, rng.uniform(.15, .6)))


def _prop(draw, kind, x, y, scale, light, time):
    def box(left, top, right, bottom):
        return tuple(round(value) for value in (x + left * scale, y + top * scale, x + right * scale, y + bottom * scale))

    def points(coordinates):
        return [(x + a * scale, y + b * scale) for a, b in coordinates]

    line = max(1, round(scale * 2))
    dark_gold = _tone(INK, light, .55)
    if kind == 'lantern':
        draw.arc(box(-25, -84, 25, -42), 179, 361, fill=dark_gold, width=line + 2)
        draw.rounded_rectangle(box(-27, -58, 27, -3), radius=max(1, int(8 * scale)), fill=dark_gold, outline=INK, width=line)
        glow = _tone(light, CLOUD, .45 + .23 * math.sin(time * 7))
        draw.rounded_rectangle(box(-18, -50, 18, -12), radius=max(1, int(4 * scale)), fill=glow, outline=INK, width=line)
        draw.line(points([(0, -51), (0, -10)]), fill=dark_gold, width=line)
        draw.rectangle(box(-30, -12, 30, 0), fill=INK)
    if kind == 'radio':
        draw.line(points([(20, -43), (5, -85)]), fill=dark_gold, width=line)
        draw.rounded_rectangle(box(-59, -55, 58, 0), radius=max(2, int(6 * scale)), fill=(61, 76, 72), outline=INK, width=line + 2)
        draw.rectangle(box(-47, -44, 12, -25), fill=INK, outline=dark_gold, width=line)
        for mark in range(7):
            draw.line(points([(-42 + mark * 8, -38), (-42 + mark * 8, -34)]), fill=light, width=line)
        draw.ellipse(box(24, -42, 47, -19), fill=INK, outline=dark_gold, width=line)
        draw.point((x + 35 * scale, y - 30 * scale), fill=light)
        for mark in range(7):
            draw.line(points([(-45 + mark * 8, -16), (-45 + mark * 8, -9)]), fill=INK, width=line)
    if kind == 'key':
        draw.ellipse(box(-50, -47, -5, -5), fill=dark_gold, outline=INK, width=line + 1)
        draw.ellipse(box(-39, -36, -17, -15), fill=INK, outline=light, width=line)
        draw.polygon(points([(-10, -29), (52, -29), (52, -10), (43, -10), (43, -21),
                             (31, -21), (31, -12), (23, -12), (23, -23), (-10, -23)]),
                     fill=light, outline=INK, width=line)
    if kind == 'letter':
        draw.polygon(points([(-47, -6), (-57, -43), (37, -57), (53, -9), (-41, 6)]), fill=(218, 203, 163), outline=INK, width=line)
        draw.line(points([(-57, -43), (-1, -25), (37, -57)]), fill=(112, 100, 83), width=line)
        draw.ellipse(box(-10, -32, 8, -16), fill=(144, 65, 62), outline=INK, width=line)
    if kind == 'bell':
        swing = 4 * math.sin(time * 9) * math.exp(-time * .6)
        draw.line(points([(0, -120), (0, -81)]), fill=dark_gold, width=line * 2)
        draw.polygon(points([(swing - 10, -86), (swing + 10, -86), (swing + 31, -39),
                             (swing + 51, -14), (swing - 51, -14), (swing - 31, -39)]),
                     fill=dark_gold, outline=INK, width=line + 1)
        draw.line(points([(swing - 6, -76), (swing - 17, -38), (swing - 32, -20)]), fill=light, width=line)
        draw.ellipse(box(swing - 51, -21, swing + 51, -7), fill=dark_gold, outline=INK, width=line + 1)
        draw.ellipse(box(swing - 10, -15, swing + 10, 4), fill=INK, outline=dark_gold, width=line)


def _character(draw, identity, wardrobe, identifier, x, foot, size, facing, time, motion, expression, speech, light):
    palette = random.Random(_seed(identifier))
    skin = _color(identity.get('skin'), palette.choice(((203, 147, 106), (157, 107, 77), (231, 174, 131))))
    hair = _color(identity.get('hair'), (50, 39, 36))
    hair_style = identity.get('hair_style', 'short')
    accessory = identity.get('accessory')
    cloth = _color(wardrobe.get('color'), (69, 111, 115))
    skin = _tone(skin, light, .12)
    cloth = _tone(cloth, light, .12)
    shade = _tone(cloth, INK, .49)
    highlight = _tone(cloth, light, .40)
    breath = math.sin(time * 2.2 + palette.random() * math.tau)
    walk = math.sin(time * 6.4) if motion == 'walk' else 0
    lean = 5 if motion == 'listen' else 3 * math.sin(time * 1.5)
    if motion == 'recoil':
        lean = -18 * math.exp(-time * 1.4)
    if motion == 'turn':
        lean = 7 * math.tanh(time - 1)
    hip = 3 * abs(walk) + 1.3 * breath
    head_x = lean + 3.2 * facing
    edge = max(1, round(2.2 * size))

    def point(a, b):
        return (x + a * size, foot + b * size)

    def bounds(left, top, right, bottom):
        return point(left, top) + point(right, bottom)

    def polygon(points, color, outline=INK):
        draw.polygon([point(a, b) for a, b in points], fill=color, outline=outline, width=edge)

    def line(points, color, width=edge):
        draw.line([point(a, b) for a, b in points], fill=color, width=width, joint='curve')

    draw.ellipse(bounds(-42, -7, 43, 7), fill=_tone(INK, cloth, .28))
    for side in (-1, 1):
        ankle = side * (15 + 12 * walk)
        polygon([(side * 9 - 7, -68 - hip), (side * 14 + 7, -68 - hip),
                 (ankle + 6, -11), (ankle - 7, -11)], shade)
        draw.rounded_rectangle(bounds(ankle - 8, -13, ankle + 13, 0), radius=edge, fill=INK)
    if hair_style == 'long':
        draw.rounded_rectangle(bounds(head_x - 31, -197 - hip, head_x + 31, -114 - hip),
                               radius=round(size * 15), fill=hair, outline=INK, width=edge)
    polygon([(-31, -128 - hip), (-13, -138 - hip), (14, -138 - hip), (34, -126 - hip),
             (27, -90 - hip), (33, -65 - hip), (-32, -65 - hip), (-27, -94 - hip)], cloth)
    polygon([(15, -133 - hip), (33, -126 - hip), (25, -92 - hip), (31, -67 - hip), (8, -67 - hip)], shade)
    for side in (-1, 1):
        active = side == facing and motion in ('gesture', 'reach')
        hand_x = side * (43 + (22 if active else 5) + 10 * walk * side)
        hand_y = -83 - hip
        if active:
            hand_y -= 36 + 10 * math.sin(time * 2.1)
        sleeve_path = [(side * 30, -120 - hip), (side * 39, -97 - hip), (hand_x, hand_y)]
        line(sleeve_path, INK, max(3, round(17 * size)))
        line(sleeve_path, shade if side == 1 else cloth, max(2, round(12 * size)))
        draw.ellipse(bounds(hand_x - 6, hand_y - 6, hand_x + 6, hand_y + 6), fill=skin, outline=INK, width=edge)
    polygon([(-12, -147 - hip), (13, -147 - hip), (13, -129 - hip), (3, -123 - hip),
             (-13, -128 - hip)], skin)
    polygon([(-24, -129 - hip), (-4, -119 - hip), (-15, -104 - hip), (-29, -126 - hip)], highlight)
    polygon([(24, -129 - hip), (5, -118 - hip), (18, -103 - hip), (30, -125 - hip)], shade)
    line([(0, -110 - hip), (0, -72 - hip)], INK)
    for y in (-103, -88, -74):
        draw.ellipse(bounds(3, y - 2 - hip, 7, y + 1 - hip), fill=highlight)
    if accessory == 'scarf':
        line([(-21, -131 - hip), (8, -126 - hip), (23, -129 - hip),
              (20 + 4 * breath, -92 - hip)], light, max(2, round(6 * size)))

    face_width = palette.choice((23, 25, 27))
    face_height = palette.choice((34, 36, 39))
    center_y = -171 - hip
    draw.ellipse(bounds(head_x - face_width - 5, center_y - 5, head_x + face_width + 5, center_y + 10),
                 fill=skin, outline=INK, width=edge)
    draw.rounded_rectangle(bounds(head_x - face_width, center_y - face_height,
                                  head_x + face_width, center_y + 31),
                           radius=round(size * (face_width - 2)), fill=skin, outline=INK, width=edge)
    polygon([(head_x + 11, center_y + 29), (head_x + face_width - 2, center_y + 12),
             (head_x + face_width - 2, center_y - 10), (head_x + 12, center_y + 5)], _tone(skin, INK, .17), None)
    if hair_style == 'parted':
        hair_edge = [(25, -4), (10, -20), (2, -24), (-8, -9), (-26, -4)]
    elif hair_style == 'long':
        hair_edge = [(27, 11), (18, -18), (-1, -26), (-22, -12), (-28, 12)]
    else:
        hair_edge = [(26, -8), (15, -25), (1, -18), (-7, -28), (-26, -9)]
    crown = [(-face_width - 2, -19), (-face_width + 4, -36), (-7, -face_height - 5),
             (14, -face_height - 2), (face_width + 4, -31), (face_width + 4, -12)]
    polygon([(head_x + a, center_y + b) for a, b in crown + hair_edge], hair)
    line([(head_x - 20, center_y - 30), (head_x - 6, center_y - 38),
          (head_x + 11, center_y - 37)], _tone(hair, light, .35))
    blink = (time + palette.random() * 3) % 4.7 < .15
    for side in (-1, 1):
        eye = head_x + 11 * side + facing * 3
        eye_y = center_y - 2
        brow = -4 if expression in ('surprised', 'worried') else 0
        brow_tilt = side * (2 if expression in ('determined', 'worried') else 0)
        line([(eye - 6, eye_y - 9 + brow), (eye + 6, eye_y - 9 + brow + brow_tilt)], hair)
        if blink:
            line([(eye - 5, eye_y), (eye + 5, eye_y)], INK)
        else:
            lid = 4 if expression == 'surprised' else 2.5
            draw.ellipse(bounds(eye - 6, eye_y - lid, eye + 6, eye_y + lid), fill=CLOUD)
            draw.ellipse(bounds(eye - 2 + facing * 2, eye_y - 2, eye + 3 + facing * 2, eye_y + 2), fill=INK)
        if accessory == 'glasses':
            draw.rounded_rectangle(bounds(eye - 9, eye_y - 6, eye + 9, eye_y + 6), radius=edge * 2, outline=hair, width=edge)
    if accessory == 'earring':
        draw.ellipse(bounds(head_x - face_width - 5, center_y + 9, head_x - face_width + 1, center_y + 15),
                     fill=light, outline=INK, width=edge)
    nose = head_x + facing * 3
    line([(nose, center_y + 1), (nose + facing * 4, center_y + 9),
          (nose - facing * 2, center_y + 10)], _tone(skin, INK, .51))
    mouth = center_y + 19
    if speech > .12 or expression == 'surprised':
        opening = 7 * speech + (2 if expression == 'surprised' else 0)
        draw.ellipse(bounds(nose - 7, mouth - opening, nose + 7, mouth + opening), fill=_tone(skin, INK, .78))
        if opening > 3:
            line([(nose - 4, mouth - opening / 2), (nose + 4, mouth - opening / 2)], CLOUD, max(1, round(size)))
    else:
        shape = -2 if expression == 'soft' else 2 if expression == 'worried' else 0
        line([(nose - 7, mouth + shape), (nose, mouth), (nose + 7, mouth + shape)], _tone(skin, INK, .68))


def _artboard(location, location_id, lighting, background_path):
    palette = _scene_palette(location, lighting)
    kind = location.get('type', 'shore')
    if background_path is not None:
        with Image.open(background_path) as external:
            art = ImageOps.fit(external.convert('RGB'), (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS)
    else:
        top, horizon, water, _ = palette
        art = _vertical_gradient(top, _tone(horizon, water, .52))
        draw = ImageDraw.Draw(art)
        rng = random.Random(_seed(location_id))
        if kind in ('interior', 'stairwell'):
            _interior(draw, kind, palette, rng)
        else:
            _exterior(draw, kind, palette, rng)
    return art, kind, palette


def _font(size):
    try:
        return ImageFont.truetype('DejaVuSans.ttf', size)
    except OSError:
        return ImageFont.load_default(size=size)


def _title(draw, width, height, title, subtitle, title_font, subtitle_font, light):
    y = height * .39
    draw.line((width * .33, y - 14, width * .67, y - 14), fill=light, width=1)
    draw.text((width / 2 + 1, y + 2), title, anchor='mt', font=title_font, fill=INK)
    draw.text((width / 2, y), title, anchor='mt', font=title_font, fill=CLOUD)
    if subtitle:
        draw.text((width / 2, y + title_font.size * 1.4), subtitle, anchor='mt', font=subtitle_font, fill=light)


class _Illustration:
    def __init__(self, shot, library, settings):
        location_id = shot['location']
        self.art, self.kind, self.palette = _artboard(
            library['locations'][location_id], location_id, shot['lighting'], settings.get('background_path'),
        )
        self.cast = [(identifier, library['characters'][identifier]) for identifier in shot['cast']]
        self.movement = library['motions'][shot['motion']].get('kind', 'hold')
        self.shot = shot
        self.width, self.height = settings['width'], settings['height']
        rng = random.Random(_seed(location_id))
        self.waves = [(rng.randrange(WIDTH), rng.randrange(246, 324), rng.randrange(10, 69)) for _ in range(25)]
        self.dust = [(rng.randrange(WIDTH), rng.randrange(30, 394)) for _ in range(30)]
        self.external_background = settings.get('background_path') is not None
        card = shot.get('card', {})
        self.title = card.get('title', '')
        self.subtitle = card.get('subtitle', '')
        if self.title:
            size = min(int(self.height * .102), int(self.width / max(10, len(self.title)) * 1.58))
            self.title_font = _font(max(10, size))
            self.subtitle_font = _font(max(9, int(self.height * .040)))
            self.title_dark = Image.new('RGB', (self.width, self.height), INK)

    def frame(self, time, mouths):
        art = self.art.copy()
        draw = ImageDraw.Draw(art)
        sky, horizon, water, light = self.palette
        if self.kind in ('shore', 'tower') and not self.external_background:
            for index, (x, y, length) in enumerate(self.waves):
                x += 17 * math.sin(time * .8 + index)
                phase = .5 + .5 * math.sin(time * 1.9 + index)
                if self.kind == 'tower' and x > 475 and y > 274:
                    continue
                draw.line((x, y, x + length * phase, y), fill=_tone(water, horizon, .18 + .31 * phase))
            if self.kind == 'tower':
                size = 57 + 31 * math.sin(time * .8)
                beam = _tone(sky, light, .36)
                draw.polygon([(570, 98), (0, 94 - size / 2), (0, 110 + size / 2)], fill=beam)
                draw.rectangle((551, 92, 589, 108), fill=light, outline=INK, width=2)
                draw.line((569, 90, 569, 110), fill=INK, width=2)
        else:
            for index, (x, y) in enumerate(self.dust):
                phase = .5 + .5 * math.sin(time * .3 + index)
                draw.point(((x + time * (1 + index % 4)) % WIDTH, y + 4 * phase), fill=_tone(sky, light, .24 + phase * .22))
        shot = self.shot
        camera = shot['camera']
        count = len(self.cast)
        motion = self.movement
        expressions = shot.get('expression', {})
        subject_x = 384
        for index, (identifier, identity) in enumerate(self.cast):
            x = 384 + (index - (count - 1) / 2) * min(190, 655 / max(1, count))
            x += 35 * math.sin(min(1, time / shot['duration_s']) * math.pi / 2) if motion == 'walk' else 0
            size = 1 if count < 3 else max(.45, .98 - count * .07)
            if index == 0:
                subject_x = x
            facing = 1 if index < (count - 1) / 2 else -1
            if motion == 'turn' and time >= shot['duration_s'] / 2:
                facing *= -1
            wardrobe = identity['wardrobes'][shot['wardrobes'][identifier]]
            speech, emotion = mouths.get(identifier, (0, ''))
            if camera == 'detail' and shot.get('prop'):
                continue
            _character(draw, identity, wardrobe, identifier, x, 367 + index % 2 * 8, size,
                       facing, time, motion, emotion or expressions.get(identifier, 'calm'), speech, light)
        if shot.get('prop'):
            detail = camera == 'detail'
            _prop(draw, shot['prop'], 384 if detail else 557, 306 if detail else 341,
                  1.22 if detail else .7, light, time)
        picture = self._camera(art, time, subject_x)
        draw = ImageDraw.Draw(picture)
        border = max(2, self.height // 29)
        draw.rectangle((0, 0, self.width, border), fill=INK)
        draw.rectangle((0, self.height - border, self.width, self.height), fill=INK)
        if self.title and time < min(5, self.shot['duration_s']):
            fade = max(0, min(1, (4.9 - time) * 2))
            picture = Image.blend(picture, self.title_dark, .65 * fade)
            _title(ImageDraw.Draw(picture), self.width, self.height, self.title, self.subtitle,
                   self.title_font, self.subtitle_font, light)
        return picture

    def _camera(self, art, time, subject_x):
        progress = min(1, time / self.shot['duration_s'])
        smooth = progress * progress * (3 - 2 * progress)
        camera = self.shot['camera']
        zoom, cx, cy = {
            'wide': (1.02, 384, 216),
            'medium': (1.23, 384, 230),
            'close': (1.86, subject_x, 193),
            'low': (1.18, 384, 244),
            'high': (1.31, 384, 175),
            'tracking': (1.18, 357 + smooth * 69, 221),
            'push-in': (1.10 + smooth * .34, 384, 218),
            'pan-left': (1.24, 432 - smooth * 96, 215),
            'pan-right': (1.24, 336 + smooth * 96, 215),
            'over-shoulder': (1.61, 447, 211),
            'detail': (1.55 + smooth * .09, 384, 249),
        }.get(camera, (1.11, 384, 216))
        # Derive the crop from the output aspect ratio before clamping the camera center.
        want = self.width / self.height
        crop_w = min(WIDTH, HEIGHT * want) / zoom
        crop_h = crop_w / want
        cx = max(crop_w / 2, min(WIDTH - crop_w / 2, cx))
        cy = max(crop_h / 2, min(HEIGHT - crop_h / 2, cy))
        return art.transform((self.width, self.height), Image.Transform.EXTENT,
                             (cx - crop_w / 2, cy - crop_h / 2, cx + crop_w / 2, cy + crop_h / 2),
                             resample=Image.Resampling.BILINEAR)


def _ffmpeg_run(ffmpeg, args, working_dir):
    result = subprocess.run([ffmpeg, '-v', 'error', '-nostdin', '-y', *args], cwd=working_dir,
                            check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f'FFmpeg failed: {result.stderr.decode(errors="replace").strip()}')
    return result.stdout


def _audio_samples(raw):
    samples = array.array('h')
    samples.frombytes(raw)
    if sys.byteorder != 'little':
        samples.byteswap()
    return samples


def _spoken_line(cue, actor, limit, working_dir, ffmpeg):
    voice = actor['voice']
    if voice not in VOICES:
        raise ValueError(f'Voice {voice!r} is unavailable in the built-in English Flite lane')
    working_dir.joinpath('cue.txt').write_text(cue['text'], encoding='utf-8')
    fmt = ['-ac', '1', '-ar', str(SAMPLE_RATE), '-f', 's16le', 'pipe:1']
    raw = _ffmpeg_run(ffmpeg, ['-f', 'lavfi', '-i', f'flite=textfile=cue.txt:voice={voice}', *fmt], working_dir)
    result = _audio_samples(raw)
    if len(result) <= limit:
        return result
    ratio = 1.04 * len(result) / limit
    if ratio > 1.45:
        raise ValueError(f'Dialogue at {cue["at_s"]} s is too long for its slot ({cue["who"]})')
    working_dir.joinpath('cue.pcm').write_bytes(raw)
    result = _audio_samples(_ffmpeg_run(ffmpeg, [
        '-f', 's16le', '-ar', str(SAMPLE_RATE), '-ac', '1', '-i', 'cue.pcm',
        '-af', f'atempo={ratio:.5f}', *fmt,
    ], working_dir))
    if len(result) > limit:
        raise ValueError(f'Dialogue at {cue["at_s"]} s still exceeds its slot after time adjustment')
    return result


def _mouth_envelope(samples):
    window = SAMPLE_RATE // 50
    envelope = []
    for pos in range(0, len(samples), window):
        chunk = samples[pos:pos + window]
        envelope.append(min(1, sum(abs(value) for value in chunk) / (len(chunk) * 2250)))
    return envelope


def _ambience(shot, kind, total):
    rng = random.Random(_seed(shot['location']))
    wind = 0.0
    phase = 2 * math.pi / SAMPLE_RATE
    base_volume = .55 if kind in ('interior', 'stairwell') else 1
    sound = shot.get('sound', 'bell' if shot.get('prop') == 'bell' else '')
    sound_at = float(shot.get('sound_at_s', .7)) * SAMPLE_RATE
    silence = sound == 'silence'
    if silence:
        return array.array('h', [0]) * total
    out = array.array('h')
    for sample in range(total):
        a = sample * phase
        wind = wind * .949 + rng.uniform(-.051, .051)
        tide = .65 + .35 * math.sin(a * .13)
        hum = (math.sin(a * 55) + .22 * math.sin(a * 82.4)) * 190
        noise = wind * (1120 + tide * 1100) + hum * tide
        delta = sample - sound_at
        effect = 0
        if 0 <= delta < SAMPLE_RATE * 5:
            age = delta / SAMPLE_RATE
            angle = delta * phase
            if sound == 'bell':
                partials = ((348, 1.8, .7), (522, 2.8, .38), (811, 6.3, .22), (1209, 8.9, .15))
                effect = 3100 * sum(math.sin(angle * freq) * math.exp(-age * damping) * amplitude
                                    for freq, damping, amplitude in partials)
            elif sound == 'static':
                effect = rng.uniform(-960, 960) * math.exp(-age * 1.8)
            elif sound == 'click':
                effect = (math.sin(angle * 1130) + math.sin(angle * 230)) * 1900 * math.exp(-age * 27)
            elif sound in ('wind', 'water'):
                effect = wind * (1600 + 4500 * math.sin(min(1, age / 3) * math.pi)) * math.exp(-age * .35)
        edge = min(1.0, sample / 560, (total - sample - 1) / 680)
        out.append(int(edge * (noise * base_volume + effect)))
    return out


def _audio(shot, library, kind, workspace, ffmpeg, language):
    total = shot['duration_s'] * SAMPLE_RATE
    dialogue = sorted(shot.get('dialogue', []), key=lambda cue: float(cue['at_s']))
    if dialogue and language.split('-')[0].lower() != 'en':
        raise ValueError('Built-in Flite supports English dialogue. Supply approved media from Voice Director for other languages.')
    bed = _ambience(shot, kind, total)
    timings, tracks = [], []
    for index, cue in enumerate(dialogue):
        start = round(float(cue['at_s']) * SAMPLE_RATE)
        next_cue = float(dialogue[index + 1]['at_s']) if index + 1 < len(dialogue) else shot['duration_s']
        limit = min(total, round(next_cue * SAMPLE_RATE)) - start
        if limit <= 0:
            raise ValueError('CPU shot dialogue requires a positive, nonoverlapping cue slot')
        voice = _spoken_line(cue, library['characters'][cue['who']], limit, workspace, ffmpeg)
        if not voice:
            raise ValueError(f'Flite returned empty speech at {cue["at_s"]} s')
        peak = max(abs(value) for value in voice)
        if not peak:
            raise ValueError(f'Flite returned silent speech at {cue["at_s"]} s')
        gain = min(1.75, 20_000 / peak)
        for offset, value in enumerate(voice):
            bed[start + offset] = max(-32768, min(32767, int(bed[start + offset] * .73 + value * gain)))
        timings.append({'at_s': start / SAMPLE_RATE, 'end_s': (start + len(voice)) / SAMPLE_RATE,
                        'who': cue['who'], 'text': cue['text']})
        tracks.append((start, start + len(voice), cue['who'], cue.get('emotion', ''), _mouth_envelope(voice)))
    if sys.byteorder != 'little':
        bed.byteswap()
    audio_path = workspace / 'scene.wav'
    with wave.open(str(audio_path), 'wb') as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
        wav.writeframes(bed.tobytes())
    return audio_path, timings, tracks


def _active_mouths(tracks, sample):
    return {who: (envelope[(sample - start) // (SAMPLE_RATE // 50)], emotion)
            for start, end, who, emotion, envelope in tracks if start <= sample < end}


def _encode_frames(illustration, audio_path, tracks, output, workspace, settings):
    fps = settings['fps']
    frames = illustration.shot['duration_s'] * fps
    size = f'{illustration.width}x{illustration.height}'
    threads = str(settings.get('threads', 2))
    command = [
        settings.get('ffmpeg', 'ffmpeg'), '-v', 'error', '-nostdin', '-y', '-filter_threads', threads,
        '-f', 'rawvideo', '-pixel_format', 'rgb24', '-video_size', size, '-framerate', str(fps), '-i', 'pipe:0',
        '-i', str(audio_path), '-map', '0:v:0', '-map', '1:a:0',
        '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709', '-c:v', 'libx264', '-preset', 'fast',
        '-crf', str(settings.get('crf', 22)), '-threads', threads, '-pix_fmt', 'yuv420p',
        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
        '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709',
        '-c:a', 'aac', '-b:a', '128k', '-ac', '2', '-ar', '48000',
        '-video_track_timescale', str(fps * 1000), '-movflags', '+faststart+write_colr', str(output),
    ]
    with workspace.joinpath('ffmpeg.log').open('w+b') as logfile:
        with subprocess.Popen(command, stdin=subprocess.PIPE, stderr=logfile) as worker:
            try:
                for index in range(frames):
                    time = index / fps
                    mouths = _active_mouths(tracks, round(time * SAMPLE_RATE))
                    worker.stdin.write(illustration.frame(time, mouths).tobytes())
                worker.stdin.close()
            except BrokenPipeError:
                try:
                    worker.stdin.close()
                except BrokenPipeError:
                    pass
            except BaseException:
                worker.kill()
                try:
                    worker.stdin.close()
                except BrokenPipeError:
                    pass
                raise
            if worker.wait():
                logfile.seek(0)
                raise RuntimeError(f'FFmpeg failed: {logfile.read().decode(errors="replace").strip()}')


def render_shot(shot, episode, library, output: Path, settings):
    """Render a CPU animatic shot and return measured local dialogue intervals."""
    settings = {'width': 768, 'height': 432, 'fps': 12, **settings}
    width, height, fps = (settings[key] for key in ('width', 'height', 'fps'))
    if any(type(value) is not int or value <= 0 for value in (width, height, fps)) or width % 2 or height % 2:
        raise ValueError('CPU render requires even positive dimensions and positive integer fps')
    if type(shot['duration_s']) is not int or shot['duration_s'] <= 0:
        raise ValueError('Shot duration must be a positive whole number of seconds')
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    illustration = _Illustration(shot, library, settings)
    with tempfile.TemporaryDirectory(prefix='.cpu-', dir=output.parent) as temp:
        workspace = Path(temp)
        temporary_output = workspace / 'shot.mp4'
        audio_path, timings, tracks = _audio(shot, library, illustration.kind, workspace,
                                             settings.get('ffmpeg', 'ffmpeg'), settings.get('language', episode.get('language', 'en')))
        _encode_frames(illustration, audio_path, tracks, temporary_output, workspace, settings)
        temporary_output.replace(output)
    return timings
