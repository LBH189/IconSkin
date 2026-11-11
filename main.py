# -*- coding: utf-8 -*-
"""图标皮肤 IconSkin 启动入口。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from iconskin import packs
from iconskin.app import MainWindow, QSS


def _install_zh(app):
    """让 Qt 自带的按钮（是/否、Show Details…）显示成中文"""
    from PySide6 import QtCore
    from iconskin import packs
    candidates = [packs.asset_path('')]          # 打包后 assets 在 _MEIPASS 里
    try:
        base = os.path.dirname(QtCore.__file__)
        candidates.append(os.path.join(base, 'translations'))
        candidates.append(os.path.join(os.path.dirname(base), 'PySide6', 'translations'))
    except Exception:      # noqa: BLE001
        pass
    for folder in candidates:
        for name in ('qtbase_zh_CN.qm', 'qt_zh_CN.qm'):
            path = os.path.join(folder, name)
            if not os.path.exists(path):
                continue
            tr = QtCore.QTranslator(app)
            if tr.load(path):
                app.installTranslator(tr)
                app._zh_translator = tr      # 保持引用，否则会被回收
                return True
    return False


def main():
    from PySide6 import QtGui, QtWidgets

    packs.ensure_starter()
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
