# -*- coding: utf-8 -*-
"""开发自检：扫描目标、抠图、图标包读写（不启动界面）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import core, packs, targets as T

print('数据目录:', packs.data_root())
print('图标包:', [p['name'] for p in packs.list_packs()])

dock = T.load_dock_targets()
desk = T.load_desktop_targets()
print('停靠栏目标 %d 个: %s' % (len(dock), [t.label for t in dock]))
print('桌面目标 %d 个' % len(desk))

t = next((x for x in dock if x.label == '微信'), None)
if t:
    print('微信路径:', t.path, '存在:', os.path.exists(t.path or ''))
    img, note = core.extract_best_icon(t.path)
    print('取图标:', note, img.size if img else None)
    for p in (core.Params('logo', None, 22), core.Params('logo', 40.0, 40),
              core.Params('standard', False, 22), core.Params('keep', False, 22)):
        out, n = core.cut_image(img, p)
        print('  %-8s -> %s %s' % (p.variant, n, out.size))

print('包里找图标:', packs.find_icon(packs.pack_icons('纯logo版'), 'Visual Studio Code'))
print('包内图标数:', len(packs.pack_icons('纯logo版')))
