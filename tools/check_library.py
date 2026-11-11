# -*- coding: utf-8 -*-
"""图标库窗口自检：新建空包 → 导入图片 → 预览刷新 → 删除 → 使用这一套。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6 import QtGui, QtWidgets  # noqa: E402

from iconskin import packs  # noqa: E402
from iconskin.app import QSS  # noqa: E402
from iconskin.library import LibraryDialog  # noqa: E402

TMP = '窗口自检包'


def main():
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    packs.ensure_starter()
    packs.delete_pack(TMP)

    dlg = LibraryDialog(None, current_pack='纯logo版')

    # 1) 新建空包
    packs.create_pack(TMP, 'logo')
    dlg.refresh(select=TMP)
    print('① 新建空包：列表里能找到 =', TMP in [p['name'] for p in dlg.packs],
          '｜ 空包提示 =', dlg.grid.count() == 1)

    # 2) 导入图片（png 文件名当图标名，同名覆盖）
    src = [os.path.join(ROOT, 'icons-logo', '微信.png'),
           os.path.join(ROOT, 'icons-logo', '豆包.png')]
    if not all(os.path.exists(p) for p in src):
        src = [os.path.join(ROOT, 'starterpacks', '纯logo版', f)
               for f in os.listdir(os.path.join(ROOT, 'starterpacks', '纯logo版'))
               if f.lower().endswith('.png')][:2]
    res = packs.import_images(src, TMP)
    pack_name, ok_names, fails = res
    print('② 导入图片：包 =', pack_name, '｜ 成功 =', len(ok_names), '｜ 失败 =', len(fails))
    dlg.refresh(select=pack_name)
    print('   预览格子 =', dlg.grid.count(), '｜ 缩略图空 =',
          len([w for w in dlg.grid_host.findChildren(QtWidgets.QLabel) if w.text() == '?']))

    # 3) 删除这一套
    packs.delete_pack(TMP)
    dlg.refresh(select=pack_name)
    print('③ 删除后还在列表里 =', TMP in [p['name'] for p in dlg.packs])

    # 4) 使用这一套
    dlg.list.setCurrentRow(0)
    dlg.on_use()
    print('④ 使用这一套：picked =', dlg.picked, '｜ 对话框关闭 =', not dlg.isVisible())


if __name__ == '__main__':
    main()
