# -*- coding: utf-8 -*-
"""检查「一键修改」的接线：不弹确认框，直接写；停靠栏有改动且 Nexus 在跑就重启它。

把 apply_pack 换成假的，不真写系统。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import apply as A
from iconskin import packs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fixture import ensure_pack
from iconskin import targets as T
from iconskin.app import MainWindow, QSS
from main import _install_zh

calls = []
total = []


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

    def fake_apply(pack, items, only=None, log=None, restart=True, **kw):
        calls.append(restart)
        total.append(restart)
        if log:
            log('假装写入 1 项')
        return {'dock': 1, 'lnk': 1, 'sys': 0, 'missing': [], 'unverified': [],
                'lnk_denied': 0, 'backup': None}

    def run():
        A.apply_pack = fake_apply
        win.reload_packs(ensure_pack())
        QtWidgets.QApplication.processEvents()

        def click_and_wait():
            win.on_apply()          # 不该弹框，应当直接开跑
            for _ in range(60):
                QtWidgets.QApplication.processEvents()
                if calls:
                    break
                QtCore.QThread.msleep(100)

        T.nexus_alive = lambda: False
        click_and_wait()
        check('Nexus 没在跑 → restart=False', calls and calls[-1] is False, calls)

        calls.clear()
        T.nexus_alive = lambda: True
        click_and_wait()
        check('Nexus 在跑 → restart=True', calls and calls[-1] is True, calls)

        check('两次点击只调两次 apply_pack', len(total) == 2, total)
        log = [l for l in win.log.toPlainText().splitlines() if '一键修改' in l]
        check('日志写了本次会改多少项', bool(log), log[-1] if log else '（空）')

        print('\n合计：%d 通过，%d 失败' % (ok['n'], ok['bad']))
        app.quit()

    QtCore.QTimer.singleShot(6000, run)
    app.exec()
    return 0 if ok['bad'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
