"""
Raises the line box of Elvan Sans by 60 units so that figures and capitals sit in the middle of a line, the way they
are centred in a pill, a button or a circle. The total line height stays 1662 units (no change in line spacing): only the
split between above and below the baseline moves, from 1130 / 532 to 1190 / 472. usWinDescent keeps 532 so the deep
Tamil marks are not clipped on Windows.

Usage: python source/center_figures.py [font files...]   (default: every font in fonts/ttf)
Run it after build_elvan_sans.py and update_all_metrics.py; it is safe to run more than once.
"""
import glob
import sys

from fontTools.ttLib import TTFont

ASCENT, DESCENT = 1190, 472  # 60 units above the Mukta Malar split of 1130 / 532
WIN_DESCENT = 532


def center(path):
    font = TTFont(path)
    hhea, os2 = font['hhea'], font['OS/2']
    total_before = hhea.ascent - hhea.descent
    hhea.ascent, hhea.descent, hhea.lineGap = ASCENT, -DESCENT, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = ASCENT, -DESCENT, 0
    os2.usWinAscent = max(os2.usWinAscent, ASCENT)
    os2.usWinDescent = max(os2.usWinDescent, WIN_DESCENT)
    assert ASCENT + DESCENT == total_before, f'{path}: line height changed ({total_before} -> {ASCENT + DESCENT})'
    font.save(path)
    print(f'{path}: {ASCENT} / {-DESCENT}')


if __name__ == '__main__':
    for p in sys.argv[1:] or sorted(glob.glob('fonts/ttf/*.ttf')):
        center(p)
