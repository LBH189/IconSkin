# -*- coding: utf-8 -*-
"""把一整个目录里的 .cur/.ani 逐个喂给解码器，统计读不了的有哪些

    python tools/t_parseall.py "C:\\Users\\...\\curtest"
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import cursorpix, cursors          # noqa: E402

root = sys.argv[1]
files, bad, frames, sizes = 0, [], 0, set()
slots = {}
for dp, _d, fns in os.walk(root):
    for fn in fns:
        if os.path.splitext(fn)[1].lower() not in ('.cur', '.ani'):
            continue
        p = os.path.join(dp, fn)
        files += 1
        try:
            imgs = cursorpix.load(p)
        except Exception as e:                    # noqa: BLE001
            bad.append((p, '%s: %s' % (type(e).__name__, e)))
            continue
        if not imgs:
            bad.append((p, '读出来 0 帧'))
            continue
        frames += len(imgs)
        sizes.add(imgs[0][0].size)
        slot = cursors.guess_slot(fn)
        slots[slot] = slots.get(slot, 0) + 1

print('文件 %d 个，帧合计 %d，尺寸种类 %s' % (files, frames, sorted(sizes)))
print('按位置归到：', slots)
print('读不了 %d 个：' % len(bad))
for p, why in bad[:20]:
    print('  ', os.path.basename(p), '->', why)
