# -*- coding: utf-8 -*-
"""生成三套新图标库：图标库·可爱 / 图标库·科技 / 图标库·森林。

从「纯logo版」的白色剪影出发，按 libs.py 里的三种风格重画整包，
再出一张对照图，方便一眼看效果。

    python tools/make_styles3.py            # 生成并出对照图
    python tools/make_styles3.py --dry      # 只看会生成什么，不写文件
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw                       # noqa: E402

from iconskin import libs, packs                       # noqa: E402

STYLES = ('cute', 'tech', 'forest')
PREVIEW_COLS = 6
CELL = 132


def contact_sheet(pack_names, out_path):
    """把几套包并排画成一张对照图"""
    icons_by_pack = []
    for name in pack_names:
        icons = packs.pack_icons(name)
        ordered = sorted(icons.items())
        icons_by_pack.append((name, ordered[:PREVIEW_COLS * 3]))
    rows = 3
    width = CELL * PREVIEW_COLS + 150
    height = CELL * rows * len(icons_by_pack) + 40
    sheet = Image.new('RGBA', (width, height), (22, 24, 30, 255))
    d = ImageDraw.Draw(sheet)
    y = 12
    for name, icons in icons_by_pack:
        d.text((14, y + 30), name, fill=(230, 232, 240, 255))
        d.text((14, y + 52), '%d 个' % len(packs.pack_icons(name)),
               fill=(150, 155, 170, 255))
        x = 138
        row = 0
        for idx, (label, path) in enumerate(icons):
            col = idx % PREVIEW_COLS
            if col == 0 and idx:
                row += 1
                x = 138
            with Image.open(path) as im:
                tile = im.convert('RGBA').resize((100, 100), Image.LANCZOS)
            sheet.alpha_composite(tile, (x + 10, y + row * CELL + 10))
            x += CELL
        y += CELL * rows + 12
    sheet.convert('RGB').save(out_path, quality=92)


def main():
        dry = '--dry' in sys.argv
        pack_names = []
        for style in STYLES:
            name = dict((k, n) for k, n, _d in libs.STYLES)[style]
            if dry:
                print('%s → %s（不写文件）' % (style, name))
                pack_names.append(name)
                continue
            name, ok = libs.build_library(style, source_pack='纯logo版',
                                          log=lambda m: print('  %s：%s' % (name, m)),
                                          overwrite=True)
            print('%s 生成完成：%d 个' % (name, ok))
            pack_names.append(name)
        if not dry:
            out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               '预览', '图标库三套对照.png')
            contact_sheet(pack_names, out)
            print('对照图：%s' % out)
        print('全部图标包：', [p['name'] for p in packs.list_packs()])


if __name__ == '__main__':
    main()
