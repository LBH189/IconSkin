# -*- coding: utf-8 -*-
"""把普通图片转成 Windows 光标（.cur）。

Windows 光标其实就是「图标 + 热点」，结构上和 .ico 几乎一样，只是文件头类型
写 2、每个图像前面多记一个热点坐标。这里按 32 位 BGRA + 全 0 的 AND 掩码写，
32 / 48 / 64 三个尺寸一起塞进一个文件，系统按 DPI 自己挑合适的那个。
"""
import os
import struct

from PIL import Image

from . import cursors
from . import packs

IMG_EXTS = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp', '.tif', '.tiff')
SIZES = (32, 48, 64)


def is_image(path):
    return path.lower().endswith(IMG_EXTS)


def _dib_bytes(im):
    """RGBA 图 → CUR/ICO 里那套 BITMAPINFOHEADER + 倒序 BGRA + AND 掩码"""
    w, h = im.size
    px = im.load()
    xor = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray()
        for x in range(w):
            r, g, b, a = px[x, y]
            row += bytes((b, g, r, a))
        xor += row
    stride = ((w + 31) // 32) * 4
    mask = bytes(stride * h)          # 全 0：完全不透明，透明交给 alpha 通道
    hdr = struct.pack('<IiiHHIIiiII', 40, w, h * 2, 1, 32, 0,
                      len(xor) + len(mask), 0, 0, 0, 0)
    return hdr + bytes(xor) + mask


def _square(im, side):
    """等比缩到 side×side 的透明画布上，不拉伸"""
    im = im.convert('RGBA')
    k = min(side / float(im.width), side / float(im.height))
    w = max(1, int(round(im.width * k)))
    h = max(1, int(round(im.height * k)))
    small = im.resize((w, h), Image.LANCZOS)
    canvas = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    canvas.paste(small, ((side - w) // 2, (side - h) // 2))
    return canvas


def _debackground(im, tol=26):
    """整张不透明、四边同色的图（典型是白底 jpg），把连到边框的那层底色挖成透明。

    只从边框往里做连通填充，图形内部的同色块不会被误伤；本来就有透明像素的图直接放过。
    """
    if im.mode != 'RGBA':
        return im
    a = im.getchannel('A')
    if a.getextrema()[0] < 250:
        return im
    w, h = im.size
    px = im.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    c0 = corners[0]
    for c in corners[1:]:
        if max(abs(c[0] - c0[0]), abs(c[1] - c0[1]), abs(c[2] - c0[2])) > 12:
            return im
    bg = c0[:3]

    def close(c):
        return max(abs(c[0] - bg[0]), abs(c[1] - bg[1]), abs(c[2] - bg[2])) <= tol

    stack = []
    seen = set()
    for x in range(w):
        stack.append((x, 0))
        stack.append((x, h - 1))
    for y in range(h):
        stack.append((0, y))
        stack.append((w - 1, y))
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h or (x, y) in seen:
            continue
        seen.add((x, y))
        c = px[x, y]
        if c[3] == 0 or not close(c):
            continue
        px[x, y] = (c[0], c[1], c[2], 0)
        stack.append((x + 1, y))
        stack.append((x - 1, y))
        stack.append((x, y + 1))
        stack.append((x, y - 1))
    return im


def image_to_cur(src, dst, sizes=SIZES, hotspot=(0, 0)):
    """一张图片 → 一个 .cur 文件，返回 dst"""
    with Image.open(src) as im:
        try:
            im.seek(0)                # gif 只取第一帧
        except EOFError:
            pass
        base = im.convert('RGBA')
    if base.width > 256 or base.height > 256:
        base.thumbnail((256, 256), Image.LANCZOS)
    base = _debackground(base)
    blobs = []
    for s in sizes:
        blobs.append((s, _dib_bytes(_square(base, s))))
    hx, hy = max(0, int(hotspot[0])), max(0, int(hotspot[1]))
    head = struct.pack('<HHH', 0, 2, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries = b''
    for s, blob in blobs:
        side = 0 if s >= 256 else s
        entries += struct.pack('<BBBBHHII', side, side, 0, 0,
                               min(hx, s - 1), min(hy, s - 1), len(blob), offset)
        offset += len(blob)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with open(dst, 'wb') as fo:
        fo.write(head + entries)
        for _s, blob in blobs:
            fo.write(blob)
    return dst


def convert_dir():
    """转换出来的光标统一放这儿，应用时还要从这里复制一份"""
    p = os.path.join(packs.data_root(), '_图片转的光标')
    os.makedirs(p, exist_ok=True)
    return p


def convert(src, name=None):
    """图片 → .cur，落在自己的 _转换 目录里；同名覆盖，避免越攒越多"""
    stem = name or os.path.splitext(os.path.basename(src))[0]
    dst = os.path.join(convert_dir(), stem + '.cur')
    return image_to_cur(src, dst)


def import_folder(folder):
    """扫一个文件夹（含子目录），图片顺手转成光标

    返回 (mapping, 没认出来的, 转换了几个)
    """
    mapping, unknown, converted = {}, [], 0
    valid = {s for s, _l, _k in cursors.available_slots()}
    files = []
    for root, _dirs, fns in os.walk(folder):
        for fn in fns:
            low = fn.lower()
            if low.endswith(cursors.EXTS) or low.endswith(IMG_EXTS):
                files.append(os.path.join(root, fn))
    # 先吃现成的 .cur/.ani，图片排在后面，免得同名时把正经光标顶掉
    files.sort(key=lambda p: (is_image(p), p))
    for p in files:
        slot = cursors.guess_slot(p)
        if not slot or slot not in valid or slot in mapping:
            if not slot:
                unknown.append(p)
            continue
        if is_image(p):
            try:
                mapping[slot] = convert(p)
                converted += 1
            except Exception:       # noqa: BLE001
                unknown.append(p)
        else:
            mapping[slot] = p
    return mapping, unknown, converted
