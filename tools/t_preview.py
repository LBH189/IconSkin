# -*- coding: utf-8 -*-
"""看一眼鼠标皮肤页的预览：静态 .cur 和动图 .ani 各来一张"""
import os
import sys
import time

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base)
os.environ['ICONSKIN_HOME'] = os.path.join(os.environ['TEMP'], 'iconhome_ui3')
os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
os.environ['PYTHONIOENCODING'] = 'utf-8'

from PySide6 import QtWidgets, QtCore      # noqa: E402
from iconskin import app as A              # noqa: E402
from iconskin import cursors               # noqa: E402

qa = QtWidgets.QApplication([])
qa.setStyleSheet(A.QSS)
w = A.MainWindow()
w.resize(1360, 860)
w.show()
qa.processEvents()

page = w.cursor_page
w.tabs.setCurrentWidget(page)

sets = [
    os.path.join(os.environ['TEMP'], 'curtest', '鼠标',
                 'Minecraft Enchanted Netherite Sword Animated Cursor (1)'),
    os.path.join(os.environ['TEMP'], 'curtest', '鼠标', 'Hollow Knight & Game Arrow Cursor'),
]
for folder in sets:
    if not os.path.isdir(folder):
        print('缺目录：', folder)
        continue
    page.folder = folder
    page.pending, unknown = cursors.scan_folder(folder)
    print(os.path.basename(folder), '认出', list(page.pending))
    page.state = 'Arrow' if 'Arrow' in page.pending else sorted(page.pending)[0]
    page.refresh()
    QtCore.QThread.msleep(300)
    qa.processEvents()
    out = os.path.join(os.environ['TEMP'], 'shot_cursor_%d.png' % len(os.path.basename(folder)))
    w.grab().save(out)
    print('截图：', out, os.path.getsize(out))

w._quitting = True
w._quit_app()
