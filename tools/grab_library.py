# -*- coding: utf-8 -*-
"""把「图标库」窗口离屏渲染成图，顺便自检包列表/缩略图是否都出来了。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6 import QtGui, QtWidgets  # noqa: E402

from iconskin import packs  # noqa: E402
from iconskin.app import QSS  # noqa: E402
from iconskin.library import LibraryDialog, TileButton  # noqa: E402


def main():
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    packs.ensure_starter()

    name = sys.argv[1] if len(sys.argv) > 1 else '纯logo版'
    dlg = LibraryDialog(None, current_pack=name)
    dlg.show()
    for _ in range(6):
        app.processEvents()

    print('包列表：%d 套' % dlg.list.count())
    for i in range(dlg.list.count()):
        print('  -', dlg.list.item(i).text())
    print('当前预览：%s ｜ 格子 %d 个' % (dlg.lbl_pack.text(), dlg.grid.count()))
    guards = [w for w in dlg.grid_host.findChildren(QtWidgets.QLabel)]
    blanks = [g for g in guards if g.text() == '?']
    print('缩略图读不出的：%d 个' % len(blanks))

    # 切到「图标库·抽象」这一套，让截图里直接能看到抽象图标
    target = None
    for i in range(dlg.list.count()):
        if '抽象' in dlg.list.item(i).text():
            target = i
            break
    dlg.list.setCurrentRow(2 if target is None else target)
    dlg.list.scrollToItem(dlg.list.item(dlg.list.currentRow()))
    for _ in range(4):
        app.processEvents()
    print('切到：%s ｜ 格子 %d 个' % (dlg.lbl_pack.text(), dlg.grid.count()))

    out = os.path.join(ROOT, '预览', '图标库窗口.png')
    dlg.grab().save(out)
    print('已输出：%s  %dx%d' % (out, dlg.width(), dlg.height()))

    # 挑图标模式（主界面「更改」→「从图标库里挑一张」）
    dlg2 = LibraryDialog(None, '图标库·玻璃', pick=True)
    dlg2.show()
    for _ in range(6):
        app.processEvents()
    print('挑图标模式格子：%d 个' % len(dlg2.grid_host.findChildren(TileButton)))
    out2 = os.path.join(ROOT, '预览', '图标库挑图.png')
    dlg2.grab().save(out2)
    print('已输出：%s' % out2)


if __name__ == '__main__':
    main()
