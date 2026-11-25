"""
Builds the released Elvan Sans fonts, with Navil Sans proportions, into fonts/ttf/. This is the main build script.

To fit like Navil, only the Latin, Greek, Cyrillic and symbol part of Google Sans is kept (other scripts reach far
above and below the line and made Android clip text), and its width is narrowed with the stem weight preserved.

Mukta Malar Tamil is scaled to Navil's Tamil height, its strokes are thickened back to their unscaled weight, and
ஐ, ஜ and ஸ்ரீ are taken from Navil Sans (the ஜ pulli stays Mukta Malar's). Then the normal build and fix scripts run, then every font gets
Navil's 2048 units per em and line metrics. Static weights only: the Mukta Malar weights cannot interpolate.

Usage (from the project root): python source/match_navil.py
"""
import glob
import os
import re
import runpy
import shutil
import sys

import uharfbuzz as hb
from fontTools import subset
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otBase, otTables
from fontTools.ttLib.ttVisitor import TTVisitor
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib.instancer import instantiateVariableFont

SOURCE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SOURCE)
WORK = os.path.join(ROOT, 'temp_fonts', 'navil_work')
OUT = os.path.join(ROOT, 'fonts', 'ttf')

TAMIL_SCALE = 0.931  # Navil க height 0.461 em / Mukta Malar 0.495 em
UPM = 2048
ASCENT, DESCENT, LINE_GAP = 2218, 924, 140  # Navil Sans hhea / typo
WIN_ASCENT, WIN_DESCENT = 2701, 1417  # Navil Sans; grown below if a glyph reaches further

NAVIL = os.path.join(SOURCE, 'Navil', 'NavilSans-subset.ttf')
# weight: (Mukta Malar unscaled ப stem in em, Navil wght with the same stem)
WEIGHTS = {'Regular': (0.077, 420), 'Medium': (0.095, 525), 'SemiBold': (0.112, 640), 'Bold': (0.125, 710)}

LATIN_WIDTH = 0.93  # Navil's English labels are about this much of Google Sans's width
LATIN_UNICODES = 'U+0000-052F,U+1E00-1EFF,U+2000-2BFF,U+A700-A7FF,U+FB00-FB06,U+FEFF'
# Google Sans l stem in em, to give back the thickness lost by narrowing
LATIN_STEMS = {'Regular': 0.085, 'Italic': 0.085, 'Medium': 0.108, 'SemiBold': 0.119, 'Bold': 0.131}


class XScaler(TTVisitor):
    """Narrows kerning and mark anchors along with the outlines."""


@XScaler.register_attr(otTables.Anchor, 'XCoordinate')
def visit(visitor, obj, attr, value):
    setattr(obj, attr, round(value * LATIN_WIDTH))


@XScaler.register_attr(otBase.ValueRecord, ['XAdvance', 'XPlacement'])
def visit(visitor, obj, attr, value):
    setattr(obj, attr, round(value * LATIN_WIDTH))


def prepare_latin(path):
    font = TTFont(path)
    options = subset.Options(layout_features='*', glyph_names=True, notdef_outline=True, name_IDs='*',
                             name_languages='*', name_legacy=True, drop_tables=['BASE'])
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=subset.parse_unicodes(LATIN_UNICODES))
    subsetter.subset(font)
    glyf, hmtx = font['glyf'], font['hmtx']
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite():
            for part in glyph.components:
                if hasattr(part, 'x'):
                    part.x = round(part.x * LATIN_WIDTH)
        elif glyph.numberOfContours > 0:
            glyph.coordinates = GlyphCoordinates([(round(x * LATIN_WIDTH), y) for x, y in glyph.coordinates])
    for name, (advance, bearing) in hmtx.metrics.items():
        hmtx[name] = (round(advance * LATIN_WIDTH), round(bearing * LATIN_WIDTH))
    if 'GPOS' in font:
        XScaler().visit(font['GPOS'])
    style = os.path.basename(path)[:-len('.ttf')].split('-')[1]
    stem = LATIN_STEMS.get(style.replace('Italic', '') or 'Italic')
    if stem:
        embolden(font, stem * 1000 * (1 - LATIN_WIDTH) / 2, vertical=False)
    font.save(path)


def embolden(font, amount, vertical=True):
    """Moves every outline outwards by `amount` units (TrueType winding: outer contours run clockwise)."""
    glyf = font['glyf']
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite() or glyph.numberOfContours <= 0:
            continue
        old, new, start = list(glyph.coordinates), [], 0
        for end in glyph.endPtsOfContours:
            points = old[start:end + 1]
            n = len(points)
            for i, (x, y) in enumerate(points):
                normals = []
                for step in (-1, 1):
                    for k in range(1, n):
                        ox, oy = points[(i + step * k) % n]
                        dx, dy = (x - ox, y - oy) if step < 0 else (ox - x, oy - y)
                        length = (dx * dx + dy * dy) ** 0.5
                        if length:
                            normals.append((-dy / length, dx / length))
                            break
                if len(normals) == 2:
                    (ax, ay), (bx, by) = normals
                    miter = max(1 + ax * bx + ay * by, 0.5)  # clamp so sharp corners do not spike
                    x += amount * (ax + bx) / miter
                    if vertical:
                        y += amount * (ay + by) / miter
                new.append((round(x), round(y)))
            start = end + 1
        glyph.coordinates = GlyphCoordinates(new)
        glyph.recalcBounds(glyf)


def shape(path, text):
    """Returns [(glyph name, x_offset, x_advance)] for the text."""
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(hb.Font(hb.Face(hb.Blob.from_file_path(path))), buffer)
    order = TTFont(path).getGlyphOrder()
    return [(order[i.codepoint], p.x_offset, p.x_advance) for i, p in zip(buffer.glyph_infos, buffer.glyph_positions)]


def highest_contour(glyph):
    starts = [0] + [e + 1 for e in glyph.endPtsOfContours[:-1]]
    spans = [(s, e + 1) for s, e in zip(starts, glyph.endPtsOfContours)]
    s, e = max(spans, key=lambda span: min(y for _, y in glyph.coordinates[span[0]:span[1]]))
    return list(glyph.coordinates[s:e]), list(glyph.flags[s:e])


def borrow_from_navil(font, path, wght):
    """Replaces Mukta Malar's ஐ, ஜ forms and ஸ்ரீ with Navil's drawings at a matching weight."""
    navil = instantiateVariableFont(TTFont(NAVIL), {'wght': wght})
    scale_upem(navil, 1000)
    glyphs = navil.getGlyphSet()

    def outline(name):
        recording = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(recording)
        pen = TTGlyphPen(None)
        recording.replay(pen)
        return pen.glyph()

    def replace(target, glyph, advance):
        glyph.recalcBounds(font['glyf'])
        font['glyf'][target] = glyph
        font['hmtx'][target] = (advance, getattr(glyph, 'xMin', 0))

    # The ஜ pulli: Navil's letter with Mukta Malar's own dot, centred where Navil puts its pulli.
    dot, flags = highest_contour(font['glyf'][shape(path, 'ஜ்')[0][0]])
    (ja, _, ja_advance), (virama, offset, _) = shape(NAVIL, 'ஜ்')
    units = 1000 / 2048  # shaping reports Navil's own units
    mark = outline(virama)
    mark.recalcBounds(None)
    centre = (ja_advance + offset) * units + (mark.xMin + mark.xMax) / 2
    shift = round(centre - (min(x for x, _ in dot) + max(x for x, _ in dot)) / 2)

    for text in ('ஐ', 'ஜ', 'ஜி', 'ஜீ', 'ஜு', 'ஜூ', 'ஸ்ரீ'):
        target, source = shape(path, text), shape(NAVIL, text)
        assert len(target) == 1 and len(source) == 1, f'{text}: expected a single glyph'
        name = source[0][0]
        replace(target[0][0], outline(name), navil['hmtx'][name][0])

    pulli = outline(ja)
    count = len(pulli.coordinates)
    pulli.coordinates.extend([(x + shift, y) for x, y in dot])
    pulli.flags.extend(flags)
    pulli.endPtsOfContours.append(count + len(dot) - 1)
    pulli.numberOfContours += 1
    replace(shape(path, 'ஜ்')[0][0], pulli, navil['hmtx'][ja][0])

BOX_TOP, BOX_BOTTOM = 2312, -1313  # Navil Sans head.yMax / yMin: Android pads text boxes with these


def match_box(path):
    """Writes Navil's outer limits; all glyphs lie inside them, so nothing is cut."""
    font = TTFont(path, recalcBBoxes=False)
    assert font['head'].yMax <= BOX_TOP and font['head'].yMin >= BOX_BOTTOM, f'{path}: a glyph is outside the box'
    font['head'].yMax, font['head'].yMin = BOX_TOP, BOX_BOTTOM
    font.save(path)

KEPT_SCRIPTS = {'DFLT', 'latn', 'grek', 'cyrl', 'taml', 'tml2'}


def add_dandas(font):
    """Adds । and ॥ from Navil at the font's weight; Google Sans's own went with the Devanagari script."""
    italic = font['post'].italicAngle != 0
    navil = instantiateVariableFont(TTFont(NAVIL), {'wght': font['OS/2'].usWeightClass})
    glyphs = navil.getGlyphSet()
    for codepoint in (0x0964, 0x0965):
        if codepoint in font.getBestCmap():
            continue
        source = navil.getBestCmap()[codepoint]
        pen = TTGlyphPen(None)
        recording = DecomposingRecordingPen(glyphs)
        glyphs[source].draw(recording)
        recording.replay(TransformPen(pen, (1, 0, 0.176 if italic else 0, 1, 0, 0)))  # 10 degree slant
        glyph = pen.glyph()
        glyph.recalcBounds(font['glyf'])
        name = f'uni{codepoint:04X}'
        font['glyf'][name] = glyph  # also appends to the glyph order
        font['hmtx'][name] = (navil['hmtx'][source][0], glyph.xMin)
        for table in font['cmap'].tables:
            table.cmap[codepoint] = name


def finish(path):
    """Style flags, style names, STAT, leftover script entries and dandas."""
    font = TTFont(path)
    os2, head, names = font['OS/2'], font['head'], font['name']
    weight, italic = os2.usWeightClass, font['post'].italicAngle != 0
    bold = weight == 700  # the build marked SemiBold as bold too
    os2.fsSelection = os2.fsSelection & ~0b1100001 | (italic << 0) | (bold << 5) | ((not italic and not bold) << 6)
    head.macStyle = head.macStyle & ~0b11 | bold | (italic << 1)
    for record in names.names:
        if record.nameID in (2, 4, 17):
            record.string = re.sub(r'(?<=[a-z])Italic', ' Italic', record.toUnicode())
    weights = {400: 'Regular', 500: 'Medium', 600: 'SemiBold', 700: 'Bold'}
    value = dict(value=weight, name=weights[weight])
    if weight == 400:
        value.update(flags=0x2, linkedValue=700)
    slope = dict(value=1, name='Italic') if italic else dict(value=0, name='Roman', flags=0x2, linkedValue=1)
    buildStatTable(font, [dict(tag='wght', name='Weight', values=[value]),
                          dict(tag='ital', name='Italic', values=[slope])])
    for tag in ('GSUB', 'GPOS'):
        scripts = font[tag].table.ScriptList
        scripts.ScriptRecord = [r for r in scripts.ScriptRecord if r.ScriptTag in KEPT_SCRIPTS]
        scripts.ScriptCount = len(scripts.ScriptRecord)
    add_dandas(font)
    font['OS/2'].recalcUnicodeRanges(font)
    font.save(path)


def ka_height(font):
    glyph = font.getBestCmap()[0x0B95]
    return font['glyf'][glyph].yMax / font['head'].unitsPerEm


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.copytree(os.path.join(SOURCE, 'Google_Sans', 'static'), os.path.join(WORK, 'Google_Sans', 'static'))
    for path in glob.glob(os.path.join(WORK, 'Google_Sans', 'static', '*.ttf')):
        prepare_latin(path)
    os.makedirs(os.path.join(WORK, 'Mukta_Malar'))
    for path in glob.glob(os.path.join(SOURCE, 'Mukta_Malar', '*.ttf')):
        font = TTFont(path)
        scale_upem(font, round(1000 * TAMIL_SCALE))  # scales outlines, advances, anchors and kerning
        font['head'].unitsPerEm = 1000
        weight = os.path.basename(path)[len('MuktaMalar-'):-len('.ttf')]
        if weight in WEIGHTS:
            stem, wght = WEIGHTS[weight]
            embolden(font, stem * 1000 * (1 - TAMIL_SCALE) / 2)
            borrow_from_navil(font, path, wght)
        font.save(os.path.join(WORK, 'Mukta_Malar', os.path.basename(path)))

    sys.path.insert(0, SOURCE)
    import build_elvan_sans
    os.chdir(WORK)
    build_elvan_sans.main()
    os.makedirs('fonts')
    os.rename('Elvan_Sans_Output', os.path.join('fonts', 'ttf'))
    # swap_ja is deliberately not run: the released fonts keep Mukta Malar's default ஜ, like Navil.
    for script in ('fix_cmap', 'fix_panose', 'fix_unicode_ranges'):
        runpy.run_path(os.path.join(SOURCE, script + '.py'), run_name='__main__')

    os.makedirs(OUT, exist_ok=True)
    for path in sorted(glob.glob(os.path.join('fonts', 'ttf', '*.ttf'))):
        font = TTFont(path)
        scale_upem(font, UPM)
        hhea, os2, head = font['hhea'], font['OS/2'], font['head']
        hhea.ascent, hhea.descent, hhea.lineGap = ASCENT, -DESCENT, LINE_GAP
        os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = ASCENT, -DESCENT, LINE_GAP
        os2.usWinAscent = max(WIN_ASCENT, head.yMax)
        os2.usWinDescent = max(WIN_DESCENT, -head.yMin)
        os2.fsSelection |= 1 << 7  # USE_TYPO_METRICS
        os2.recalcAvgCharWidth(font)
        os2.recalcUnicodeRanges(font)
        out = os.path.join(OUT, os.path.basename(path))
        font.save(out)
        finish(out)
        match_box(out)

        check = TTFont(out)
        assert check['head'].unitsPerEm == UPM
        assert check['head'].yMax <= 1.129 * UPM + 2, f"{out}: reaches {check['head'].yMax / UPM:.3f} up"
        assert check['head'].yMin >= -0.641 * UPM - 2, f"{out}: reaches {check['head'].yMin / UPM:.3f} down"
        assert 'BASE' not in check
        assert abs(ka_height(check) - 0.461) < 0.012, f'{out}: Tamil height {ka_height(check):.3f}'
    print(f'Built {len(glob.glob(os.path.join(OUT, "*.ttf")))} fonts in {OUT}')


if __name__ == '__main__':
    main()
