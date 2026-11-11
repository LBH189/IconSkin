# -*- coding: utf-8 -*-
"""检查应用前的清单确认框 + 状态三态（已生成 / 已写入 / 未生成）。

需要 QT_QPA_PLATFORM=windows（否则中文变方块）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import apply as A
from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '预览', '应用确认框.png')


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
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + extra if extra else ''))
        state['ok' if cond else 'fail'] += 1

    def run():
        win.cb_pack.setCurrentText('图标库·霓虹')
        QtWidgets.QApplication.processEvents()
        pack_name = win.current_pack()
        plan = A.plan_apply(pack_name, win.targets, None)
        print('清单：停靠栏 %d、桌面 %d、跳过无权限 %d、跳过缺图标 %d'
              % (len(plan['dock']), len(plan['lnk']), len(plan['blocked']),
                 len(plan['missing'])))

        box, btn_yes, btn_plain = win.build_apply_box(pack_name, '全部 %d 项' % len(win.targets), plan)
        box.show()
        QtWidgets.QApplication.processEvents()
        shot = box.grab()
        shot.save(OUT)
        print('已保存', OUT)

        labels = [b.text() for b in box.buttons()]
        print('按钮：', labels)
        check('有两个应用按钮 + 取消', len(labels) >= 2 and '取消' in labels, '/'.join(labels))
        check('能选「只写入不重启」', btn_plain is not None and btn_plain.text() == '只写入，先不重启')
        detail = box.detailedText()
        check('详细清单分节', '【停靠栏】' in detail and '【桌面快捷方式】' in detail,
              '%d 行' % len(detail.splitlines()))
        check('清单列了无权限的项', '需要管理员权限' in detail or not plan['blocked'])
        box.close()

        # 三态显示
        row = None
        for r in range(win.table.rowCount()):
            t = win._target_at(r)
            icons = packs.pack_icons(pack_name)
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
