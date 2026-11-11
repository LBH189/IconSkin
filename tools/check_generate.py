# -*- coding: utf-8 -*-
"""自检：走「取图标 → 抠图 → 写 ico」的生成链路（不碰系统图标、不重启停靠栏）。"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import core, packs, targets as T

PACK = '_生成自检'


def main():
    if PACK in [p['name'] for p in packs.list_packs()]:
        shutil.rmtree(packs.pack_path(PACK), ignore_errors=True)
    packs.create_pack(PACK, 'logo')
    ok = 0
    for t in T.load_dock_targets():
        if t.label not in ('汽水音乐', '微信', 'Visual Studio Code'):
            continue
        src = T.icon_source(t.path)
        img, note = core.extract_best_icon(src)
        if img is None:
            print('!! %s 取图标失败：%s' % (t.label, note))
            continue
        for label, params in (('自动', core.Params('logo', None, 22)),
                              ('色差21', core.Params('logo', 21, 21))):
            out, cut_note = core.cut_image(img, params)
            ico = core.save_icon(out, packs.pack_path(PACK), '%s_%s' % (t.label, label))
            sizes = sorted(os.path.getsize(p) for p in [ico])
            print('[生成] %-18s %-5s → %s ｜ %s ｜ %d B' % (
                t.label, label, os.path.basename(ico), cut_note, sizes[0]))
            ok += 1
    print('共 %d 个 ico' % ok)
    shutil.rmtree(packs.pack_path(PACK), ignore_errors=True)
    print('已清理自检包')


if __name__ == '__main__':
    main()
