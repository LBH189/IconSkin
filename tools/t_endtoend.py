# -*- coding: utf-8 -*-
"""整条链路跑一遍：扫描 → 按本机程序补齐四套包 → 数图标，全程在临时数据目录里

不动真机数据（ICONSKIN_HOME 指到 %TEMP%\\iconhome_dbg），不写快捷方式、不动注册表。
"""
import os
import sys
import time

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base)
os.environ['ICONSKIN_HOME'] = os.path.join(os.environ['TEMP'], 'iconhome_dbg')
os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
os.environ['PYTHONIOENCODING'] = 'utf-8'

from PySide6 import QtWidgets                   # noqa: E402
from iconskin import app as A, packs           # noqa: E402

qa = QtWidgets.QApplication([])
qa.setStyleSheet(A.QSS)
w = A.MainWindow()
w.resize(1360, 860)
print('数据根：', packs.data_root())


def wait(sec, cond=None):
    t0 = time.time()
    while time.time() - t0 < sec:
        qa.processEvents()
        if cond and cond():
            return True
        time.sleep(0.05)
    return bool(cond and cond()) or False


# 等首次扫描 + 自动补齐跑完
ok = wait(60, lambda: (not w.jobs) and getattr(w, '_lib_autofill_done', False))
print('扫描/补齐结束：', ok, '| 还在跑的任务：', len(w.jobs))

for name in ('图标库·玻璃', '图标库·科技', '图标库·霓虹', '纯logo版'):
    icons = packs.pack_icons(name)
    print('%-10s %3d 个' % (name, len(icons)))

scanned = getattr(w, 'targets', None)
print('扫到的目标数：', len(scanned) if scanned else '（拿不到）')
print('日志尾巴：')
for line in (getattr(w, 'log_text', '') or '').strip().splitlines()[-6:]:
    print('  ', line)

w._quitting = True
w._quit_app()
