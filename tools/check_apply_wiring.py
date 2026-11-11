# -*- coding: utf-8 -*-
"""检查「应用」按钮的接线：点了「只写入，先不重启」就必须 restart=False，
点了「应用并重启 Nexus」就必须 restart=True（把 apply_pack 换掉，不真写系统）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import app as APP
from iconskin import apply as A
from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

calls = []


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()
    ok = {'n': 0, 'bad': 0}

    def check(name, cond, extra=''):
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + str(extra) if extra else ''))
        ok['n' if cond else 'bad'] += 1

    def fake_apply(pack, items, only=None, log=None, restart=True):
        calls.append(restart)
        if log:
            log('假装写入 1 项')
        return {'dock': 1, 'lnk': 0, 'missing': [], 'unverified': [],
                'lnk_denied': 0, 'backup': None}

    orig_build = win.build_apply_box

    def build_and_click(label):
        def inner(pack, scope, plan):
            box, btn_yes, btn_plain = orig_build(pack, scope, plan)
            target = btn_plain if label == 'only' and btn_plain is not None else btn_yes
            QtCore.QTimer.singleShot(50, target.click)
            return box, btn_yes, btn_plain
        return inner

    def run():
        A.apply_pack = fake_apply
        win.cb_pack.setCurrentText('图标库·霓虹')
        QtWidgets.QApplication.processEvents()

        win.build_apply_box = build_and_click('only')
        win.on_apply()
        for _ in range(60):
            QtWidgets.QApplication.processEvents()
            if calls:
                break
            QtCore.QThread.msleep(100)
        check('点「只写入，先不重启」→ restart=False', calls and calls[-1] is False, calls)

        calls.clear()
        win.build_apply_box = build_and_click('restart')
        win.on_apply()
        for _ in range(60):
            QtWidgets.QApplication.processEvents()
            if calls:
                break
            QtCore.QThread.msleep(100)
        check('点「应用并重启 Nexus」→ restart=True', calls and calls[-1] is True, calls)

        checks = [w for w in win.log.toPlainText().splitlines() if '只写入' in w or '重启' in w]
        print('日志里关于重启的行：')
        for c in checks[:4]:
            print('   ', c)
        check('日志说明「只写入不重启」的后果', any('只写入' in c for c in checks))

        print('\n合计：%d 通过，%d 失败' % (ok['n'], ok['bad']))
        app.quit()

    QtCore.QTimer.singleShot(6000, run)
    app.exec()
    return 0 if ok['bad'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
