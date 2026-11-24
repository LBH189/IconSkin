# -*- coding: utf-8 -*-
"""检查界面流畅度和内存占用。

看四件事：
1. 刷新图标墙时界面有没有卡住（用 40ms 定时器量事件循环的最大空档）；
2. 一次刷新到底起了几次 PowerShell（一次就是一秒上下，这是以前卡死的根源）；
3. 反复刷新以后内存涨不涨（图标缓存要有上限）；
4. 收进托盘清缓存以后，内存有没有掉下来。

需要 QT_QPA_PLATFORM=windows（否则中文变方块）。
"""
import gc
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6 import QtCore, QtGui, QtWidgets

from iconskin import packs, targets as T
from iconskin.app import MainWindow, QSS
from _fixture import ensure_pack, wait_for


def rss_mb():
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1048576.0
    except Exception:       # noqa: BLE001
        return -1.0


def main():
    packs.ensure_starter()
    app = QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    app.setFont(QtGui.QFont('Microsoft YaHei UI', 9))
    win = MainWindow()
    win.show()

    state = {'ok': 0, 'fail': 0}

    def check(name, cond, extra=''):
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + str(extra) if extra else ''))
        state['ok' if cond else 'fail'] += 1

    def idle(timeout=30000):
        return wait_for(lambda: not any(j.isRunning() for j in win.jobs), timeout)

    wait_for(lambda: bool(win.targets), 30000)
    idle()
    win.reload_packs(ensure_pack())
    wait_for(lambda: win.grid.count() > 0, 10000)
    idle()

    print('目标 %d 个 / 图标墙 %d 格 / 启动后内存 %.1f MB'
          % (len(win.targets), win.grid.count(), rss_mb()))
    check('扫描完后界面切回空闲', not any(j.isRunning() for j in win.jobs))

    # ---- 刷新时的界面卡顿 ----
    gaps = []
    last = [time.time()]

    def tick():
        now = time.time()
        gaps.append((now - last[0]) * 1000.0)
        last[0] = now

    probe = QtCore.QTimer()
    probe.setInterval(40)
    probe.timeout.connect(tick)
    probe.start()

    T.PS_CALLS[0] = 0
    win._trim_memory()          # 缓存清空，让这一轮真的去解图标（最坏情况）
    idle()
    t0 = time.time()
    for _ in range(3):
        win._refresh_statuses(win.current_pack())
        idle()
    cost = time.time() - t0
    probe.stop()

    worst = max(gaps) if gaps else 0.0
    ps = T.PS_CALLS[0]
    print('三次刷新共 %.1f 秒，期间最长界面空档 %.0f ms，PowerShell %d 次'
          % (cost, worst, ps))
    check('刷新时界面不会长时间没响应（<300ms）', worst < 300, '%.0f ms' % worst)
    check('刷新一次不动不动就去起 PowerShell（≤1 次）', ps <= 3, '%d 次' % ps)

    # ---- 内存：反复刷新不涨 ----
    base = rss_mb()
    for i in range(6):
        win.reload_packs(ensure_pack())
        win._refresh_statuses(win.current_pack())
        idle()
        wait_for(lambda: True, 200)
    gc.collect()
    after = rss_mb()
    print('反复刷 6 轮：%.1f MB → %.1f MB' % (base, after))
    check('反复刷新后内存不持续上涨（+40MB 以内）', after - base < 40,
          '+%.1f MB' % (after - base))
    check('单张图标缓存有条数上限', len(win._pil_cache) <= 256, '%d 条' % len(win._pil_cache))
    check('原图缓存有条数上限', len(win._src_cache) <= 64, '%d 条' % len(win._src_cache))

    # ---- 收进托盘清缓存 ----
    win._trim_memory()
    gc.collect()
    wait_for(lambda: True, 300)
    trimmed = rss_mb()
    print('清缓存后：%.1f MB（之前 %.1f MB）' % (trimmed, after))
    check('收进托盘后缓存清空', not win._pil_cache and not win._src_cache)
    check('收进托盘后内存有回落', trimmed <= after, '%.1f MB' % (trimmed - after))

    print('\n合计：%d 通过，%d 失败' % (state['ok'], state['fail']))
    win._stop_jobs()
    app.quit()
    return 0 if state['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
