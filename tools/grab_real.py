# -*- coding: utf-8 -*-
"""用真实窗口渲染（带系统字体）截图，检查中文是否正常显示。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '预览', '界面.png')


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()

    def shot():
        # 顺便渲染一次预览，确认抠图结果能显示（优先选汽水音乐这张回归图）
        if win.table.rowCount():
            row = 0
            for r in range(win.table.rowCount()):
                if '汽水' in win.table.item(r, 0).text():
                    row = r
                    break
            win.table.selectRow(row)
            win.on_preview()
        QtWidgets.QApplication.processEvents()
        win.grab().save(OUT)
        print('已保存', OUT)
        app.quit()

    QtCore.QTimer.singleShot(6000, shot)
    app.exec()


if __name__ == '__main__':
    main()
