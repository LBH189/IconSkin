# -*- coding: utf-8 -*-
"""给图标包补上系统项：开始菜单 / 回收站。

这两项在 Nexus 停靠栏里是系统项（1IconPath0 / 1IconPath10），以前被跳过。
图标用白色剪影画出来，和「纯logo版」里其它图标（白色标志）同一套语言，
再由 libs 里的四种风格各生成一份，六套包就都覆盖到了。

    python tools\make_sysicons.py            # 生成并写入所有包
    python tools\make_sysicons.py --dry      # 只看会写哪些
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw

from iconskin import core, libs, packs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(os.path.dirname(ROOT), 'icons-logo')   # 素材根
SIZE = 256
WHITE = (255, 255, 255, 255)

STYLE_PACKS = [name for _k, name, _d in libs.STYLES]


def start_logo():
    """开始菜单：四个圆角方块（Windows 标志的简化版）"""
    img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    box, gap = 96, 20
    left = (SIZE - (box * 2 + gap)) // 2
    top = left
    for row in range(2):
        for col in range(2):
            x = left + col * (box + gap)
            y = top + row * (box + gap)
            d.rounded_rectangle([x, y, x + box - 1, y + box - 1], radius=22, fill=WHITE)
    return img


def recycle_logo():
    """回收站：盖子 + 提手 + 桶身 + 三道竖纹的白色剪影"""
    img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    cx = SIZE // 2
    # 提手
    d.rounded_rectangle([cx - 34, 36, cx + 34, 62], radius=13, fill=WHITE)
    d.rounded_rectangle([cx - 20, 48, cx + 20, 90], radius=10, fill=(0, 0, 0, 0))
    # 盖子（略微超出桶身，像真的盖在上面）
    d.rounded_rectangle([44, 62, SIZE - 44, 96], radius=14, fill=WHITE)
    # 桶身（上宽下窄）
    body = [(62, 104), (SIZE - 62, 104), (SIZE - 84, 222), (84, 222)]
    d.polygon(body, fill=WHITE)
    d.rounded_rectangle([62, 104, SIZE - 62, 118], radius=7, fill=WHITE)
    # 三道竖纹：挖空成透明
    bar_w = 16
    for i, t in enumerate((0.28, 0.5, 0.72)):
        x = 60 + (SIZE - 120) * t
        d.rounded_rectangle([x - bar_w / 2, 134, x + bar_w / 2, 206], radius=8,
                            fill=(0, 0, 0, 0))
    return img


LOGOS = [('开始菜单', start_logo), ('回收站', recycle_logo)]


def main():
    dry = '--dry' in sys.argv
    packs.ensure_starter()

    # 1) 素材留一份在 icons-logo，方便以后重新生成
    os.makedirs(SRC_DIR, exist_ok=True)
    for name, fn in LOGOS:
        logo = fn()
        if not dry:
            core.save_icon(logo, SRC_DIR, name)

    # 2) 源包（纯logo版 / 标准版）里补上这两个
    for pack_name in ('纯logo版', '标准版'):
        dest = packs.pack_path(pack_name)
        print('源包 %s → %s' % (pack_name, dest))
        for name, fn in LOGOS:
            if dry:
                continue
            core.save_icon(fn(), dest, name)
            packs.add_item_to_meta(pack_name, {'name': name, 'label': name,
                                               'style': 'logo', 'from': '系统项'})

    # 3) 四套风格包：按各自风格算一遍
    for style in libs.BUILDERS:
        pack_name = dict((k, n) for k, n, _d in libs.STYLES)[style]
        if pack_name not in {p['name'] for p in packs.list_packs()}:
            print('跳过（包不存在）：%s' % pack_name)
            continue
        dest = packs.pack_path(pack_name)
        for name, fn in LOGOS:
            if dry:
                continue
            logo = fn()
            out = libs.BUILDERS[style](logo)
            core.save_icon(out, dest, name)
            packs.add_item_to_meta(pack_name, {'name': name, 'label': name,
                                               'style': style, 'from': '系统项'})
        print('风格包 %s：补 2 个' % pack_name)

    # 4) 自带包模板也补上（新装的机器直接用）
    for pack_name in ('纯logo版', '标准版'):
        tpl = os.path.join(ROOT, 'starterpacks', pack_name)
        if not os.path.isdir(tpl):
            continue
        for name, fn in LOGOS:
            if dry:
                continue
            core.save_icon(fn(), tpl, name)
        print('模板 %s：补 2 个' % tpl)

    # 5) 核对
    print('\n核对：')
    for p in packs.list_packs():
        icons = packs.pack_icons(p['name'])
        hit = [n for n in ('开始菜单', '回收站') if n in icons]
        print('  %-12s 图标 %2d ｜ 系统项 %s' % (p['name'], len(icons), '、'.join(hit) or '—'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
