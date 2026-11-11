# -*- coding: utf-8 -*-
"""窄窗口下渲染右栏，检查处理方式单选组与色差滑块的显示状态。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '预览', '_面板.png')


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.resize(760, 720)
    win.show()

    def shot():
        for b in win.mode_group.buttons():
            print('radio %-24s visible=%s checked=%s geom=%s' % (
                b.text(), b.isVisible(), b.isChecked(), b.geometry().getRect()))
        print('slider enabled=%s visible=%s geom=%s value=%s' % (
            win.slider.isEnabled(), win.slider.isVisible(),
            win.slider.geometry().getRect(), win.slider.value()))
        win.grab().save(OUT)
        print('已保存', OUT)
        app.quit()

    QtCore.QTimer.singleShot(5000, shot)
    app.exec()


if __name__ == '__main__':
    main()
