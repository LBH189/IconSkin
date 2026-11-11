# -*- coding: utf-8 -*-
"""检查开始菜单 / 回收站能不能真的写进停靠栏，再原样还原。

**不动备份、不写 exe、不重启 Nexus**：直接改 1IconPath0 / 1IconPath10，
跑完按「跑之前那一刻的值」精确还原（原来没有这个值就直接删掉），
这样不会覆盖你手动换好的图标。
"""
import os
import sys
import winreg

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import packs
from iconskin import targets as T

DOCK = r'Software\WinSTEP2000\NeXuS\Docks'


def raw_get(name):
    """('exists', value) 或 ('missing', None)"""
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, DOCK)
    try:
        try:
            return 'exists', winreg.QueryValueEx(key, name)[0]
        except OSError:
            return 'missing', None
    finally:
        key.Close()


def raw_set(name, value):
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, DOCK, 0, winreg.KEY_SET_VALUE)
    try:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    finally:
        key.Close()


def raw_del(name):
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, DOCK, 0, winreg.KEY_SET_VALUE)
    try:
        winreg.DeleteValue(key, name)
    except OSError:
        pass
    finally:
        key.Close()


def main():
    targets = [t for t in T.load_dock_targets() if t.extra.get('system')]
    print('系统项：', [(t.label, '1IconPath%d' % t.extra['index']) for t in targets])
    if len(targets) != 2:
        print('× 没扫到两个系统项')
        return 1

    saved = {}
    for t in targets:
        n = '1IconPath%d' % t.extra['index']
        saved[n] = raw_get(n)
        print('跑之前 %s = %r' % (n, saved[n][1]))

    ok = {'pass': 0, 'fail': 0}

    def check(name, cond, extra=''):
        print(('  OK  ' if cond else '  ×   ') + name + (' ｜ ' + str(extra) if extra else ''))
        ok['pass' if cond else 'fail'] += 1

    try:
        for t in targets:
            want = os.path.join(packs.pack_path('图标库·霓虹'), t.icon_name + '.ico')
            n = '1IconPath%d' % t.extra['index']
            T.write_dock_icon(t, want)
            state, got = raw_get(n)
            check('%s 写进注册表' % t.label,
                  state == 'exists' and os.path.normcase(got or '') == os.path.normcase(want),
                  got)
            check('%s 图标文件存在' % t.label, os.path.exists(want), want)
            check('%s 回读一致' % t.label, T.read_dock_icon(t) == want)
    finally:
        for n, (state, value) in saved.items():
            if state == 'exists':
                raw_set(n, value)
            else:
                raw_del(n)
        for n in saved:
            print('已还原 %s = %r' % (n, raw_get(n)[1]))

    print('\n合计：%d 通过，%d 失败' % (ok['pass'], ok['fail']))
    return 0 if ok['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
