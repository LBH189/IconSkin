# -*- coding: utf-8 -*-
"""验证「导入包（zip）」的各种情况都给出看得懂的结果。

全部在临时数据目录里跑，不碰真实 packs。
"""
import os
import sys
import tempfile
import zipfile

HOME = tempfile.mkdtemp(prefix='iconskin_import_')
os.environ['ICONSKIN_HOME'] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image                       # noqa: E402

from iconskin import packs                  # noqa: E402

REAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    'packs', '图标库·玻璃', '微信.ico')


def build(tmpdir, name, entries):
    p = os.path.join(tmpdir, name + '.zip')
    with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as z:
        for arc, data in entries:
            z.writestr(arc, data)
    return p


def png_bytes():
    im = Image.new('RGBA', (64, 64), (40, 120, 255, 255))
    p = os.path.join(HOME, '_t.png')
    im.save(p)
    data = open(p, 'rb').read()
    os.unlink(p)
    return data


def main():
    ico = open(REAL, 'rb').read()
    cases = []

    # 1 正常：一个顶层文件夹 + ico + pack.json
    cases.append(('正常包', build(HOME, 'good', [
        ('好包/微信.ico', ico),
        ('好包/pack.json', '{"name":"好包","items":[]}'),
    ]), True))

    # 2 图片包：只有 png，应当自动转成同名 ico
    cases.append(('只有图片', build(HOME, 'imgs', [
        ('图片包/微信.png', png_bytes()),
    ]), True))

    # 3 带 macOS 元数据 + 隐藏文件
    cases.append(('带系统垃圾', build(HOME, 'mac', [
        ('Mac包/微信.ico', ico),
        ('Mac包/.DS_Store', b'junk'),
        ('__MACOSX/._微信.ico', b'junk'),
    ]), True))

    # 4 两个顶层文件夹 → 应当拒绝
    cases.append(('两个顶层目录', build(HOME, 'two', [
        ('包A/微信.ico', ico),
        ('包B/QQ.ico', ico),
    ]), False))

    # 5 空包（只有 pack.json）→ 应当拒绝
    cases.append(('空包', build(HOME, 'empty', [
        ('空包/pack.json', '{}'),
    ]), False))

    # 6 不是 zip
    bad = os.path.join(HOME, 'notzip.zip')
    open(bad, 'wb').write(b'PK broken' + b'\x00' * 10)
    cases.append(('坏文件', bad, False))

    # 7 遍历攻击路径
    cases.append(('路径穿越', build(HOME, 'slip', [
        ('穿越包/../../evil.ico', ico),
        ('穿越包/微信.ico', ico),
    ]), True))

    ok_all = True
    for title, path, should_pass in cases:
        print('\n== %s ==' % title)
        logs = []
        try:
            name = packs.import_pack(path, log=lambda m: logs.append(m))
            for m in logs:
                print('   ', m)
            info = packs.verify_pack(name)
            print('    包名 = %s ｜ 图标 %d ｜ 坏 %d' % (name, info['icons'], len(info['broken'])))
            passed = bool(name) and not info['empty']
        except Exception as e:      # noqa: BLE001
            for m in logs:
                print('   ', m)
            print('    拒绝：', e)
            passed = False
        mark = 'OK' if passed == should_pass else '不符预期'
        if passed != should_pass:
            ok_all = False
        print('    → %s（预期%s）' % (mark, '成功' if should_pass else '拒绝'))

    # 正常包能被应用链路匹配
    icons = packs.pack_icons('好包')
    print('\n好包里的图标：', list(icons)[:3], '｜ 能对上微信 =',
          bool(packs.find_icon(icons, '微信')))
    import shutil
    shutil.rmtree(HOME, ignore_errors=True)
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
