# -*- coding: utf-8 -*-
"""「更改」列 + 拖放 + 从库挑图标：逻辑自检（不写系统，只验证转换与手势）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PIL import Image  # noqa: E402
from PySide6 import QtGui, QtWidgets  # noqa: E402

from iconskin import core, packs  # noqa: E402
from iconskin.app import QSS, MainWindow, image_to_icon  # noqa: E402
from iconskin.library import LibraryDialog, TileButton  # noqa: E402

TMP = '更改自检包'


def pump(app, seconds=1.0):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def main():
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    packs.ensure_starter()

    win = MainWindow()
    win.show()
    for _ in range(30):
        pump(app, 0.3)
        if win.table.rowCount():
            break

    # 1) 第五列每行都有「更改」按钮
    rows = win.table.rowCount()
    btns = sum(1 for r in range(rows) if win.table.cellWidget(r, 4) is not None)
    print('① 表格 %d 列，%d 行，带「更改」按钮的行 %d' % (win.table.columnCount(), rows, btns))

    # 2) 筛选时按钮跟着行一起隐藏
    win._apply_filter('qq')
    pump(app, 0.3)
    hidden_rows = [r for r in range(rows) if win.table.isRowHidden(r)]
    hidden_cells = [r for r in range(rows)
                    if win.table.cellWidget(r, 4) is not None
                    and not win.table.cellWidget(r, 4).isVisible()]
    print('② 筛选后隐藏行 %d 个，跟着隐藏的按钮 %d 个' % (len(hidden_rows), len(hidden_cells)))
    win._apply_filter('')
    pump(app, 0.2)

    # 3) 挑图标模式：点一个图标就带出 (包, 图标名, 路径)
    dlg = LibraryDialog(win, '图标库·玻璃', pick=True)
    dlg.show()
    pump(app, 0.5)
    tiles = dlg.grid_host.findChildren(TileButton)
    print('③ 挑图标模式：可点格子 %d 个，"使用这一套"隐藏 = %s'
          % (len(tiles), not dlg.btn_use.isVisible()))
    ico = packs.pack_icons('图标库·玻璃')['微信']
    dlg.on_pick_icon('图标库·玻璃', '微信', ico)
    print('   选中结果 =', dlg.picked_icon)
    dlg.close()

    # 4) 图片 → 多尺寸 ico（写到临时包，验完删掉）
    src_png = os.path.join(packs.pack_path('纯logo版'), '微信.png')
    img, note = image_to_icon(src_png, core.Params('logo', None, 22))
    packs.create_pack(TMP, 'logo')
    core.save_icon(img, packs.pack_path(TMP), '微信')
    out = os.path.join(packs.pack_path(TMP), '微信.ico')
    with Image.open(out) as im:
        sizes = sorted(im.info.get('sizes', set()))
    print('④ png → ico：%s ｜ 尺寸 %s' % (note, [s[0] for s in sizes]))
    packs.delete_pack(TMP)
    print('临时包已删除：', not os.path.isdir(packs.pack_path(TMP)))

    # 5) ico 走同一入口也不报错
    img2, note2 = image_to_icon(os.path.join(ROOT, 'assets', 'app.ico'),
                                core.Params('logo', None, 22))
    print('⑤ ico 直接读：%s ｜ %s' % (note2, img2.size))


if __name__ == '__main__':
    main()
