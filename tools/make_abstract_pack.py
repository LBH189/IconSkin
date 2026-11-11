# -*- coding: utf-8 -*-
"""生成「图标库·抽象」：24 个按软件特点重画的几何抽象图标。

    python tools\\make_abstract_pack.py

写进 packs\\图标库·抽象\\（png 256 + 七尺寸 ico + pack.json），
再出对照图：深底一行、浅底一行、32px 小图一行（停靠栏实际大小）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont          # noqa: E402

from iconskin import abstracts, core, packs           # noqa: E402

PACK = '图标库·抽象'
CELL = 132
FONT_PATH = r'C:\Windows\Fonts\msyh.ttc'


def font(size):
    for path in (FONT_PATH, r'C:\Windows\Fonts\simhei.ttf', r'C:\Windows\Fonts\simsun.ttc'):
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def build():
    dest = packs.pack_path(PACK)
    os.makedirs(dest, exist_ok=True)
    if not os.path.isdir(dest):
        packs.create_pack(PACK, 'logo')
    ok = 0
    for name in abstracts.GLYPHS:
        try:
            img = abstracts.render(name)
            core.save_icon(img, dest, name)
            packs.add_item_to_meta(PACK, {'name': name, 'label': name,
                                          'style': 'abstract', 'from': '程序绘制'})
            ok += 1
        except Exception as exc:              # noqa: BLE001
            print('[跳过] %s：%s' % (name, exc))
    print('已生成 %d/%d 个' % (ok, len(abstracts.GLYPHS)))
    return ok


def _tile(path, size):
    with Image.open(path) as im:
        return im.convert('RGBA').resize((size, size), Image.LANCZOS)


def sheet(out_path):
    icons = sorted(packs.pack_icons(PACK).items())
    cols = 6
    rows = (len(icons) + cols - 1) // cols
    w = CELL * cols + 28
    h = rows * CELL * 2 + 250
    img = Image.new('RGB', (w, h), (24, 26, 32))
    d = ImageDraw.Draw(img)
    f_name = font(14)
    f_note = font(13)

    def grid(y0, bg_light):
        if bg_light:
            d.rectangle([0, y0 - 6, w, y0 + rows * CELL], fill=(240, 242, 246))
            name_fill, note_fill = (60, 66, 78), (120, 128, 142)
        else:
            name_fill, note_fill = (228, 232, 240), (150, 158, 172)
        for idx, (name, path) in enumerate(icons):
            col, row = idx % cols, idx // cols
            x, y = 20 + col * CELL, y0 + row * CELL
            t = _tile(path, 100)
            img.paste(t, (x, y), t)
            d.text((x + 6, y + 102), name, font=f_name, fill=name_fill)
        return note_fill

    note = grid(10, False)
    grid(rows * CELL + 34, True)

    # 32px 一行：停靠栏里实际就这么大
    y3 = rows * CELL * 2 + 46
    d.text((20, y3), '缩到 32px（停靠栏实际大小）', font=f_note, fill=note)
    for idx, (_name, path) in enumerate(icons[:18]):
        t = _tile(path, 32)
        img.paste(t, (20 + idx * 40, y3 + 24), t)
    img.save(out_path, quality=94)
    print('对照图：%s' % out_path)


if __name__ == '__main__':
    n = build()
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       '预览', '图标库抽象.png')
    sheet(out)
    print('包：%s → %d 个' % (PACK, n))
