# -*- coding: utf-8 -*-
"""检查「拖一张图给某一格」到底写了哪几处。

空格子背后常是「停靠栏 + 桌面」两个入口，以前只写选中的那一个，桌面上就一直
是旧图标。这个自检把写系统的动作换成假的，只看它有没有把整组都写一遍。

真机不需要管理员：写入函数全部被替换掉了，custom 目录也指向临时目录。
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP_HOME = os.path.join(tempfile.gettempdir(), 'iconskin_home_test')
os.environ['ICONSKIN_HOME'] = TMP_HOME

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs
from iconskin import targets as T
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fixture import wait_for
from iconskin.app import MainWindow, QSS
from main import _install_zh

SAMPLE = os.path.join(TMP_HOME, '..', 'iconskin_sample.png')


def make_sample():
    """随便干一张 64×64 的图当上传素材"""
    from PIL import Image
    path = os.path.abspath(SAMPLE)
    Image.new('RGB', (64, 64), (60, 170, 190)).save(path)
    return path


def main():
    packs.custom_dir()
    app = QtWidgets.QApplication([])
    _install_zh(app)
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()

    dock_calls, lnk_calls = [], []
    ok = {'n': 0, 'bad': 0}

    def check(name, cond, extra=''):
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + str(extra) if extra else ''))
        ok['n' if cond else 'bad'] += 1

    wait_for(lambda: bool(win.targets), 30000)
    wait_for(lambda: win.grid.count() > 0, 30000)
    for j in win.jobs:
        while j.isRunning():
            QtWidgets.QApplication.processEvents()
            time.sleep(0.02)

    # 找一个「停靠栏 + 桌面」都在的格子
    idx = None
    for i in range(win.grid.count()):
        t = win._target_of_item(win.grid.item(i))
        if t is None:
            continue
        kinds = {m.kind for m in win._members(t)}
        if {'dock', 'desktop'} <= kinds:
            idx = i
            break
    check('找到「停靠栏+桌面」的格子', idx is not None)
    if idx is None:
        app.quit()
        return 1
    t0 = win._target_of_item(win.grid.item(idx))

    # 把写系统的动作全换成假的
    T.write_dock_icon = lambda t, loc: dock_calls.append((t.key, loc))
    T.write_lnk_icons = lambda pairs: (lnk_calls.extend(pairs) or
                                       {'ok': [f for f, _l in pairs], 'failed': []})
    T.write_lnk_icons_elevated = lambda pairs, timeout=120: (
        lnk_calls.extend(pairs) or {'ok': [f for f, _l in pairs], 'failed': [],
                                    'denied': False})
    T.lnk_writable = lambda p: True
    T.refresh_icon_cache = lambda: None
    T.nexus_path = lambda: ''
    T.restart_nexus = lambda exe='': 1234

    img = make_sample()
    before = len(dock_calls) + len(lnk_calls)
    win._apply_image_to(t0, img)
    deadline = time.time() + 30
    while time.time() < deadline:
        QtWidgets.QApplication.processEvents()
        if any('正在把' not in l and '写好了' in l for l in win.log.toPlainText().splitlines()):
            break
        time.sleep(0.02)
    for j in win.jobs:
        while j.isRunning():
            QtWidgets.QApplication.processEvents()
            time.sleep(0.02)

    check('拖图后停靠栏写了', len(dock_calls) > 0, dock_calls)
    desktop_pairs = [p for p in lnk_calls if p[0].lower().endswith('.lnk')]
    check('拖图后桌面快捷方式也写了', bool(desktop_pairs), desktop_pairs)
    stem = packs.custom_icon_stem(t0)
    want = packs.custom_icon_path(t0)
    check('custom 里存的是这一项自己那张',
          os.path.exists(want), os.path.basename(want))
    check('写进去的路径就是 custom 那张',
          all(os.path.normcase(p[1].split(',')[0]) == os.path.normcase(want)
              for p in desktop_pairs) if desktop_pairs else False,
          [p[1] for p in desktop_pairs])
    wrote_hint = [l for l in win.log.toPlainText().splitlines() if '写好了' in l]
    check('日志说明了停靠栏/桌面各写了几个', bool(wrote_hint), wrote_hint[-1] if wrote_hint else '')
    _ = stem

    print('\n合计：%d 通过，%d 失败' % (ok['n'], ok['bad']))
    win._stop_jobs()
    app.quit()
    return 0 if ok['bad'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
