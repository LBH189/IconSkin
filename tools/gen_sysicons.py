# -*- coding: utf-8 -*-
"""生成程序自带的系统图标（此电脑 / 回收站 / 网络 / 用户文件夹 / 文件夹）。

图标包里没有同名图标时，系统图标这几项用这套顶上，不至于点了应用却什么都没变。
画法保持同一套：透明底 + 蓝色渐变笔画 + 深色描边，浅色和深色壁纸都能看清。

用法：python tools/gen_sysicons.py
"""
import os
import sys

from PIL import Image, ImageDraw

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


def _gradient_mask(size, draw_fn):
    """draw_fn 在 L 通道蒙版上画白色形状，返回带渐变的 RGBA 图"""
    mask = Image.new('L', (size, size), 0)
    d = ImageDraw.Draw(mask)
    draw_fn(d)
    grad = Image.new('RGBA', (size, size))
    px = grad.load()
    for y in range(size):
        t = y / max(size - 1, 1)
        c = tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3)) + (255,)
        for x in range(size):
            px[x, y] = c
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out, mask


def _outline(mask, width):
    """只给蒙版外面加一圈描边（不能把里面也涂满）"""
    from PIL import ImageChops, ImageFilter
    dil = mask.filter(ImageFilter.MaxFilter(width * 2 + 1))
    ring_alpha = ImageChops.subtract(dil, mask)
    ring = Image.new('RGBA', mask.size, EDGE)
    ring.putalpha(ring_alpha)
    return ring


def _compose(draw_fn, stroke):
    art, mask = _gradient_mask(N, draw_fn)
    ring = _outline(mask, stroke)
    out = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    out.alpha_composite(ring)
    out.alpha_composite(art)
    return out


def icon_thispc():
    s = N
    pad = int(s * 0.12)
    w = int(s * 0.030)

    def draw(d):
        # 屏幕
        d.rounded_rectangle([pad, int(s * 0.14), s - pad, int(s * 0.66)],
                            radius=int(s * 0.05), outline=255, width=w)
        # 屏幕里的两条“内容线”
        d.line([int(s * 0.26), int(s * 0.30), int(s * 0.62), int(s * 0.30)],
               fill=255, width=w)
        d.line([int(s * 0.26), int(s * 0.42), int(s * 0.74), int(s * 0.42)],
               fill=255, width=w)
        # 底座
        d.line([int(s * 0.50), int(s * 0.66), int(s * 0.50), int(s * 0.78)],
               fill=255, width=w)
        d.rounded_rectangle([int(s * 0.32), int(s * 0.78), int(s * 0.68), int(s * 0.84)],
                            radius=int(s * 0.03), fill=255)
    return _compose(draw, max(2, int(s * 0.008)))


def icon_recycle():
    s = N
    body = [int(s * 0.20), int(s * 0.30), int(s * 0.80), int(s * 0.88)]

    def draw(d):
        # 桶盖
        d.rounded_rectangle([int(s * 0.16), int(s * 0.22), int(s * 0.84), int(s * 0.30)],
                            radius=int(s * 0.03), fill=255)
        # 提手
        d.rounded_rectangle([int(s * 0.40), int(s * 0.12), int(s * 0.60), int(s * 0.20)],
                            radius=int(s * 0.03), fill=255)
        # 桶身：上宽下窄
        d.polygon([(int(s * 0.24), int(s * 0.32)), (int(s * 0.76), int(s * 0.32)),
                   (int(s * 0.68), int(s * 0.88)), (int(s * 0.32), int(s * 0.88))],
                  fill=255)
        # 桶身上的竖线挖空
        for x in (0.40, 0.50, 0.60):
            d.line([int(s * x), int(s * 0.42), int(s * x), int(s * 0.78)],
                   fill=0, width=int(s * 0.018))
    return _compose(draw, max(2, int(s * 0.008)))


def icon_network():
    s = N

    def draw(d):
        box = [int(s * 0.14), int(s * 0.14), int(s * 0.86), int(s * 0.86)]
        d.ellipse(box, outline=255, width=int(s * 0.028))
        # 赤道
        d.line([int(s * 0.14), int(s * 0.50), int(s * 0.86), int(s * 0.50)],
               fill=255, width=int(s * 0.020))
        # 经线（两条椭圆）
        d.ellipse([int(s * 0.34), int(s * 0.14), int(s * 0.66), int(s * 0.86)],
                  outline=255, width=int(s * 0.018))
        d.ellipse([int(s * 0.44), int(s * 0.14), int(s * 0.56), int(s * 0.86)],
                  outline=0, width=int(s * 0.014))
        # 上下两条纬线
        d.arc([int(s * 0.18), int(s * 0.26), int(s * 0.82), int(s * 0.74)],
              start=200, end=340, fill=255, width=int(s * 0.016))
        d.arc([int(s * 0.18), int(s * 0.26), int(s * 0.82), int(s * 0.74)],
              start=20, end=160, fill=255, width=int(s * 0.016))
    return _compose(draw, max(2, int(s * 0.008)))


def _folder_shape(d, s, with_person=False):
    # 文件夹：标签 + 主体
    d.rounded_rectangle([int(s * 0.10), int(s * 0.28), int(s * 0.44), int(s * 0.40)],
                        radius=int(s * 0.03), fill=255)
    d.rounded_rectangle([int(s * 0.10), int(s * 0.34), int(s * 0.90), int(s * 0.82)],
                        radius=int(s * 0.05), fill=255)
    if with_person:
        # 挖一个人形出来
        d.ellipse([int(s * 0.40), int(s * 0.44), int(s * 0.52), int(s * 0.56)], fill=0)
        d.pieslice([int(s * 0.34), int(s * 0.56), int(s * 0.58), int(s * 0.80)],
                   start=180, end=360, fill=0)


def icon_userfolder():
    s = N
    return _compose(lambda d: _folder_shape(d, s, True), max(2, int(s * 0.008)))


def icon_folder():
    s = N
    return _compose(lambda d: _folder_shape(d, s, False), max(2, int(s * 0.008)))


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
        big = fn()
        img = big.resize((SIZE, SIZE), Image.LANCZOS)
        path = os.path.join(OUT_DIR, name + '.ico')
        core.save_icon(img, OUT_DIR, name)
        # save_icon 会同时写 png 和 ico，这里只确认 ico 在
        print('生成 %s  （%s）' % (name, os.path.basename(path)))


if __name__ == '__main__':
    main()
