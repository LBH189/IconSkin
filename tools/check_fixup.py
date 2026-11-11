# -*- coding: utf-8 -*-
"""白图标修复链路自检：造一个图标指向丢失的快捷方式，诊断 → 修复 → 复查。"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import fixup, targets as T


def make_lnk(path, target, icon_loc):
    data = os.path.join(tempfile.gettempdir(), 'iconskin_test_lnk.json')
    with open(data, 'w', encoding='utf-8') as fh:
        json.dump({'file': path, 'target': target, 'icon': icon_loc}, fh, ensure_ascii=False)
    ps = '''
$it = Get-Content -LiteralPath '%s' -Raw -Encoding UTF8 | ConvertFrom-Json
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($it.file)
$s.TargetPath = $it.target
$s.IconLocation = $it.icon
$s.Save()
''' % data
    T.run_ps(ps)
    os.unlink(data)


def read_lnk(path):
    return T.run_ps(
        "$sh = New-Object -ComObject WScript.Shell; "
        "$s = $sh.CreateShortcut('%s'); "
        "Write-Output ('TARGET=' + $s.TargetPath); "
        "Write-Output ('ICON=' + $s.IconLocation)" % path)


def main():
    tmp = os.path.join(tempfile.gettempdir(), 'iconskin_white_test')
    os.makedirs(tmp, exist_ok=True)
    lnk = os.path.join(tmp, '白图标自检.lnk')
    bad_ico = os.path.join(tmp, '不存在的图标.ico')
    if os.path.exists(lnk):
        os.remove(lnk)
    make_lnk(lnk, r'C:\Windows\System32\notepad.exe', bad_ico + ',0')
    print('造的快捷方式：%s' % lnk)
    print(read_lnk(lnk).replace('\n', ' | '))

    t = T.Target('lnk:%s' % lnk, '白图标自检', 'desktop',
                 r'C:\Windows\System32\notepad.exe', '白图标自检',
                 {'file': lnk, 'current': bad_ico + ',0'})
    print('\n诊断：', fixup.diagnose(t))

    res = fixup.repair([t], None, log=lambda m: print('   ', m), restart=False,
                       clear_cache=False)
    print('\n修复结果：', res)
    print('修复后快捷方式：', read_lnk(lnk).replace('\n', ' | '))
    print('诊断（修复后）：', fixup.diagnose(t))

    os.remove(lnk)
    print('\n临时快捷方式已清理：存在=%s' % os.path.exists(lnk))


if __name__ == '__main__':
    main()
