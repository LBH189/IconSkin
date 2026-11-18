# -*- coding: utf-8 -*-
"""四项新功能自检：对接分组 / 白图标诊断 / 三套图标库生成与目视对照。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image

from iconskin import core, fixup, libs, packs, targets as T

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '预览')


def section(title):
    print('\n=== %s ===' % title)


def main():
    section('1. 软件路径 ↔ 快捷方式 自动对接')
    items = T.load_dock_targets() + T.load_desktop_targets()
    print('目标总数：%d（停靠栏 %d / 桌面 %d）' % (
        len(items), len([t for t in items if t.kind == 'dock']),
        len([t for t in items if t.kind == 'desktop'])))
    groups = T.link_groups(items)
    pairs = [(k, v) for k, v in groups.items() if len(v) > 1]
    print('能对上号的程序组：%d' % len(pairs))
    for k, members in pairs:
        print('  %-34s ← %s' % (os.path.basename(k), '、'.join(m.label for m in members)))

    section('2. 白图标诊断')
    issues = fixup.scan_issues(items)
    kinds = {}
    for it in issues:
        kinds[it['code']] = kinds.get(it['code'], 0) + 1
    print('有问题的目标：%d 项' % len(issues))
    for code, n in sorted(kinds.items()):
        print('  %-16s %d' % (code, n))

    section('3. 生成三套图标库')
    names = []
    for style, label, _desc in libs.STYLES:
        pack_name, count = libs.build_library(style, log=lambda m: print('   ', m))
        names.append(pack_name)
        print('  → %s：%d 个' % (pack_name, count))

    # 目视对照：每套取 6 个图标，横排拼图
    icon_names = ['微信', '豆包', '汽水音乐', 'DeepSeek Harness', 'Microsoft Edge', 'QQ']
    cell = 128
    rows = [('纯logo版', None)] + [(n, s) for n, s in zip(names, [s[0] for s in libs.STYLES])]
    grid = Image.new('RGBA', (cell * len(icon_names), cell * len(rows)), (46, 48, 58, 255))
    for ri, (pack_name, _s) in enumerate(rows):
        icons = packs.pack_icons(pack_name)
        for ci, name in enumerate(icon_names):
            ico = packs.find_icon(icons, name)
            if not ico:
                continue
            with Image.open(ico) as im:
                im.load()
                img = im.convert('RGBA').resize((cell, cell), Image.LANCZOS)
            bg = core.checkerboard(cell, 8)
            bg.alpha_composite(img)
            grid.paste(bg.convert('RGBA'), (ci * cell, ri * cell))
    out = os.path.join(OUT, '_图标库对照.png')
    grid.convert('RGB').save(out)
    print('对照图：%s' % out)
    print('第一行＝纯logo版（源），2-4 行＝玻璃/科技/单色')


if __name__ == '__main__':
    main()
