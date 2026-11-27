# -*- coding: utf-8 -*-
"""生成 README 用的三张界面图：图标墙、选中一格、鼠标皮肤。

图和代码一起放在 docs/screenshots，GitHub 上直接能看到。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'screenshots')


def main():
    os.makedirs(OUT, exist_ok=True)
    packs.custom_dir()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.settings.setValue('ui/geometry', QtCore.QByteArray())   # 别被上次记住的窗口位置覆盖
    win.resize(1000, 640)
    win.show()

    def save(name):
        path = os.path.join(OUT, name)
        win.grab().save(path)
        print('已保存', path, win.size().width(), win.size().height())

    tries = [0]

    def ready():
        items = [win.grid.item(i) for i in range(win.grid.count())]
        return bool(items) and all(not it.icon().isNull() for it in items)

    def step1():
        # 图标是后台一格一格画上去的，没画完就截会是一片空白
        tries[0] += 1
        if not ready() and tries[0] < 60:
            QtCore.QTimer.singleShot(500, step1)
            return
        save('1-图标墙.png')
        # 点一个真正的程序（QQ 这类），右栏出这一项的预览和上传框
        row = 3
        for i in range(win.grid.count()):
            if win.grid.item(i).text() in ('QQ', '微信', 'QQ音乐'):
                row = i
                break
        win.grid.setCurrentRow(row)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(1200, step2)

    def step2():
        save('2-单项换图.png')
        win.tabs.setCurrentIndex(1)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(1500, step3)

    def step3():
        save('3-鼠标皮肤.png')
        print('完成')
        win._stop_jobs()
        app.quit()

    QtCore.QTimer.singleShot(8000, step1)
    app.exec()
    return 0


if __name__ == '__main__':
    sys.exit(main())
