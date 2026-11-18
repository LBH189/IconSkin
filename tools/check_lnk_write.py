# -*- coding: utf-8 -*-
"""验证新的 .lnk 写入方式：只改 IconLocation，不抹掉快捷方式的其它属性。

做法：造一个带 Arguments / WorkingDirectory / Description / Hotkey 的快捷方式，
用 T.write_lnk_icons 换图标，再把所有属性读回来对比。
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import packs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fixture import ensure_pack
from iconskin import targets as T

PS_READ = r'''
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut('__FILE__')
[ordered]@{ target = $s.TargetPath; args = $s.Arguments; dir = $s.WorkingDirectory;
            desc = $s.Description; icon = $s.IconLocation; hotkey = $s.Hotkey } |
ConvertTo-Json -Compress
'''


def read_all(lnk):
    out = T.run_ps(PS_READ.replace('__FILE__', lnk.replace("'", "''")))
    line = [l for l in out.strip().splitlines() if l.strip().startswith('{')]
    return json.loads(line[-1]) if line else {}


def main():
    packs.ensure_starter()
    tmp = tempfile.mkdtemp(prefix='iconskin_lnk_')
    lnk = os.path.join(tmp, '属性保留.lnk')

    payload = '\r\n'.join([
        "$sh = New-Object -ComObject WScript.Shell",
        "$s = $sh.CreateShortcut('%s')" % lnk,
        "$s.TargetPath = '%s'" % os.path.join(os.environ.get('SystemRoot', r'C:\Windows'),
                                              'System32', 'notepad.exe'),
        "$s.Arguments = '--demo --x=1'",
        "$s.WorkingDirectory = '%s'" % tmp,
        "$s.Description = '属性保留测试'",
        "$s.IconLocation = '%s,0'" % os.path.join(os.environ.get('SystemRoot', r'C:\Windows'),
                                                  'System32', 'shell32.dll'),
        "$s.Save()",
    ])
    T.run_ps(payload)

    before = read_all(lnk)
    print('改前：', before)

    icons = packs.pack_icons(ensure_pack())
    ico = packs.find_icon(icons, '微信') or next(iter(icons.values()), None)
    if not ico:
        print('找不到测试图标，退出')
        return 1
    res = T.write_lnk_icons([(lnk, ico + ',0')])
    print('写入结果：', res)

    after = read_all(lnk)
    print('改后：', after)

    checks = [
        ('图标已换', os.path.normcase(after.get('icon', '').split(',')[0]) == os.path.normcase(ico)),
        ('目标不变', after.get('target') == before.get('target')),
        ('参数不变', after.get('args') == before.get('args')),
        ('起始位置不变', after.get('dir') == before.get('dir')),
        ('备注不变', after.get('desc') == before.get('desc')),
        ('没有失败项', not res['failed']),
    ]
    allok = True
    for name, cond in checks:
        print(('  OK  ' if cond else '  ×   ') + name)
        allok = allok and cond
    try:
        os.unlink(lnk)
        os.rmdir(tmp)
    except OSError:
        pass
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())
