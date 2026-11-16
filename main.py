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


def _fix_lnk_mode(argv):
    """管理员身份被拉起来时走这里：只写快捷方式图标的 IconLocation，写完就退

    参数：--fix-lnk=<json> --fix-result=<json>
    不动界面、不留窗口，结果写进 result 文件给外面那次读。
    """
    import json
    from iconskin import targets as T

    def arg(name):
        for a in argv:
            if a.startswith(name + '='):
                return a[len(name) + 1:].strip('"')
        return ''

    data_file = arg('--fix-lnk')
    result_file = arg('--fix-result')
    if not data_file:
        return 1
    try:
        with open(data_file, 'r', encoding='utf-8') as fh:
            items = json.load(fh)
        pairs = [(it['file'], it['icon']) for it in items]
    except (OSError, ValueError, KeyError):
        return 1
    res = T.write_lnk_icons(pairs)
    if result_file:
        with open(result_file, 'w', encoding='utf-8') as fh:
            json.dump({'ok': res.get('ok') or [],
                       'failed': [list(x) for x in (res.get('failed') or [])]},
                      fh, ensure_ascii=False)
    return 0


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
    if any(a.startswith('--fix-lnk=') for a in sys.argv[1:]):
        sys.exit(_fix_lnk_mode(sys.argv[1:]))
    main()
