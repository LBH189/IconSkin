# -*- coding: utf-8 -*-
"""把四套图标库排成一张对照图（每行一套，每列一个软件）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw

from iconskin import core, libs, packs

CELL = 120
PICK = ['微信', '豆包', '汽水音乐', 'DeepSeek Harness', 'Microsoft Edge', 'QQ']
ROWS = [('纯logo版', '源素材'), ('图标库·玻璃', '玻璃'), ('图标库·霓虹', '霓虹'),
        ('图标库·白卡', '白卡'), ('图标库·描边', '描边')]


def main():
    sheet = Image.new('RGB', (CELL * len(PICK), CELL * len(ROWS)), (26, 28, 36))
    for ri, (pack, _label) in enumerate(ROWS):
        icons = packs.pack_icons(pack)
        for ci, name in enumerate(PICK):
            ico = packs.find_icon(icons, name)
            if not ico:
                continue
            with Image.open(ico) as im:
                im.load()
                img = im.convert('RGBA').resize((CELL, CELL), Image.LANCZOS)
            bg = core.checkerboard(CELL, 8)
            bg.alpha_composite(img)
            sheet.paste(bg.convert('RGB'), (ci * CELL, ri * CELL))
            d = ImageDraw.Draw(sheet)
            d.rectangle([ci * CELL, ri * CELL, ci * CELL + CELL - 1,
                         ri * CELL + CELL - 1], outline=(40, 43, 54))
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       '预览', '图标库四套.png')
    sheet.save(out)
    print('已保存', out)


if __name__ == '__main__':
    main()
