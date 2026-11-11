# -*- coding: utf-8 -*-
"""模拟真实"从网上下载的图片"：白底、彩色纯底、渐变背景、贴边裁切，
看自动 / 色差 21 / 色差 45 各自抠成什么样。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFilter

from iconskin import core

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '预览', '_图片样例.png')


def logo(size, color):
    """画一个简单的"商标"：圆 + 三角，故意贴近画布边缘"""
    im = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, h = size
    d.ellipse([w * 0.18, h * 0.22, w * 0.82, h * 0.86], fill=color)
    d.polygon([(0, h * 0.62), (w * 0.72, h * 0.18), (w * 0.62, h * 0.92)], fill=color)
    return im


def make_bg(size, kind):
    w, h = size
    if kind == 'white':
        return Image.new('RGBA', size, (255, 255, 255, 255))
    if kind == 'blue':
        return Image.new('RGBA', size, (37, 149, 248, 255))
    if kind == 'grad':
        im = Image.new('RGBA', size)
        px = im.load()
        for y in range(h):
            for x in range(w):
                t = y / float(h)
                px[x, y] = (int(20 + 60 * t), int(60 + 110 * t), int(150 + 80 * t), 255)
        return im
    raise ValueError(kind)


def main():
    cases = [('白底', 'white'), ('蓝色纯底', 'blue'), ('渐变底', 'grad'), ('透明底', None)]
    MODES = [('自动', core.Params('logo', None, 22)),
             ('色差21', core.Params('logo', 21, 21)),
             ('色差45', core.Params('logo', 45, 45))]
    CELL = 128
    pic = Image.new('RGB', (CELL * (len(MODES) + 1) + 6, CELL * len(cases) + 6), (26, 28, 34))

    for r, (label, kind) in enumerate(cases):
        if kind is None:
            src = logo((256, 256), (255, 120, 40, 255))
        else:
            bg = make_bg((256, 256), kind)
            src = Image.alpha_composite(bg, logo((256, 256), (255, 120, 40, 255)))
        raw = src.copy()
        pic.paste(core.preview_bg(raw, 'checker').resize((CELL - 6, CELL - 6), Image.LANCZOS),
                  (3, r * CELL + 3))
        print('【%s】' % label)
        for c, (ml, params) in enumerate(MODES):
            out, note = core.cut_image(src, params)
            print('   %-4s %s（不透明 %.2f）' % (ml, note, core._opaque_ratio(out)))
            pic.paste(core.preview_bg(out, 'checker').resize((CELL - 6, CELL - 6), Image.LANCZOS),
                      ((c + 1) * CELL + 3, r * CELL + 3))

    pic.save(OUT)
    print('已保存', OUT)


if __name__ == '__main__':
    main()
