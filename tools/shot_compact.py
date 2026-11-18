# -*- coding: utf-8 -*-
"""按 1000×640 截图核对界面：图标墙、选中一格后的预览、鼠标皮肤页。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '预览')


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.resize(1000, 640)
    # 别被上次记住的窗口位置覆盖
    win.settings.setValue('ui/geometry', QtCore.QByteArray())
    win.show()

    def shot():
        win.grab().save(os.path.join(DIR, '小巧界面.png'))
        print('已保存 小巧界面.png', win.size().width(), win.size().height())
        # 选中一格，看右侧预览跟不跟
        if win.grid.count() > 3:
            win.grid.setCurrentRow(3)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(1200, shot_sel)

    def shot_sel():
        win.grab().save(os.path.join(DIR, '小巧界面-选中.png'))
        print('已保存 小巧界面-选中.png', len(win.selected_targets()))
        win.tabs.setCurrentIndex(1)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(900, shot2)

    def shot2():
        win.grab().save(os.path.join(DIR, '小巧界面-鼠标页.png'))
        print('已保存 小巧界面-鼠标页.png')
        app.quit()

    QtCore.QTimer.singleShot(7000, shot)
    app.exec()
    return 0


if __name__ == '__main__':
    sys.exit(main())
