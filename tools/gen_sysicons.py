# -*- coding: utf-8 -*-
"""生成程序自带的系统图标（此电脑 / 回收站 / 网络 / 用户文件夹 / 文件夹）。

五张走同一套画法：蓝色渐变实心主体 + 镂空细节 + 深色外描边，
放在桌面上是一眼能看出的一族，不会一张线框一张实心。

用法：python tools/gen_sysicons.py
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from iconskin import core       # noqa: E402

OUT_DIR = os.path.join(ROOT, 'assets', 'sysicons')
SS = 4                  # 先按 4 倍画，最后缩回去，边缘才干净
SIZE = 256
N = SIZE * SS

TOP = (91, 140, 255, 255)      # #5b8cff
BOTTOM = (150, 187, 255, 255)  # #96bbff
EDGE = (14, 18, 26, 255)
STROKE = max(2, int(N * 0.008))     # 外描边粗细（N 空间）


def _shape_mask(size, draw_fn):
    mask = Image.new('L', (size, size), 0)
    draw_fn(ImageDraw.Draw(mask))
    return mask


def _gradient(size, mask):
    grad = Image.new('RGBA', (size, size))
    px = grad.load()
    for y in range(size):
        t = y / max(size - 1, 1)
        c = tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3)) + (255,)
        for x in range(size):
            px[x, y] = c
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out


def _ring_alpha(mask, width):
    """只留主体外面一圈"""
    dil = mask.filter(ImageFilter.MaxFilter(width * 2 + 1))
    return ImageChops.subtract(dil, mask)


def _compose(draw_fn):
    mask = _shape_mask(N, draw_fn)
    ring = Image.new('RGBA', (N, N), EDGE)
    ring.putalpha(_ring_alpha(mask, STROKE))
    out = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    out.alpha_composite(ring)
    out.alpha_composite(_gradient(N, mask))
    return out


# ---------- 五张图 ----------
def icon_thispc():
    s = N

    def draw(d):
        # 显示器：实心外壳，里面挖空成屏幕
        d.rounded_rectangle([int(s * .11), int(s * .15), int(s * .89), int(s * .67)],
                            radius=int(s * .07), fill=255)
        d.rounded_rectangle([int(s * .18), int(s * .22), int(s * .82), int(s * .60)],
                            radius=int(s * .045), fill=0)
        # 支架与底座
        d.rectangle([int(s * .46), int(s * .67), int(s * .54), int(s * .80)], fill=255)
        d.rounded_rectangle([int(s * .31), int(s * .80), int(s * .69), int(s * .87)],
                            radius=int(s * .035), fill=255)
    return _compose(draw)


def icon_recycle():
    s = N

    def draw(d):
        d.rounded_rectangle([int(s * .17), int(s * .24), int(s * .83), int(s * .31)],
                            radius=int(s * .03), fill=255)      # 盖
        d.rounded_rectangle([int(s * .40), int(s * .14), int(s * .60), int(s * .22)],
                            radius=int(s * .03), fill=255)      # 提手
        d.polygon([(int(s * .24), int(s * .33)), (int(s * .76), int(s * .33)),
                   (int(s * .68), int(s * .87)), (int(s * .32), int(s * .87))], fill=255)
        for x in (.40, .50, .60):
            d.line([(int(s * x), int(s * .43)), (int(s * x), int(s * .77))],
                   fill=0, width=int(s * .018))
    return _compose(draw)


def icon_network():
    s = N

    def draw(d):
        d.ellipse([int(s * .12), int(s * .12), int(s * .88), int(s * .88)], fill=255)
        # 赤道
        d.line([(int(s * .12), int(s * .50)), (int(s * .88), int(s * .50))],
               fill=0, width=int(s * .020))
        # 经线：挖一圈椭圆
        d.ellipse([int(s * .34), int(s * .12), int(s * .66), int(s * .88)],
                  outline=0, width=int(s * .018))
        # 上下两条纬线
        d.arc([int(s * .16), int(s * .22), int(s * .84), int(s * .78)],
              start=200, end=340, fill=0, width=int(s * .016))
        d.arc([int(s * .16), int(s * .22), int(s * .84), int(s * .78)],
              start=20, end=160, fill=0, width=int(s * .016))
    return _compose(draw)


def _folder_shape(d, s, with_person=False):
    d.rounded_rectangle([int(s * .10), int(s * .26), int(s * .44), int(s * .40)],
                        radius=int(s * .035), fill=255)         # 标签
    d.rounded_rectangle([int(s * .10), int(s * .34), int(s * .90), int(s * .82)],
                        radius=int(s * .06), fill=255)          # 主体
    if with_person:
        d.ellipse([int(s * .40), int(s * .44), int(s * .52), int(s * .56)], fill=0)
        d.pieslice([int(s * .34), int(s * .56), int(s * .58), int(s * .80)],
                   start=180, end=360, fill=0)


def icon_userfolder():
    s = N
    return _compose(lambda d: _folder_shape(d, s, True))


def icon_folder():
    s = N
    return _compose(lambda d: _folder_shape(d, s, False))


ICONS = {
    '此电脑': icon_thispc,
    '回收站': icon_recycle,
    '网络': icon_network,
    '用户文件夹': icon_userfolder,
    '文件夹': icon_folder,
}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, fn in ICONS.items():
        img = fn().resize((SIZE, SIZE), Image.LANCZOS)
        ico = core.save_icon(img, OUT_DIR, name)
        print('生成 %s  （%s）' % (name, os.path.basename(ico)))


if __name__ == '__main__':
    main()
