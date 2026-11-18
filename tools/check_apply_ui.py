# -*- coding: utf-8 -*-
"""检查主界面：一个程序只占一行（QQ 之类不再出现两次）、按钮叫「一键修改」、状态三态。

需要 QT_QPA_PLATFORM=windows（否则中文变方块）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '预览', '一键修改.png')


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()
    state = {'ok': 0, 'fail': 0}

    def check(name, cond, extra=''):
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + str(extra) if extra else ''))
        state['ok' if cond else 'fail'] += 1

    def run():
        win.cb_pack.setCurrentText('图标库·霓虹')
        QtWidgets.QApplication.processEvents()
        pack_name = win.current_pack()

        check('主按钮叫「一键修改」', win.btn_apply.text() == '一键修改', win.btn_apply.text())

        # 一个程序一行：同一 exe 的停靠栏项 + 桌面快捷方式合并
        labels = [win.table.item(r, 0).text() for r in range(win.table.rowCount())]
        dupes = sorted({n for n in labels if labels.count(n) > 1})
        check('列表里没有同名两行', not dupes, '重复：%s' % dupes if dupes else '')
        print('目标 %d 个 → 列表 %d 行' % (len(win.targets), len(labels)))
        win.grab().save(OUT)
        print('已保存', OUT)

        # 合并行要能一起改：同一程序的两个入口都在 members 里
        row = next((r for r in range(win.table.rowCount())
                    if win.table.item(r, 1).text() == '停靠栏+桌面'), None)
        if row is not None:
            t = win._target_at(row)
            members = win._members(t)
            kinds = {m.kind for m in members}
            check('「停靠栏+桌面」行背后有两个入口', kinds == {'dock', 'desktop'}, kinds)

        # 三态
        row, target = None, None
        icons = packs.pack_icons(pack_name)
        for r in range(win.table.rowCount()):
            t = win._target_at(r)
            if t and packs.find_icon(icons, t.icon_name):
                row, target = r, t
                break
        check('找到有图标的行', row is not None)
        if row is not None:
            win._refresh_statuses(pack_name)
            QtWidgets.QApplication.processEvents()
            check('未写入时显示「已生成」', win.table.item(row, 3).text() == '已生成',
                  win.table.item(row, 3).text())
            target.applied = True
            win._refresh_statuses(pack_name)
            QtWidgets.QApplication.processEvents()
            check('写入后显示「已写入」', win.table.item(row, 3).text() == '已写入',
                  win.table.item(row, 3).text())
            tip = win.table.item(row, 3).toolTip()
            check('「已写入」的说明提到刷新方式', '重启' in tip or 'F5' in tip, tip.replace('\n', ' / '))
            target.applied = False
            win._refresh_statuses(pack_name)

        print('\n合计：%d 通过，%d 失败' % (state['ok'], state['fail']))
        app.quit()

    QtCore.QTimer.singleShot(6000, run)
    app.exec()
    return 0 if state['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
