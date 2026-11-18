# -*- coding: utf-8 -*-
"""校验 packs 目录里现有的图标包：包完整、图标齐全、真的能写进快捷方式。

    python tools/check_style_packs.py

工作副本里 packs\\ 可能还没铺开（第一次运行程序时才从 starterpacks 复制），
脚本会先 ensure_starter() 补一遍，不会覆盖已有的包。
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image                                # noqa: E402

from iconskin import packs, targets as T              # noqa: E402

PACKS = tuple(p['name'] for p in packs.list_packs())
OK, FAIL = [], []


def check(name, cond, detail=''):
    (OK if cond else FAIL).append(name)
    print('%s %s%s' % ('[OK]' if cond else '[FAIL]', name, ('  ' + detail) if detail else ''))


def _first_ico(pack):
    icons = packs.pack_icons(pack)
    return icons.get('微信') or (sorted(icons.values())[0] if icons else None)


def main():
    packs.ensure_starter()
    sample = None
    for pack in PACKS:
        path = packs.pack_path(pack)
        check('%s 目录存在' % pack, os.path.isdir(path), path)
        if not os.path.isdir(path):
            continue
        icons = packs.pack_icons(pack)
        check('%s 图标数量' % pack, len(icons) >= 1, '%d 个' % len(icons))
        ico = icons.get('微信') or (sorted(icons.values())[0] if icons else None)
        problems = []
        if not ico or not os.path.isfile(ico):
            problems.append('一个 ico 都没有')
        else:
            with open(ico, 'rb') as fh:
                if fh.read(4) != b'\x00\x00\x01\x00':
                    problems.append('%s ico 头不对' % os.path.basename(ico))
            png = os.path.splitext(ico)[0] + '.png'
            if os.path.isfile(png):
                with Image.open(png) as im:
                    if 'A' not in im.getbands():
                        problems.append('png 没有透明通道')
            if sample is None:
                sample = ico
        check('%s 素材格式' % pack, not problems, '；'.join(problems) or 'ico 头正常')

    # 真的写一个快捷方式，回读后再删
    if sample:
        tmp = os.path.join(tempfile.gettempdir(), '图标包校验.lnk')
        T.run_ps(
            "$w = New-Object -ComObject WScript.Shell; "
            "$s = $w.CreateShortcut('%s'); $s.TargetPath = 'C:\\Windows\\System32\\notepad.exe'; "
            "$s.Save()" % tmp.replace('\\', '\\\\'))
        T.write_lnk_icons([(tmp, sample)])
        got = T.read_lnk_icon(tmp)
        check('写快捷方式回读一致', got == sample or (got or '').startswith(sample),
              '%s → %s' % (os.path.basename(sample), got))
        try:
            os.remove(tmp)
        except OSError:
            pass
    else:
        check('写快捷方式回读一致', False, '没有可用的测试 ico')

    print('\n合计：%d 通过，%d 失败' % (len(OK), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == '__main__':
    sys.exit(main())
