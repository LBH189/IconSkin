# -*- coding: utf-8 -*-
"""自检：系统图标（此电脑 / 回收站 / 网络 / 用户文件夹 / 文件夹）的注册表读写。

跑之前先把每个键、每个值原样记下来，跑完按快照精确还原，
不会把你自己已经应用好的图标覆盖掉。

用法：python tools/check_sys_icons.py
"""
import os
import sys
import winreg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from iconskin import targets as T      # noqa: E402

TEST_ICO = os.path.join(ROOT, 'assets', 'sysicons', '此电脑.ico')


def snapshot(items):
    snaps = []
    for t in items:
        path = T._system_reg_path(t)
        for name in T._system_value_names(t):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ) as k:
                    val, typ = winreg.QueryValueEx(k, name)
                snaps.append((path, name, val, typ))
            except OSError:
                snaps.append((path, name, None, None))
    return snaps


def restore(snaps):
    for path, name, val, typ in snaps:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as k:
            if val is None:
                try:
                    winreg.DeleteValue(k, name)
                except OSError:
                    pass
            else:
                winreg.SetValueEx(k, name, 0, typ, val)


def main():
    assert os.path.exists(TEST_ICO), '缺测试图标：%s' % TEST_ICO
    items = T.load_system_targets()
    snaps = snapshot(items)
    ok = 0
    try:
        for t in items:
            T.write_system_icon(t, TEST_ICO)
            back = T.read_system_icon(t)
            assert back == TEST_ICO, '%s 回读不一致：%s' % (t.label, back)
            ok += 1
            print('[ok] %s 写入并回读一致' % t.label)
        for t in items:
            T.write_system_icon(t, '')
            back = T.read_system_icon(t)
            assert back == '', '%s 清空后仍有值：%s' % (t.label, back)
            print('[ok] %s 清空后回到系统默认' % t.label)
    finally:
        restore(snaps)
        print('[ok] 已按快照还原（%d 个值）' % len(snaps))
    for t in items:
        print('[还原] %-6s %r' % (t.label, T.read_system_icon(t)))
    print('共 %d 项通过' % ok)


if __name__ == '__main__':
    main()
