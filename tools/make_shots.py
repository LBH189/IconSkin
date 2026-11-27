# -*- coding: utf-8 -*-
"""生成 README 用的四张界面图：图标墙、选中一格、鼠标皮肤、抠图。

图和代码一起放在 docs/screenshots，GitHub 上直接能看到。
"""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin.app import MainWindow, QSS
from main import _install_zh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'screenshots')


def make_demo():
    """造一张“白底 + 图标”的演示图，模拟用户随手拍/下载的图"""
    path = os.path.join(tempfile.gettempdir(), 'IconSkin-shot-cut.png')
    w, h = 780, 560
    bg = Image.new('RGBA', (w, h), (247, 249, 250, 255))
    logo = Image.open(os.path.join(ROOT, 'assets', 'app.png')).convert('RGBA')
    logo.thumbnail((320, 320), Image.LANCZOS)
    cx, cy = w // 2, h // 2
    bg.alpha_composite(logo, (cx - logo.width // 2, cy - logo.height // 2))
    bg.convert('RGB').save(path, 'PNG')
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    packs.custom_dir()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.settings.setValue('ui/geometry', QtCore.QByteArray())   # 别被上次记住的窗口位置覆盖
    win.resize(1000, 640)
    win.show()

    def save(name):
        path = os.path.join(OUT, name)
        win.grab().save(path)
        print('已保存', path, win.size().width(), win.size().height(), flush=True)

    tries = [0]
    tries4 = [0]

    def ready():
        items = [win.grid.item(i) for i in range(win.grid.count())]
        return bool(items) and all(not it.icon().isNull() for it in items)

    def step1():
        # 图标是后台一格一格画上去的，没画完就截会是一片空白
        tries[0] += 1
        if (not ready() or not win.targets) and tries[0] < 60:
            QtCore.QTimer.singleShot(500, step1)
            return
        save('1-图标墙.png')
        # 点一个真正的程序（QQ 这类），右栏出这一项的预览和上传框
        row = 3
        for i in range(win.grid.count()):
            if win.grid.item(i).text() in ('QQ', '微信', 'QQ音乐'):
                row = i
                break
        win.grid.setCurrentRow(row)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(1200, step2)

    def step2():
        save('2-单项换图.png')
        win.tabs.setCurrentIndex(1)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(1500, step3)

    def step3():
        save('3-鼠标皮肤.png')
        win.tabs.setCurrentIndex(2)
        QtWidgets.QApplication.processEvents()
        QtCore.QTimer.singleShot(900, step4)

    def step4():
        tries4[0] += 1
        if not win.targets and tries4[0] < 20:
            QtCore.QTimer.singleShot(500, step4)
            return
        page = win._ensure_cut_page()
        page.refresh()
        for i in range(page.cb_target.count()):
            if page.cb_target.itemText(i) in ('微信', 'QQ'):
                page.cb_target.setCurrentIndex(i)
                break
        page.load_file(make_demo())
        QtWidgets.QApplication.processEvents()
        page.on_auto()
        QtCore.QTimer.singleShot(600, wait4)

    def wait4():
        page = win.cut_page
        if page._job is not None:
            QtCore.QTimer.singleShot(400, wait4)
            return
        QtCore.QTimer.singleShot(700, step5)

    def step5():
        page = win.cut_page
        page.btn_brush.setChecked(True)
        page.on_brush_mode('erase')
        page.sl_brush.setValue(24)
        QtWidgets.QApplication.processEvents()
        # 画一笔圈住右下角，截图里能直接看到“手动圈画”
        cx, cy, rx, ry = 245, 450, 68, 58
        pts = []
        for i in range(25):
            a = i * 2.0 * math.pi / 24
            pts.append((int(cx + (rx + 7 * math.sin(3 * a)) * math.cos(a)),
                        int(cy + (ry + 5 * math.cos(2 * a)) * math.sin(a))))
        page.view._stroke = {'mode': 'erase', 'r': 20, 'points': pts}
        target = page.view._target_rect()
        ix, iy = pts[-1]
        page.view._hover = QtCore.QPoint(
            int(target.x() + (ix + 0.5) * target.width() / max(1, page.work.width)),
            int(target.y() + (iy + 0.5) * target.height() / max(1, page.work.height)))
        page.view.update()
        QtWidgets.QApplication.processEvents()
        save('4-抠图.png')
        page.view._stroke = None
        print('完成', flush=True)
        win._stop_jobs()
        app.quit()

    QtCore.QTimer.singleShot(8000, step1)
    app.exec()
    return 0


if __name__ == '__main__':
    sys.exit(main())
