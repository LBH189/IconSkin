# -*- coding: utf-8 -*-
"""验证「应用」的写入链路：临时 lnk 写图标 → 回读；并检查备份文件内容。

不碰停靠栏、不重启 Nexus；数据目录也指到临时目录，不会污染真实 packs / backups。
"""
import json
import os
import sys
import tempfile

HOME = tempfile.mkdtemp(prefix='iconskin_write_')
os.environ['ICONSKIN_HOME'] = HOME          # 必须在导入 iconskin 之前设好
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import apply as A           # noqa: E402
from iconskin import packs                # noqa: E402
from iconskin import targets as T         # noqa: E402


def main():
    packs.create_pack('测试包', 'logo')
    src_ico = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'packs', '图标库·玻璃', '微信.ico')
    import shutil
    shutil.copyfile(src_ico, os.path.join(packs.pack_path('测试包'), '微信.ico'))

    lnk = os.path.join(HOME, '链路检查.lnk')
    T.run_ps('''
$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut("%s")
$s.TargetPath = "%%SystemRoot%%\\System32\\notepad.exe"
$s.Save()
Write-Output 'ok'
''' % lnk.replace('\\', '\\\\'))
    print('临时快捷方式：', os.path.exists(lnk))

    ico = packs.find_icon(packs.pack_icons('测试包'), '微信')
    print('用图标：', os.path.basename(ico or ''))

    fake = T.Target('lnk:' + lnk, '链路检查', 'desktop', path=lnk, icon_name='微信',
                    extra={'file': lnk, 'current': ''})
    res = A.apply_pack('测试包', [fake], only_keys={fake.key}, restart=False,
                       log=lambda m: print('   ', m))
    print('返回：', {k: res[k] for k in ('dock', 'lnk', 'missing')})
    got = T.read_lnk_icon(lnk)
    print('回读 IconLocation：', got)
    ok = os.path.normcase(got.split(',')[0]) == os.path.normcase(ico)

    backup = res.get('backup')
    data = {}
    if backup and os.path.exists(backup):
        with open(backup, encoding='utf-8') as fh:
            data = json.load(fh)
    recorded = lnk in data.get('desktop', {})
    print('① 写入+回读一致：', ok)
    print('② 备份里记下了这个 lnk：', recorded, '（%s）'
          % (os.path.basename(backup) if backup else '无'))

    fake2 = T.Target('lnk:2', '不存在的程序', 'desktop', path=lnk,
                     icon_name='不存在的程序', extra={'file': lnk, 'current': ''})
    res2 = A.apply_pack('测试包', [fake2], only_keys={fake2.key}, restart=False)
    print('③ 包里没有的进 missing：', res2['missing'])

    # ④ 单项还原：只回滚这一项
    A.revert_one(fake, log=lambda m: print('   ', m))
    back = T.read_lnk_icon(lnk)
    print('④ 单项还原后 IconLocation：', repr(back))

    # ⑤ 预演清单：不写任何东西也能算出会改哪些
    plan = A.plan_apply('测试包', [fake], only_keys={fake.key})
    print('⑤ 预演：', {k: plan[k] for k in ('dock', 'lnk', 'blocked', 'missing')})

    shutil.rmtree(HOME, ignore_errors=True)
    return 0 if (ok and recorded and res2['missing'] and plan['lnk']) else 1


if __name__ == '__main__':
    sys.exit(main())
