# -*- coding: utf-8 -*-
"""自检：走界面上的「导入图片」按钮链路（对话框用桩函数替代）。"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image
from PySide6 import QtCore, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(os.path.dirname(ROOT), 'icons-logo')
PACK = 'GUI图片包'


def main():
    tmp = tempfile.mkdtemp(prefix='iconskin_gui_')
    shutil.copyfile(os.path.join(SRC, '微信.png'), os.path.join(tmp, '微信.png'))
    img = Image.open(os.path.join(SRC, 'Edge.png')).convert('RGBA')
    white = Image.new('RGB', img.size, (255, 255, 255))
    white.paste(img, (0, 0), img)
    white.save(os.path.join(tmp, 'Microsoft Edge.jpg'), 'JPEG', quality=92)

    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()

    QtWidgets.QFileDialog.getOpenFileNames = staticmethod(
        lambda *a, **k: ([os.path.join(tmp, '微信.png'), os.path.join(tmp, 'Microsoft Edge.jpg')], ''))
    QtWidgets.QInputDialog.getText = staticmethod(lambda *a, **k: (PACK, True))

    def go():
        win.on_import_images()
        QtCore.QTimer.singleShot(9000, check)

    def check():
        icons = packs.pack_icons(PACK)
        print('包内图标:', sorted(icons))
        for name in sorted(icons):
            print(' ', name, os.path.getsize(icons[name]), 'bytes')
        print('--- 日志 ---')
        print(win.log.toPlainText()[-600:])
        packs.delete_pack(PACK)
        shutil.rmtree(tmp, ignore_errors=True)
        app.quit()

    QtCore.QTimer.singleShot(8000, go)
    app.exec()


if __name__ == '__main__':
    main()
