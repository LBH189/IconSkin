# -*- coding: utf-8 -*-
""".cur / .ani 解码：拿出每一帧图和热点，只用来在界面上预览

认的是常见光标包里的形式：
- .cur：ICONDIR 头 + 一张 DIB（32 位带 alpha / 24 位靠 AND 掩码），或 256 尺寸的 PNG
- .ani：RIFF/ACON，anih 头 + fram 里的若干张 .cur，rate 是每帧时长（单位 1/60 秒）
"""
import io
import struct

from PIL import Image

PNG_SIG = b'\x89PNG\r\n\x1a\n'


def _dib_to_image(blob):
    """BITMAPINFOHEADER + 像素，返回 RGBA 图（高度是 XOR 图那一半）"""
    if len(blob) < 40:
        raise ValueError('光标本体太短')
    bi_size = struct.unpack('<I', blob[0:4])[0]
    w, h2 = struct.unpack('<ii', blob[4:12])
    bpp = struct.unpack('<H', blob[14:16])[0]
    comp = struct.unpack('<I', blob[16:20])[0]
    clr_used = struct.unpack('<I', blob[32:36])[0] if len(blob) >= 36 else 0
    if comp not in (0, 3):
        raise ValueError('位图的压缩方式不认识：%d' % comp)
    if w <= 0 or w > 1024:
        raise ValueError('宽度不对：%d' % w)
    h = abs(h2) // 2
    bottom_up = h2 > 0
    head = bi_size if 40 <= bi_size <= len(blob) else 40

    # 1/4/8 位的单色或索引色光标（Windows 自带的 cross/beam 那类就是 1 位），
    # 头部后面跟着调色板，再后面才是像素
    palette = []
    pix_off = head
    if bpp in (1, 4, 8):
        n = clr_used or (1 << bpp)
        n = max(2, min(n, 256))
        pal_end = head + 4 * n
        if pal_end <= len(blob):
            for i in range(n):
                b, g, r, _a = struct.unpack('<BBBB', blob[head + i * 4:head + i * 4 + 4])
                palette.append((r, g, b, 255))
            pix_off = pal_end
    if bpp == 1 and not palette:
        palette = [(0, 0, 0, 255), (255, 255, 255, 255)]

    data = blob[pix_off:]
    stride = ((w * bpp + 31) // 32) * 4
    need = stride * h
    if len(data) < need:
        raise ValueError('像素数据不够长')
    rows = [data[y * stride:(y + 1) * stride] for y in range(h)]
    if bottom_up:
        rows.reverse()
    raw = b''.join(rows)

    if bpp == 32:
        img = Image.frombytes('RGBA', (w, h), raw, 'raw', 'BGRA', 0, 1)
        if img.getchannel('A').getextrema()[1] == 0:
            # 老光标把 alpha 全填 0，透明度全在 AND 掩码里
            img = _apply_mask(img, blob, pix_off + need)
        return img
    if bpp == 24:
        img = Image.frombytes('RGB', (w, h), raw, 'raw', 'BGR', 0, 1).convert('RGBA')
        return _apply_mask(img, blob, pix_off + need)
    if bpp in (1, 4, 8):
        img = Image.new('RGBA', (w, h), (0, 0, 0, 255))
        px = img.load()
        per = 8 // bpp
        maskv = (1 << bpp) - 1
        for y in range(h):
            row = rows[y]
            for x in range(w):
                idx = (row[x // per] >> ((per - 1 - (x % per)) * bpp)) & maskv
                if idx < len(palette):
                    px[x, y] = palette[idx]
        return _apply_mask(img, blob, pix_off + need)
    raise ValueError('%d 位的光标没做' % bpp)


def _apply_mask(img, data, mask_off):
    """AND 掩码：1 的地方透明"""
    (w, h) = img.size
    mask_stride = ((w + 31) // 32) * 4
    if len(data) < mask_off + mask_stride * h:
        return img
    px = img.load()
    for y in range(h):
        row = data[mask_off + y * mask_stride:mask_off + (y + 1) * mask_stride]
        yy = h - 1 - y
        for x in range(w):
            if row[x // 8] & (0x80 >> (x % 8)):
                px[x, yy] = (px[x, yy][0], px[x, yy][1], px[x, yy][2], 0)
    return img


def parse_cur(blob):
    """一张 .cur：返回 (RGBA 图, (热点x, 热点y))"""
    if blob[:8] == PNG_SIG:
        return Image.open(io.BytesIO(blob)).convert('RGBA'), (0, 0)
    if len(blob) < 6:
        raise ValueError('不是 .cur')
    _res, typ, count = struct.unpack('<HHH', blob[:6])
    if typ != 2 or count < 1:
        raise ValueError('不是光标文件')
    best = None
    for i in range(count):
        off = 6 + i * 16
        if off + 16 > len(blob):
            break
        bw, _bh, _cc, _rs, hx, hy, size, start = struct.unpack('<BBBBHHII',
                                                              blob[off:off + 16])
        w = bw or 256
        if best is None or w > best[0]:
            best = (w, hx, hy, size, start)
    if best is None:
        raise ValueError('文件头里没有图')
    _w, hx, hy, size, start = best
    body = blob[start:start + size]
    if body[:8] == PNG_SIG:
        return Image.open(io.BytesIO(body)).convert('RGBA'), (hx, hy)
    return _dib_to_image(body), (hx, hy)


def parse_ani(blob):
    """一个 .ani：返回 [(RGBA 图, (hx,hy), 显示时长 ms), ...]"""
    if blob[:4] != b'RIFF' or blob[8:12] != b'ACON':
        raise ValueError('不是 .ani')
    pos, end = 12, len(blob)
    frames, rates, seq, default_rate = [], [], None, 6
    while pos + 8 <= end:
        cid = blob[pos:pos + 4]
        size = struct.unpack('<I', blob[pos + 4:pos + 8])[0]
        body = blob[pos + 8:pos + 8 + size]
        if cid == b'LIST' and body[:4] == b'fram':
            p = 4
            while p + 8 <= len(body):
                sid = body[p:p + 4]
                ssize = struct.unpack('<I', body[p + 4:p + 8])[0]
                if sid == b'icon':
                    frames.append(body[p + 8:p + 8 + ssize])
                p += 8 + ssize + (ssize & 1)
        elif cid == b'anih' and size >= 36:
            (_cb, _nf, _ns, _w, _h, _bpp, _pl, default_rate, _flags) = struct.unpack(
                '<9I', body[:36])
        elif cid == b'rate':
            n = size // 4
            rates = list(struct.unpack('<%dI' % n, body[:n * 4]))
        elif cid == b'seq ':
            n = size // 4
            seq = list(struct.unpack('<%dI' % n, body[:n * 4]))
        pos += 8 + size + (size & 1)

    out = []
    for i, fb in enumerate(frames):
        try:
            img, (hx, hy) = parse_cur(fb)
        except (ValueError, struct.error, OSError):
            continue
        ms = (rates[i] if i < len(rates) else default_rate) * 1000 // 60
        out.append((img, (hx, hy), max(30, ms)))
    if not out:
        raise ValueError('这个 .ani 里没有能读的帧')
    if seq:
        picked = [out[i] for i in seq if i < len(out)]
        out = picked or out
    return out


def load(path):
    """读一个光标文件，返回 [(PIL 图, (hx,hy), ms), ...]；静态的只有一帧"""
    with open(path, 'rb') as fh:
        blob = fh.read()
    if blob[:4] == b'RIFF':
        return parse_ani(blob)
    img, (hx, hy) = parse_cur(blob)
    return [(img, (hx, hy), 0)]
