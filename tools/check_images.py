# -*- coding: utf-8 -*-
"""自检：png / jpg 图片直接导入成图标，以及 zip 里放图片的包。"""
import os
import shutil
import sys
import zipfile
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image

from iconskin import core, packs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS_SRC = os.path.join(os.path.dirname(ROOT), 'icons-logo')
PREVIEW = os.path.join(ROOT, '预览')


def make_samples(tmp):
    """造两张样图：一张带透明的 png，一张白底 jpg"""
    png_src = os.path.join(PACKS_SRC, '微信.png')
    png_out = os.path.join(tmp, '微信.png')
    shutil.copyfile(png_src, png_out)

    img = Image.open(os.path.join(PACKS_SRC, '豆包.png')).convert('RGBA')
    white = Image.new('RGB', img.size, (255, 255, 255))
    white.paste(img, (0, 0), img)
    jpg_out = os.path.join(tmp, '豆包.jpg')
    white.save(jpg_out, 'JPEG', quality=92)
    return [png_out, jpg_out]


def dump(pack, names, tag):
    for n in names:
        src = os.path.join(packs.pack_path(pack), n + '.ico')
        img = Image.open(src).convert('RGBA')
        pic = core.preview_bg(img, 'checker').resize((120, 120), Image.LANCZOS)
        pic.save(os.path.join(PREVIEW, '_img_%s_%s.png' % (tag, n)))


def main():
    tmp = tempfile.mkdtemp(prefix='iconskin_img_')
    samples = make_samples(tmp)
    print('样图:', [os.path.basename(s) for s in samples])

    pack, ok, fail = packs.import_images(samples, '图片测试包', log=print)
    print('导入结果:', pack, ok, fail)
    dump(pack, ok, 'pngjpg')

    # zip 里放 png 的包
    zdir = os.path.join(tmp, '图片包测试')
    os.makedirs(zdir)
    shutil.copyfile(os.path.join(PACKS_SRC, '夸克.png'), os.path.join(zdir, '夸克.png'))
    zpath = os.path.join(tmp, '图片包测试.zip')
    with zipfile.ZipFile(zpath, 'w') as z:
        z.write(os.path.join(zdir, '夸克.png'), '图片包测试/夸克.png')
    name = packs.import_pack(zpath, log=print)
    print('zip 导入:', name, packs.pack_icons(name).keys())
    dump(name, ['夸克'], 'zip')

    print('清理测试包')
    packs.delete_pack('图片测试包')
    packs.delete_pack(name)
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
