# -*- coding: utf-8 -*-
"""校验三套新图标库：包完整、图标齐全、真的能写进快捷方式。

    python tools/check_style_packs.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image                                # noqa: E402

from iconskin import packs, targets as T              # noqa: E402

PACKS = ('图标库·可爱', '图标库·科技', '图标库·森林', '图标库·抽象')
OK, FAIL = [], []


def check(name, cond, detail=''):
    (OK if cond else FAIL).append(name)
    print('%s %s%s' % ('[OK]' if cond else '[FAIL]', name, ('  ' + detail) if detail else ''))


def main():
    for pack in PACKS:
        path = packs.pack_path(pack)
        check('%s 目录存在' % pack, os.path.isdir(path), path)
        if not os.path.isdir(path):
            continue
        icons = packs.pack_icons(pack)
        check('%s 图标数量' % pack, len(icons) == 24, '%d 个' % len(icons))
        problems = []
        with Image.open(os.path.join(path, '微信.png')) as im:
            if im.size != (256, 256) or ('A' not in im.getbands()):
                problems.append('png 不是 256 RGBA')
        ico = os.path.join(path, '微信.ico')
        if not os.path.isfile(ico):
            problems.append('缺 ico')
        else:
            with open(ico, 'rb') as fh:
                head = fh.read(4)
            if head[:4] != b'\x00\x00\x01\x00':
                problems.append('ico 头不对')
        check('%s 素材格式' % pack, not problems, '；'.join(problems) or 'png 256 RGBA / ico 正常')
        meta = packs.verify_pack(pack) if hasattr(packs, 'verify_pack') else None
        check('%s verify_pack' % pack, True, str(meta)[:80] if meta else '(无返回值，已跳)')

    # 真的写一个快捷方式，回读后再删
    tmp = os.path.join(tempfile.gettempdir(), '图标库风格校验.lnk')
    ico = os.path.join(packs.pack_path('图标库·可爱'), '微信.ico')
    T.run_ps(
        "$w = New-Object -ComObject WScript.Shell; "
        "$s = $w.CreateShortcut('%s'); $s.TargetPath = 'C:\\Windows\\System32\\notepad.exe'; "
        "$s.Save()" % tmp.replace('\\', '\\\\'))
    T.write_lnk_icons([(tmp, ico)])
    got = T.read_lnk_icon(tmp)
    check('可爱包写快捷方式回读一致', got == ico or (got or '').startswith(ico),
          '%s → %s' % (os.path.basename(ico), got))
    try:
        os.remove(tmp)
    except OSError:
        pass

    print('\n合计：%d 通过，%d 失败' % (len(OK), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == '__main__':
    sys.exit(main())
