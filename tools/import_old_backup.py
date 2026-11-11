# -*- coding: utf-8 -*-
"""把旧的 备份\图标备份-*.json（一键应用.ps1 存的格式）转换成程序能用的备份，
这样程序里的「还原原图标」也能回到第一阶段改造之前的状态。"""
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import packs
from iconskin import targets as T

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '备份')


def main():
    files = sorted(glob.glob(os.path.join(SRC_DIR, '图标备份-*.json')),
                   key=os.path.getmtime, reverse=True)
    if not files:
        print('没找到旧备份')
        return
    src = files[0]
    print('读取', src)
    with open(src, 'r', encoding='utf-8-sig') as fh:
        old = json.load(fh)

    desktop = {os.path.basename(t.extra.get('file', '')): t.extra.get('file', '')
               for t in T.load_desktop_targets()}

    data = {'time': old.get('time', time.strftime('%Y-%m-%d %H:%M:%S')),
            'note': '由第一阶段 一键应用.ps1 的备份转换而来',
            'dock': {}, 'desktop': {}}
    for name, icon in (old.get('registry') or {}).items():
        if not name.startswith('1IconPath'):
            continue
        idx = name[len('1IconPath'):]
        data['dock']['dock:1:%s' % idx] = icon or ''
    for name, icon in (old.get('desktop') or {}).items():
        full = desktop.get(name) or desktop.get(os.path.basename(name))
        if full:
            data['desktop'][full] = icon or ''

    out = os.path.join(packs.backups_dir(),
                       '图标备份-%s-原始.json' % time.strftime('%Y%m%d-%H%M%S'))
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    print('已写入', out)
    print('停靠栏 %d 项，桌面 %d 个' % (len(data['dock']), len(data['desktop'])))


if __name__ == '__main__':
    main()
