# -*- coding: utf-8 -*-
"""自检：两个页签在不在，鼠标皮肤页能不能正常刷新"""
import os
import shutil
import sys

home = os.path.join(os.environ['TEMP'], 'iconhome_ui3')
if not os.path.isdir(home):
    os.makedirs(home)
src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'starterpacks')
if os.path.isdir(src):
    for n in os.listdir(src):
        d = os.path.join(home, 'packs', n)
        if not os.path.isdir(d):
            shutil.copytree(os.path.join(src, n), d)
os.environ['ICONSKIN_HOME'] = home
os.environ.setdefault('QT_QPA_PLATFORM', 'windows')
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtWidgets            # noqa: E402
from iconskin import app as A            # noqa: E402

qa = QtWidgets.QApplication([])
qa.setStyleSheet(A.QSS)
w = A.MainWindow()
w.resize(1240, 800)
w.show()
qa.processEvents()
print('页签：', [w.tabs.tabText(i) for i in range(w.tabs.count())])
out1 = os.path.join(os.environ['TEMP'], 'shot_icons.png')
w.grab().save(out1)
print('图标页截图：', os.path.getsize(out1))

w.open_cursors()
qa.processEvents()
page = w.cursor_page
print('光标页行数：', page.table.rowCount(), '| 状态：', page.lbl_state.text())
out = os.path.join(os.environ['TEMP'], 'shot_cursor.png')
w.grab().save(out)
print('截图：', out, os.path.getsize(out))
w._quitting = True
w._quit_app()
