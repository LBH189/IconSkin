# -*- coding: utf-8 -*-
"""检查「库里的图标能不能真的应用到目标上」。

对每一套包 × 每一个目标，跑 apply.resolve_icon_for：
  - 能不能匹配到（名字 / 别名 / 同程序换名）
  - 匹配到的 ico 能不能打开、里面有几个尺寸
最后用一个临时快捷方式走一遍真实的 IconLocation 写入并回读，证明链路通。

只写临时目录，不动停靠栏、不重启 Nexus。
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image                       # noqa: E402

from iconskin import apply as A             # noqa: E402
from iconskin import packs                  # noqa: E402
from iconskin import targets as T           # noqa: E402


def main():
    dock = T.load_dock_targets()
    desk = T.load_desktop_targets()
    allt = dock + desk
    groups = T.link_groups(allt)
    print('目标：停靠栏 %d + 桌面 %d = %d，自动对接 %d 组\n'
          % (len(dock), len(desk), len(allt),
             len([k for k, v in groups.items() if len(v) > 1])))

    rows = []
    for p in packs.list_packs():
        name = p['name']
        icons = packs.pack_icons(name)
        info = packs.verify_pack(name)
        hit, miss, bad = 0, [], []
        for t in allt:
            ico = A.resolve_icon_for(t, icons, groups)
            if not ico:
                miss.append('%s（%s）' % (t.label, t.icon_name))
                continue
            try:
                with Image.open(ico) as im:
                    im.load()
                    n = len(getattr(im, 'ico', im).sizes()) if hasattr(im, 'ico') else 1
                if n < 2:
                    bad.append('%s：只有 %d 个尺寸' % (os.path.basename(ico), n))
            except Exception as e:      # noqa: BLE001
                bad.append('%s：%s' % (os.path.basename(ico), e))
                continue
            hit += 1
        rows.append((name, len(icons), hit, len(miss), miss, bad, info))

    print('%-14s %5s %6s %6s %s' % ('包', '图标', '能应用', '对不上', '备注'))
    for name, n, hit, miss_n, miss, bad, info in rows:
        note = ''
        if info['empty']:
            note = '空包'
        elif bad:
            note = '坏图标 %d 个' % len(bad)
        print('%-14s %5d %6d %6d  %s' % (name, n, hit, miss_n, note))
        if miss:
            print('        对不上：%s' % '、'.join(miss[:8]))
        if bad:
            print('        坏图标：%s' % '；'.join(bad[:4]))

    # 真实链路：临时 lnk 写 IconLocation 再读回
    lib = [r for r in rows if r[0].startswith('图标库') and r[2] > 0]
    if not lib:
        print('没有可用的图标库，跳过写入测试')
        return 1
    pack_name = lib[0][0]
    demo = next(t for t in desk if A.resolve_icon_for(t, packs.pack_icons(pack_name), groups))
    ico = A.resolve_icon_for(demo, packs.pack_icons(pack_name), groups)
    tmpdir = tempfile.mkdtemp(prefix='iconskin_check_')
    lnk = os.path.join(tmpdir, '链路检查.lnk')
    T.run_ps(r'''
$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut("%s")
$s.TargetPath = "%s"
$s.Save()
''' % (lnk, os.environ.get('COMSPEC', r'C:\Windows\System32\cmd.exe')))
    T.write_lnk_icons([(lnk, ico + ',0')])
    got = T.read_lnk_icon(lnk) if hasattr(T, 'read_lnk_icon') else ''
    print('\n写入链路：%s → %s' % (pack_name, demo.label))
    print('  目标 lnk：%s' % lnk)
    print('  写入的 ico：%s' % ico)
    print('  回读 IconLocation：%s' % (got or '（未回读）'))
    ok = got and os.path.normcase(got.split(',')[0]) == os.path.normcase(ico)
    print('  结果：%s' % ('通过' if ok else '回读不一致'))
    try:
        os.unlink(lnk)
        os.rmdir(tmpdir)
    except OSError:
        pass
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
