# -*- coding: utf-8 -*-
"""回归自检：对停靠栏 15 个图标，分别用「自动 / 色差21 / 色差45」抠一遍，
拼成对照图看有没有把 logo 啃掉。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw

from iconskin import core, targets as T

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '预览', '_回测.png')
CELL = 104
MODES = [('自动', core.Params('logo', None, 22)),
         ('色差21', core.Params('logo', 21, 21)),
         ('色差45', core.Params('logo', 45, 45))]


def main():
    items = T.load_dock_targets()
    print('目标 %d 个' % len(items))
    rows = len(items)
    grid = Image.new('RGB', (CELL * len(MODES) + 4, CELL * rows + 4), (26, 28, 34))
    d = ImageDraw.Draw(grid)
    notes = []

    for r, t in enumerate(items):
        src = T.icon_source(t.path)
        img, _n = core.extract_best_icon(src)
        if img is None:
            notes.append((t.label, '取不到图标'))
            continue
        for c, (_label, params) in enumerate(MODES):
            out, note = core.cut_image(img, params)
            pic = core.preview_bg(out, 'checker').resize((CELL - 6, CELL - 6), Image.LANCZOS)
            grid.paste(pic, (c * CELL + 3, r * CELL + 3))
            if c == 0:
                notes.append((t.label, note))
        print('%2d %-20s %s' % (r + 1, t.label, notes[-1][1]))

    grid.save(OUT)
    print('已保存', OUT)


if __name__ == '__main__':
    main()
