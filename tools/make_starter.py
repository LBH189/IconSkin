# -*- coding: utf-8 -*-
"""把现成的两套图标整理成程序自带的初始图标包（含别名副本）。"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # IconSkin\
SKIN = os.path.dirname(ROOT)                      # 图标皮肤\
STARTER = os.path.join(ROOT, 'starterpacks')

SOURCES = [('icons', '标准版', 'standard'), ('icons-logo', '纯logo版', 'logo')]

ALIAS = {
    'DeepSeek': ['DeepSeek Harness'],
    '剪映': ['JianyingPro'],
    'VS Code': ['Visual Studio Code'],
    'Edge': ['Microsoft Edge'],
    'Steam': ['steam'],
    'WPS': ['WPS Office'],
}


def main():
    manifest = os.path.join(SKIN, '清单.json')
    exe_map = {}
    if os.path.exists(manifest):
        with open(manifest, 'r', encoding='utf-8') as fh:
            for item in json.load(fh):
                exe_map[item['name']] = item['exe']

    for src_name, pack_name, variant in SOURCES:
        src = os.path.join(SKIN, src_name)
        if not os.path.isdir(src):
            print('跳过（不存在）：%s' % src)
            continue
        dst = os.path.join(STARTER, pack_name)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        os.makedirs(dst, exist_ok=True)
        items = []
        for f in sorted(os.listdir(src)):
            if not f.lower().endswith(('.ico', '.png')):
                continue
            shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
            base = os.path.splitext(f)[0]
            for alias in ALIAS.get(base, []):
                ext = os.path.splitext(f)[1]
                shutil.copy2(os.path.join(src, f), os.path.join(dst, alias + ext))
            if f.lower().endswith('.ico') and base not in [i['name'] for i in items]:
                items.append({'name': base, 'exe': exe_map.get(base, '')})
        meta = {'name': pack_name, 'variant': variant,
                'created': '2026-11-11', 'items': items}
        with open(os.path.join(dst, 'pack.json'), 'w', encoding='utf-8') as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=2)
        ico_count = len([f for f in os.listdir(dst) if f.endswith('.ico')])
        print('%s：%d 个图标' % (pack_name, ico_count))


if __name__ == '__main__':
    main()
