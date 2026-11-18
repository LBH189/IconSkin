# -*- coding: utf-8 -*-
"""把主界面按新尺寸截一张图，用来核对「缩小化 / 精致化」的效果。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '预览', '紧凑界面.png')


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.resize(1120, 720)
    # 别被上次记住的窗口位置覆盖
    win.settings.setValue('ui/geometry', QtCore.QByteArray())
    win.show()

    def shot():
        win.grab().save(OUT)
        print('已保存', OUT, win.size().width(), win.size().height())
        # 再抓一张鼠标皮肤页
        win.tabs.setCurrentIndex(1)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(900, shot2)

    def shot2():
        p = os.path.join(os.path.dirname(OUT), '紧凑界面-鼠标页.png')
        win.grab().save(p)
        print('已保存', p)
        app.quit()

    QtCore.QTimer.singleShot(7000, shot)
    app.exec()
    return 0


if __name__ == '__main__':
    sys.exit(main())
