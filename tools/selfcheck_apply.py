# -*- coding: utf-8 -*-
"""自检：走一遍「生成到当前包（所选）→ 应用到桌面」的真实链路。

用桌面上的临时快捷方式「微信自检.lnk」，测完由外层脚本清理。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS

PACK = '自检包'
SRC_PNG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'icons-logo', '微信.png')
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '预览', '_err.txt')


def log_tail(win, lines=60):
    text = win.log.toPlainText().splitlines()
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(text[-lines:]))
    print('\n'.join(text[-lines:]))


def main():
    from PIL import Image

    packs.ensure_starter()
    if PACK not in [p['name'] for p in packs.list_packs()]:
        packs.create_pack(PACK, 'logo')
    img = Image.open(SRC_PNG).convert('RGBA')
    core_save = packs.__dict__  # noqa: F841
    from iconskin import core
    core.save_icon(img, packs.pack_path(PACK), '微信自检')

    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()

    # 自动确认所有弹窗
    QtWidgets.QMessageBox.question = staticmethod(
        lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Yes)

    state = {'row': None}

    def select_row():
        win.reload_packs(PACK)
        for r in range(win.table.rowCount()):
            if win.table.item(r, 0).text() == '微信自检':
                state['row'] = r
                win.table.selectRow(r)
                print('选中行', r)
                break
        if state['row'] is None:
            print('!! 没找到临时快捷方式')
            app.quit()
            return
        QtCore.QTimer.singleShot(800, do_apply)

    def do_apply():
        win.cb_pack.setCurrentText(PACK)
        win.on_preview()
        QtCore.QTimer.singleShot(600, win.on_apply)

    def finish():
        log_tail(win)
        print('--- 表格状态 ---')
        r = state['row']
        if r is not None:
            print(win.table.item(r, 0).text(), win.table.item(r, 3).text())
        app.quit()

    QtCore.QTimer.singleShot(9000, select_row)
    QtCore.QTimer.singleShot(26000, finish)
    app.exec()


if __name__ == '__main__':
    main()
