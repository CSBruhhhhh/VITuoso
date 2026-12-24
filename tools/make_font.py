"""Makes "VITuoso Notes", the project's own font: the grades S and A to F drawn as music.

Every letter is built from four shapes: note heads (tilted ovals), stems (thin bars), beams
(thick slanted bars) and curves. F really is a sixteenth note, and A is a pair joined by a
beam.

Run it only after changing a letter:
    pip install fonttools
    python tools/make_font.py
"""

from math import cos, hypot, pi, radians, sin, tan
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

OUTPUT = Path(__file__).parent.parent / "app" / "static" / "fonts" / "vituoso-notes.ttf"
SIZE = 1000   # a font is drawn on a grid. Letters here are about 700 tall
STEM = 58     # how thick a stem is
LEAN = 7      # every letter leans right by this many degrees, like handwriting


# --- The shapes. Each one returns a list of (x, y) corner points. ---

def oval(x, y, width, height, tilt=24):
    """Return an oval around (x, y). Used for note heads, and for the holes in open ones."""
    points = []
    for step in range(48):
        angle = 2 * pi * step / 48
        across, up = width / 2 * cos(angle), height / 2 * sin(angle)
        t = radians(tilt)
        points.append((x + across * cos(t) - up * sin(t), y + across * sin(t) + up * cos(t)))
    return points


def bar(x1, y1, x2, y2, thickness):
    """Return a straight bar from one point to another. Used for stems."""
    length = hypot(x2 - x1, y2 - y1)
    dx, dy = -(y2 - y1) / length * thickness / 2, (x2 - x1) / length * thickness / 2
    return [(x1 + dx, y1 + dy), (x2 + dx, y2 + dy), (x2 - dx, y2 - dy), (x1 - dx, y1 - dy)]


def beam(x1, y1, x2, y2, thickness=104):
    """Return a slanted bar whose ends are upright, like the bar that joins two notes."""
    half = thickness / 2
    return [(x1, y1 - half), (x2, y2 - half), (x2, y2 + half), (x1, y1 + half)]


def curve(x, y, width, height, start, end, thick, thin):
    """Return part of a ring, from one angle to another, thick at the sides and thin on top."""
    outer, inner = [], []
    for step in range(41):
        angle = radians(start + (end - start) * step / 40)
        outer.append((x + width / 2 * cos(angle), y + height / 2 * sin(angle)))
        inner.append((x + (width / 2 - thick) * cos(angle), y + (height / 2 - thin) * sin(angle)))
    return outer + inner[::-1]


# --- The letters: how wide each one is, its shapes, and the holes cut out of them. ---

LETTERS = {
    "S": (640, [
        curve(330, 512, 400, 380, 28, 270, 118, 62),
        curve(318, 194, 440, 390, -152, 90, 128, 66),
        oval(500, 578, 190, 138), oval(128, 120, 200, 146),
    ], []),
    "A": (720, [
        bar(196, 70, 322, 690, STEM), bar(612, 70, 492, 690, STEM),
        beam(290, 660, 526, 700), beam(228, 268, 590, 322, 76),
        oval(116, 74, 214, 152), oval(532, 74, 214, 152),
    ], []),
    "B": (640, [
        bar(128, 0, 128, 700, STEM + 14),
        oval(326, 520, 400, 330, 16), oval(346, 186, 460, 366, 16),
    ], [oval(322, 520, 236, 150, 38), oval(344, 186, 276, 172, 38)]),
    "C": (640, [
        curve(352, 350, 590, 712, 48, 312, 138, 64), oval(514, 566, 208, 150),
    ], []),
    "D": (690, [
        bar(128, 0, 128, 700, STEM + 14), oval(372, 350, 540, 700, 0),
    ], [oval(362, 350, 300, 520, -14)]),
    "E": (620, [
        bar(134, 0, 134, 700, STEM + 14),
        beam(134, 642, 548, 700), beam(134, 332, 400, 370, 88), beam(134, 48, 560, 108),
        oval(430, 374, 190, 138),
    ], []),
    "F": (620, [
        bar(262, 70, 262, 700, STEM), oval(170, 74, 224, 158),
        beam(234, 636, 590, 696), beam(234, 440, 520, 488, 92),
    ], []),
}


def draw(shapes, holes):
    """Turn shapes into one glyph.

    Why the direction matters: a font fills shapes drawn clockwise and leaves out holes
    drawn the other way round.
    """
    pen = TTGlyphPen(None)
    for points, clockwise in [(p, True) for p in shapes] + [(p, False) for p in holes]:
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
        if (area < 0) != clockwise:
            points = points[::-1]
        points = [(round(x + y * tan(radians(LEAN))), round(y)) for x, y in points]
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
    return pen.glyph()


def make_font():
    """Draw every letter and save the font file."""
    glyphs = {".notdef": draw([], []), "space": draw([], [])}
    widths = {".notdef": (500, 0), "space": (260, 0)}
    for letter, (width, shapes, holes) in LETTERS.items():
        glyphs[letter] = draw(shapes, holes)
        widths[letter] = (width, 0)

    font = FontBuilder(SIZE, isTTF=True)
    font.setupGlyphOrder(list(glyphs))
    font.setupCharacterMap({ord(name): name for name in LETTERS} | {32: "space"})
    font.setupGlyf(glyphs)
    font.setupHorizontalMetrics(widths)
    font.setupHorizontalHeader(ascent=800, descent=-120)
    font.setupNameTable({"familyName": "VITuoso Notes", "styleName": "Regular"})
    font.setupOS2(sTypoAscender=800, sTypoDescender=-120, usWinAscent=800, usWinDescent=120)
    font.setupPost()
    font.save(OUTPUT)
    print(f"Saved {OUTPUT.name}: {' '.join(LETTERS)}, {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    make_font()
