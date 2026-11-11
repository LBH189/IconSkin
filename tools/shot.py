# -*- coding: utf-8 -*-
"""界面渲染自检：离屏渲染主窗口并存成 PNG（不占用桌面）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6 import QtCore, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '预览', '界面.png')


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()

    def shot():
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        win.grab().save(OUT)
        print('已保存', OUT, win.size())
        app.quit()

    QtCore.QTimer.singleShot(7000, shot)
    app.exec()


if __name__ == '__main__':
    main()
