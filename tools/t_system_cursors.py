# -*- coding: utf-8 -*-
"""检查 17 个位置对应的 Windows 自带光标：文件在不在、能不能解码、是不是那个东西

    python tools/t_system_cursors.py

会把 17 个位置的系统光标画成一张联络表（%TEMP%\\builtin_sheet.png），
打开看一眼就知道对不对；不动注册表、不改任何设置。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw          # noqa: E402

from iconskin import cursors, cursorpix   # noqa: E402

CELL = 96
bad = []
for slot, label, _k in cursors.SLOTS:
    p = cursors.builtin_file(slot)
    if not p:
        bad.append('%s（%s）找不到系统文件' % (slot, label))
        print('[--] %-12s %s' % (slot, '找不到'))
        continue
    try:
        frames = cursorpix.load(p)
    except Exception as e:                # noqa: BLE001
        bad.append('%s：%s' % (os.path.basename(p), e))
        print('[×]  %-12s %-18s %s' % (slot, os.path.basename(p), e))
        continue
    print('[OK] %-12s %-18s %d 帧 %s' % (slot, os.path.basename(p), len(frames), frames[0][0].size))

cols = 6
rows = (len(cursors.SLOTS) + cols - 1) // cols
sheet = Image.new('RGBA', (cols * CELL, rows * (CELL + 18)), (30, 34, 42, 255))
draw = ImageDraw.Draw(sheet)
for i, (slot, label, _k) in enumerate(cursors.SLOTS):
    p = cursors.builtin_file(slot)
    x, y = (i % cols) * CELL, (i // cols) * (CELL + 18)
    if p:
        try:
            img = cursorpix.load(p)[0][0].convert('RGBA')
            k = min((CELL - 10) / max(1, img.width), (CELL - 10) / max(1, img.height), 3.0)
            img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.NEAREST)
            sheet.paste(img, (x + CELL // 2 - img.width // 2, y + CELL // 2 - img.height // 2), img)
        except Exception:                 # noqa: BLE001
            pass
    draw.text((x + 4, y + CELL), '%s %s' % (label, os.path.basename(p) if p else '-'), fill=(200, 210, 225, 255))

out = os.path.join(os.environ.get('TEMP', '/tmp'), 'builtin_sheet.png')
sheet.save(out)
print('\n联络表：', out)
print('有问题 %d 个：%s' % (len(bad), '、'.join(bad) or '无'))
sys.exit(1 if bad else 0)
