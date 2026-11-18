# -*- coding: utf-8 -*-
"""自检用：程序已经不带现成图标包了，测试跑之前先凑一套出来。

有包就直接用第一套；没有就建「我的图标」，把 custom 目录里已经换过的 ico 拷进去
（自检要的是「这一项在包里有图」这个前提，用哪张图无所谓）。
"""
import os
import shutil

from iconskin import packs

NAME = '我的图标'


def ensure_pack():
    found = [p['name'] for p in packs.list_packs()]
    if found:
        return found[0]
    packs.create_pack(NAME, 'logo')
    dest = packs.pack_path(NAME)
    for f in os.listdir(packs.custom_dir()):
        if not f.lower().endswith('.ico'):
            continue
        shutil.copy2(os.path.join(packs.custom_dir(), f), os.path.join(dest, f))
        stem = os.path.splitext(f)[0]
        packs.add_item_to_meta(NAME, {'name': stem, 'label': stem, 'style': 'logo',
                                      'from': '自检'})
    return NAME
