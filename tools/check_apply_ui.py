# -*- coding: utf-8 -*-
"""检查主界面：图标墙一格一个程序（QQ 之类不再出现两格）、按钮叫「一键修改」、状态三态。

需要 QT_QPA_PLATFORM=windows（否则中文变方块）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fixture import ensure_pack, wait_for
from iconskin.app import MainWindow, QSS
from main import _install_zh

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '预览', '一键修改.png')

ROLE_KEY = QtCore.Qt.ItemDataRole.UserRole
ROLE_KIND = QtCore.Qt.ItemDataRole.UserRole + 1
ROLE_STATE = QtCore.Qt.ItemDataRole.UserRole + 2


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
        win.reload_packs(ensure_pack())
        wait_for(lambda: win.grid.count() > 0)
        pack_name = win.current_pack()

        check('主按钮叫「一键修改」', win.btn_apply.text() == '一键修改', win.btn_apply.text())
        check('左侧是图标墙（并排的格子）', win.grid.count() > 0,
              '%d 格' % win.grid.count())

        # 一个程序一格：同一 exe 的停靠栏项 + 桌面快捷方式合并
        labels = [win.grid.item(i).text() for i in range(win.grid.count())]
        dupes = sorted({n for n in labels if labels.count(n) > 1})
        check('图标墙里没有同名两格', not dupes, '重复：%s' % dupes if dupes else '')
        print('目标 %d 个 → 图标墙 %d 格' % (len(win.targets), len(labels)))
        win.grab().save(OUT)
        print('已保存', OUT)

        # 合并的那一格要能一起改：同一程序的两个入口都在 members 里
        idx = next((i for i in range(win.grid.count())
                    if win.grid.item(i).data(ROLE_KIND) == '停靠栏+桌面'), None)
        if idx is not None:
            t = win._target_of_item(win.grid.item(idx))
            kinds = {m.kind for m in win._members(t)}
            check('「停靠栏+桌面」格背后有两个入口', kinds == {'dock', 'desktop'}, kinds)

        # 三态
        idx, target = None, None
        icons = packs.pack_icons(pack_name)
        for i in range(win.grid.count()):
            t = win._target_of_item(win.grid.item(i))
            if t and packs.find_icon(icons, t.icon_name):
                idx, target = i, t
                break
        check('找到有图标的格子', idx is not None)
        if idx is not None:
            item = win.grid.item(idx)
            win._refresh_statuses(pack_name)
            wait_for(lambda: item.data(ROLE_STATE) == '已生成', 4000)
            check('未写入时显示「已生成」', item.data(ROLE_STATE) == '已生成',
                  item.data(ROLE_STATE))
            target.applied = True
            win._refresh_statuses(pack_name)
            wait_for(lambda: item.data(ROLE_STATE) == '已写入', 4000)
            check('写入后显示「已写入」', item.data(ROLE_STATE) == '已写入',
                  item.data(ROLE_STATE))
            tip = item.toolTip()
            check('「已写入」的说明提到刷新方式', '重启' in tip or 'F5' in tip,
                  tip.replace('\n', ' / '))
            check('提示里写了来源和图标名',
                  '来源' in tip and '图标名' in tip and '状态' in tip,
                  tip.splitlines()[1:4])
            target.applied = False
            win._refresh_statuses(pack_name)

        # 点一格，右边就出预览
        win.grid.setCurrentRow(2)
        QtWidgets.QApplication.processEvents()
        sel = win.selected_targets()
        check('点一格只选中一个', len(sel) == 1, [t.label for t in sel])
        check('右侧预览跟着换', bool(win.lbl_before.pixmap()) and not win.lbl_before.pixmap().isNull(),
              win.lbl_note.text())

        print('\n合计：%d 通过，%d 失败' % (state['ok'], state['fail']))
        app.quit()

    QtCore.QTimer.singleShot(6000, run)
    app.exec()
    return 0 if state['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
