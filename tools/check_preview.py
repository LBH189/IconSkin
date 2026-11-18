# -*- coding: utf-8 -*-
"""检查「参数一动预览就变」和「未生成行有原因提示」。

用法：QT_QPA_PLATFORM=windows（必须，否则中文变方块）
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fixture import ensure_pack
from iconskin.app import MainWindow, QSS


def pix_hash(label):
    pm = label.pixmap()
    if pm is None or pm.isNull():
        return ''
    img = pm.toImage()
    return hashlib.md5(img.bits().tobytes()).hexdigest()[:10]


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()
    result = {'ok': 0, 'fail': 0}

    def check(name, cond, extra=''):
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + extra if extra else ''))
        result['ok' if cond else 'fail'] += 1

    def run():
        # ① 未生成行有没有原因提示
        win.reload_packs(ensure_pack())
        QtWidgets.QApplication.processEvents()
        tip_rows = []
        for r in range(win.table.rowCount()):
            item = win.table.item(r, 3)
            if item and item.text() == '未生成':
                tip_rows.append((item.text(), item.toolTip()))
        print('未生成行 %d 个' % len(tip_rows))
        for _t, tip in tip_rows[:3]:
            print('   提示：', tip.replace('\n', ' / '))
        check('未生成行都有原因提示',
              bool(tip_rows) and all(t.strip() for _t, t in tip_rows),
              '%d 行' % len(tip_rows))

        # ② 选中一项 → 自动出预览
        row = next((r for r in range(win.table.rowCount())
                    if '汽水' in win.table.item(r, 0).text()), 0)
        win.table.selectRow(row)
        win.on_preview()
        QtWidgets.QApplication.processEvents()
        base = pix_hash(win.lbl_after)
        check('选中后处理后有图', bool(base), base)

        # ③ 切换处理方式 → 不点按钮，预览自己变
        for rb in win.mode_group.buttons():
            if rb.property('mode') == 'keep':
                rb.setChecked(True)
                break
        for _ in range(12):
            QtWidgets.QApplication.processEvents()
            QtCore.QThread.msleep(40)
        h_keep = pix_hash(win.lbl_after)
        check('换处理方式后预览自动更新', h_keep != base, '%s → %s' % (base, h_keep))

        # ④ 拖色差滑块 → 预览自己变（先切到「按色差抠底板」）
        for rb in win.mode_group.buttons():
            if rb.property('mode') == 'tolerance':
                rb.setChecked(True)
                break
        QtWidgets.QApplication.processEvents()
        win.slider.setValue(30)
        for _ in range(12):
            QtWidgets.QApplication.processEvents()
            QtCore.QThread.msleep(40)
        h30 = pix_hash(win.lbl_after)
        win.slider.setValue(80)
        for _ in range(12):
            QtWidgets.QApplication.processEvents()
            QtCore.QThread.msleep(40)
        h80 = pix_hash(win.lbl_after)
        check('拖色差滑块预览自动更新', h80 != h30, '30→%s  80→%s' % (h30, h80))

        # ⑤ 说明文字跟着变
        check('底部说明跟着更新', '抠' in win.lbl_note.text() or '原图' in win.lbl_note.text(),
              win.lbl_note.text())

        print('\n合计：%d 通过，%d 失败' % (result['ok'], result['fail']))
        app.quit()

    QtCore.QTimer.singleShot(6000, run)
    app.exec()
    return 0 if result['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
