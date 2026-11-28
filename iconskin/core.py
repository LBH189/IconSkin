# -*- coding: utf-8 -*-
"""图标抠图内核：从 exe 提取图标 -> 抠底 -> 导出 PNG / 多尺寸 ICO。

算法来自「图标透明化demo.py」，这里参数化以便界面实时调节。
"""
import os
import struct
from io import BytesIO
from collections import Counter

from PIL import Image

RT_ICON = 3
RT_GROUP_ICON = 14
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


class Params:
    """抠图参数（界面上的滑块/下拉都是改这里的值）"""

    def __init__(self, variant='logo', strip=None, tolerance=22, padding=0.05):
        self.variant = variant          # 'logo' 纯 logo 版 / 'standard' 标准版
        self.strip = strip              # None=自动; True=渐变泛洪; False=保留底板; 数字=底板色差
        self.tolerance = tolerance      # 底色泛洪容差
        self.padding = padding          # 成品四周留白
        # 判定阈值
        self.alpha_on_border = 0.06
        self.plate_cover = 0.52
        self.plate_light = 230
        self.plate_uniform = 0.70
        self.plate_uniform_logo = 0.55
        self.logo_tolerance = 36


# ==================== 一、从 PE 资源取图标 ====================
def _parse_pe(data):
    if data[:2] != b'MZ':
        return None
    e_lfanew = struct.unpack('<I', data[0x3C:0x40])[0]
    if data[e_lfanew:e_lfanew + 4] != b'PE\0\0':
        return None
    coff = e_lfanew + 4
    num_sec = struct.unpack('<H', data[coff + 2:coff + 4])[0]
    opt_size = struct.unpack('<H', data[coff + 16:coff + 18])[0]
    opt = coff + 20
    magic = struct.unpack('<H', data[opt:opt + 2])[0]
    dd = opt + (96 if magic == 0x10b else 112)
    res_rva = struct.unpack('<I', data[dd + 16:dd + 20])[0]
    if res_rva == 0:
        return None
    sec = opt + opt_size
    sections = []
    for i in range(num_sec):
        s = sec + i * 40
        vsize = struct.unpack('<I', data[s + 8:s + 12])[0]
        vaddr = struct.unpack('<I', data[s + 12:s + 16])[0]
        rawsize = struct.unpack('<I', data[s + 16:s + 20])[0]
        rawptr = struct.unpack('<I', data[s + 20:s + 24])[0]
        sections.append((vaddr, vsize, rawptr, rawsize))
    return res_rva, sections


def _rva2off(rva, sections):
    for vaddr, vsize, rawptr, rawsize in sections:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def _res_entries(data, off):
    named = struct.unpack('<H', data[off + 12:off + 14])[0]
    ids = struct.unpack('<H', data[off + 14:off + 16])[0]
    out = []
    p = off + 16
    for _ in range(named + ids):
        name, target = struct.unpack('<II', data[p:p + 8])
        out.append((name, bool(target & 0x80000000), target & 0x7FFFFFFF))
        p += 8
    return out


def _res_data(data, res_off, sections, sub_off):
    entry = res_off + sub_off
    data_rva, size = struct.unpack('<II', data[entry:entry + 8])
    off = _rva2off(data_rva, sections)
    return data[off:off + size]


def _single_icon_ico(icon_bytes, w, h):
    header = struct.pack('<HHH', 0, 1, 1)
    entry = struct.pack('<BBBBHHII', w if w < 256 else 0, h if h < 256 else 0,
                        0, 0, 1, 32, len(icon_bytes), 6 + 16)
    return header + entry + icon_bytes


def extract_best_icon(exe_path):
    """返回 (PIL.Image, 说明)：exe 里分辨率最高的那个图标"""
    try:
        data = open(exe_path, 'rb').read()
    except Exception as e:
        return None, '读不到文件：%s' % e
    parsed = _parse_pe(data)
    if not parsed:
        return None, '不是 PE 文件 / 无资源段'
    res_rva, sections = parsed
    res_off = _rva2off(res_rva, sections)
    if res_off is None:
        return None, '找不到资源段'

    groups, icons = {}, {}
    for tid, is_dir, toff in _res_entries(data, res_off):
        if not is_dir or tid not in (RT_ICON, RT_GROUP_ICON):
            continue
        for nid, n_is_dir, noff in _res_entries(data, res_off + toff):
            if not n_is_dir:
                continue
            for lang, l_is_dir, loff in _res_entries(data, res_off + noff):
                blob = _res_data(data, res_off, sections, loff)
                if tid == RT_GROUP_ICON:
                    groups.setdefault(nid, blob)
                else:
                    icons.setdefault(nid, blob)
                break

    if not groups:
        return None, 'exe 内没有图标组'

    best = None
    for blob in groups.values():
        if len(blob) < 6:
            continue
        count = struct.unpack('<H', blob[4:6])[0]
        for i in range(count):
            e = 6 + i * 14
            if e + 14 > len(blob):
                break
            w, h, _cc, _r, _pl, _bc, _nbytes, nid = struct.unpack('<BBBBHHIH', blob[e:e + 14])
            w, h = (w or 256), (h or 256)
            if nid not in icons:
                continue
            if best is None or w * h > best[0] * best[1]:
                best = (w, h, icons[nid])

    if best is None:
        return None, '图标组里没有可解码的位图'

    w, h, raw = best
    try:
        if raw[:8] == b'\x89PNG\x0d\x0a\x1a\x0a':
            return Image.open(BytesIO(raw)).convert('RGBA'), '%dx%d' % (w, h)
        return Image.open(BytesIO(_single_icon_ico(raw, w, h))).convert('RGBA'), '%dx%d' % (w, h)
    except Exception as e:
        return None, '图标解码失败：%s' % e


# ==================== 二、抠底 ====================
def _border_transparent_ratio(img):
    px = img.load()
    w, h = img.size
    total = trans = 0
    for x in range(w):
        for y in (0, h - 1):
            total += 1
            trans += 1 if px[x, y][3] < 20 else 0
    for y in range(h):
        for x in (0, w - 1):
            total += 1
            trans += 1 if px[x, y][3] < 20 else 0
    return trans / max(total, 1)


def _border_dominant(img):
    w, h = img.size
    px = img.load()
    c = Counter()
    for x in range(w):
        c[px[x, 0][:3]] += 1
        c[px[x, h - 1][:3]] += 1
    for y in range(h):
        c[px[0, y][:3]] += 1
        c[px[w - 1, y][:3]] += 1
    col, n = c.most_common(1)[0]
    return col, n / float(2 * w + 2 * h)


def _flood_remove(img, bg, tol, seeds, hard=False):
    out = img.copy()
    w, h = out.size
    px = img.load()
    opx = out.load()
    visited = bytearray(w * h)
    stack = list(seeds)

    def near(c):
        return (abs(c[0] - bg[0]) <= tol and abs(c[1] - bg[1]) <= tol
                and abs(c[2] - bg[2]) <= tol)

    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        i = y * w + x
        if visited[i]:
            continue
        visited[i] = 1
        p = px[x, y]
        if p[3] == 0 or not near(p):
            continue
        if hard:
            a = 0
        else:
            d = max(abs(p[0] - bg[0]), abs(p[1] - bg[1]), abs(p[2] - bg[2]))
            a = min(235, int(255 * d / float(tol + 1)))
        opx[x, y] = (p[0], p[1], p[2], a)
        stack.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return out


def _flood_remove_gradient(img, seeds, step=12):
    out = img.copy()
    w, h = out.size
    px = img.load()
    opx = out.load()
    visited = bytearray(w * h)
    stack = [(x, y, px[x, y][:3]) for x, y in seeds if px[x, y][3] > 0]

    while stack:
        x, y, ref = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        i = y * w + x
        if visited[i]:
            continue
        visited[i] = 1
        p = px[x, y]
        if p[3] == 0:
            continue
        d = max(abs(p[0] - ref[0]), abs(p[1] - ref[1]), abs(p[2] - ref[2]))
        if d > step:
            continue
        opx[x, y] = (p[0], p[1], p[2], 0)
        nb = (p[0], p[1], p[2])
        stack.extend(((x + 1, y, nb), (x - 1, y, nb), (x, y + 1, nb), (x, y - 1, nb)))
    return out


def _border_plate(img, tol_uniform=18):
    """外框能不能当底板：外框得够厚（不透明像素占比高）且够纯色"""
    w, h = img.size
    px = img.load()
    pts = []
    for x in range(w):
        for y in (0, h - 1):
            p = px[x, y]
            if p[3] > 60:
                pts.append(p[:3])
    for y in range(h):
        for x in (0, w - 1):
            p = px[x, y]
            if p[3] > 60:
                pts.append(p[:3])
    total = float(2 * w + 2 * h)
    if not pts or len(pts) / total < 0.35:
        return None, 0.0
    col = Counter(pts).most_common(1)[0][0]
    same = sum(1 for c in pts if max(abs(c[0] - col[0]), abs(c[1] - col[1]),
                                     abs(c[2] - col[2])) <= tol_uniform)
    return col, same / float(len(pts))


def _plate_seeds_live(img, col, tol):
    """当前图里还活着的底板像素：贴着图像边，或贴着已经抠掉的透明区"""
    w, h = img.size
    px = img.load()

    def near(c):
        return max(abs(c[0] - col[0]), abs(c[1] - col[1]), abs(c[2] - col[2])) <= tol

    out = []
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            if p[3] <= 60 or not near(p):
                continue
            if x == 0 or y == 0 or x == w - 1 or y == h - 1:
                out.append((x, y))
            elif (px[x - 1, y][3] <= 20 or px[x + 1, y][3] <= 20 or
                  px[x, y - 1][3] <= 20 or px[x, y + 1][3] <= 20):
                out.append((x, y))
    return out


def _opaque_ratio(img, thresh=60):
    hist = img.getchannel('A').histogram()
    total = img.size[0] * img.size[1]
    return sum(hist[thresh:]) / float(total or 1)


def _content_edge_seeds(img, thresh=128):
    w, h = img.size
    alpha = img.getchannel('A')
    bbox = alpha.point(lambda v: 255 if v >= thresh else 0).getbbox()
    if not bbox:
        return []
    a = alpha.load()
    seeds = []
    for x in range(bbox[0], bbox[2]):
        for y in (bbox[1], bbox[3] - 1):
            if a[x, y] >= thresh:
                seeds.append((x, y))
    for y in range(bbox[1], bbox[3]):
        for x in (bbox[0], bbox[2] - 1):
            if a[x, y] >= thresh:
                seeds.append((x, y))
    return seeds


def _plate_info(img, p, thresh=128):
    w, h = img.size
    alpha = img.getchannel('A')
    bbox = alpha.point(lambda v: 255 if v >= thresh else 0).getbbox()
    if not bbox:
        return None
    cover = ((bbox[2] - bbox[0]) * (bbox[3] - bbox[1])) / float(w * h)
    if cover < p.plate_cover:
        return None
    px = img.load()
    a = alpha.load()
    edge = []
    for x in range(bbox[0], bbox[2]):
        for y in (bbox[1], bbox[3] - 1):
            if a[x, y] >= thresh:
                edge.append(px[x, y][:3])
    for y in range(bbox[1], bbox[3]):
        for x in (bbox[0], bbox[2] - 1):
            if a[x, y] >= thresh:
                edge.append(px[x, y][:3])
    if not edge:
        return None
    col = Counter(edge).most_common(1)[0][0]
    uni = sum(1 for c in edge if max(abs(c[0] - col[0]), abs(c[1] - col[1]),
                                     abs(c[2] - col[2])) <= p.tolerance) / float(len(edge))
    return col, cover, uni


def cut_image(img, p=None):
    """抠底 + 裁边 + 居中补正方形，返回 (256x256 新图, 处理说明)"""
    p = p or Params()
    img = img.convert('RGBA')
    note = '本身已带透明，仅裁边规整'
    plate = None
    strip = p.strip

    if p.variant == 'keep':
        bbox = img.getchannel('A').getbbox()
        if bbox:
            img = img.crop(bbox)
        side = int(max(img.size) * (1 + p.padding * 2))
        canvas = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        canvas.paste(img, ((side - img.size[0]) // 2, (side - img.size[1]) // 2), img)
        return canvas.resize((256, 256), Image.LANCZOS), '保留原样，仅裁边规整'

    if p.variant == 'logo' and strip is True:
        img = _flood_remove_gradient(img, _content_edge_seeds(img), step=12)
        note = '底板整块抠掉（渐变泛洪）'
    elif p.variant == 'logo' and isinstance(strip, (int, float)) and strip > 1:
        tol0 = int(strip)
        col, ratio = _border_plate(img)
        if col is not None and ratio >= 0.45:
            before = _opaque_ratio(img)
            cur = img
            prev = before
            note = '底板上没有可抠的颜色（原样保留）'
            for step in (0, 18, 36):
                t = tol0 + step
                seeds = _plate_seeds_live(cur, col, max(t, 60))
                if not seeds:
                    break
                cand = _flood_remove(cur, col, t, seeds, hard=True)
                after = _opaque_ratio(cand)
                if after < 0.05:
                    note = '图里几乎全是底色，抠完就空了，已保留原图'
                    cur = None
                    break
                gained = prev - after
                cur = cand
                prev = after
                note = '底板整块抠掉（色差 %d）' % t
                if gained < 0.02 and step >= 18:
                    break
            if cur is not None:
                img = cur
        elif _border_transparent_ratio(img) > p.alpha_on_border:
            note = '这张图边缘本来就是透明的，没有底板可抠，只做裁边'
        else:
            before = _opaque_ratio(img)
            seeds = _plate_seeds_live(img, col, 60) if col else []
            if seeds:
                out = _flood_remove_gradient(img, seeds, step=12)
                if before > 0.2 and _opaque_ratio(out) < 0.05:
                    note = '图里几乎全是底色，抠完就空了，已保留原图'
                else:
                    img = out
                    note = '底板是渐变或复杂底色，按渐变泛洪抠掉'
            else:
                note = '底面颜色太花，找不到整块底板，只做了裁边'
    else:
        # 本身已经带透明边，就别再猜「白色托盘」了：白气泡、白描边这类内容
        # 很容易被当成底板整块抠掉，只做裁边最稳。
        if _border_transparent_ratio(img) > p.alpha_on_border:
            note = '本身已带透明，仅裁边规整'
        else:
            info = _plate_info(img, p)
            if info:
                col, _cover, uni = info
                if min(col) >= p.plate_light and uni >= p.plate_uniform:
                    plate, note = col, '抠掉白色托盘'
                elif p.variant == 'logo' and strip is None and uni >= p.plate_uniform_logo:
                    plate, note = col, '抠掉品牌底板'

    if plate is not None:
        tol = p.logo_tolerance if p.variant == 'logo' else max(p.tolerance, 26)
        before = _opaque_ratio(img)
        out = _flood_remove(img, plate, tol, _content_edge_seeds(img),
                            hard=(p.variant == 'logo'))
        if before > 0.2 and _opaque_ratio(out) < 0.05:
            if _border_transparent_ratio(img) > p.alpha_on_border:
                note = '本身已带透明，只做裁边规整'
            else:
                note = '图里几乎全是底色，抠完就空了，已保留原图'
        else:
            img = out

    if plate is None and (p.variant != 'logo' or strip is not True):
        if _border_transparent_ratio(img) <= p.alpha_on_border:
            bg, ratio = _border_dominant(img)
            if ratio >= 0.9 and (min(bg) >= 235 or max(bg) <= 25):
                w, h = img.size
                seeds = [(x, y) for x in range(w) for y in (0, h - 1)]
                seeds += [(x, y) for y in range(h) for x in (0, w - 1)]
                img = _flood_remove(img, bg, p.tolerance, seeds)
                note = '泛洪删除底色'

    if note == '本身已带透明，仅裁边规整' and \
            _border_transparent_ratio(img) <= p.alpha_on_border:
        note = '没找到能整块抠掉的底板，只做了裁边'

    bbox = img.getchannel('A').getbbox()
    if bbox:
        img = img.crop(bbox)
    side = int(max(img.size) * (1 + p.padding * 2))
    canvas = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.size[0]) // 2, (side - img.size[1]) // 2), img)
    return canvas.resize((256, 256), Image.LANCZOS), note


# ==================== 三、导出 ====================
def scale_icon(img, scale=1.0):
    """把 256 图标里的图案放大 / 缩小；scale=1 保持原来的 5% 留白

    scale>1 会裁掉一点四周把图案顶大，适合人像、竖图这种左右有透明边的图。
    """
    img = img.convert('RGBA')
    bbox = img.getchannel('A').getbbox()
    if bbox:
        img = img.crop(bbox)
    scale = max(0.5, min(2.0, float(scale)))
    # 原尺寸的 5% 留白对应 scale=1；scale 越大，画布越小，图案占比越大
    pad = ((1.1 / scale) - 1.0) / 2.0
    side = max(1, int(max(img.size) * (1 + pad * 2)))
    canvas = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.size[0]) // 2, (side - img.size[1]) // 2), img)
    return canvas.resize((256, 256), Image.LANCZOS)


def save_ico(img, path):
    """只写 ico（调大小的时候别覆盖原始 png 底图）"""
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    img.convert('RGBA').save(path, 'ICO', sizes=ICO_SIZES)
    return path


def save_icon(img, out_dir, name):
    """保存 name.png + name.ico（七尺寸），返回 ico 路径"""
    os.makedirs(out_dir, exist_ok=True)
    png = os.path.join(out_dir, name + '.png')
    ico = os.path.join(out_dir, name + '.ico')
    img.save(png, 'PNG')
    img.save(ico, 'ICO', sizes=ICO_SIZES)
    return ico


def shell_icon_image(shell_path, size=256):
    """让 Shell 自己交出现在用的那张图标，返回 (PIL.Image 或 None, 说明)

    系统图标被清掉自定义值之后注册表里查不到图标文件，但 Windows 仍然有一张
    默认图标；SHGetFileInfo 拿的就是那张，所以预览不会空成棋盘格。
    """
    import ctypes
    from ctypes import wintypes

    class SHFILEINFO(ctypes.Structure):
        _fields_ = [('hIcon', ctypes.c_void_p), ('iIcon', ctypes.c_int),
                    ('dwAttributes', wintypes.DWORD),
                    ('szDisplayName', ctypes.c_wchar * 260),
                    ('szTypeName', ctypes.c_wchar * 80)]

    class ICONINFO(ctypes.Structure):
        _fields_ = [('fIcon', wintypes.BOOL), ('xHotspot', wintypes.DWORD),
                    ('yHotspot', wintypes.DWORD), ('hbmMask', ctypes.c_void_p),
                    ('hbmColor', ctypes.c_void_p)]

    class BITMAP(ctypes.Structure):
        _fields_ = [('bmType', ctypes.c_long), ('bmWidth', ctypes.c_long),
                    ('bmHeight', ctypes.c_long), ('bmWidthBytes', ctypes.c_long),
                    ('bmPlanes', ctypes.c_ushort), ('bmBitsPixel', ctypes.c_ushort),
                    ('bmBits', ctypes.c_void_p)]

    class BIH(ctypes.Structure):
        _fields_ = [('biSize', ctypes.c_uint32), ('biWidth', ctypes.c_int32),
                    ('biHeight', ctypes.c_int32), ('biPlanes', ctypes.c_uint16),
                    ('biBitCount', ctypes.c_uint16), ('biCompression', ctypes.c_uint32),
                    ('biSizeImage', ctypes.c_uint32), ('biXPelsPerMeter', ctypes.c_int32),
                    ('biYPelsPerMeter', ctypes.c_int32), ('biClrUsed', ctypes.c_uint32),
                    ('biClrImportant', ctypes.c_uint32)]

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32

    user32.GetIconInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(ICONINFO)]
    user32.GetIconInfo.restype = wintypes.BOOL
    user32.DestroyIcon.argtypes = [ctypes.c_void_p]
    user32.DestroyIcon.restype = wintypes.BOOL
    user32.GetDC.argtypes = [ctypes.c_void_p]
    user32.GetDC.restype = ctypes.c_void_p
    user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.GetObjectW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    gdi32.GetObjectW.restype = ctypes.c_int
    gdi32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT,
                                wintypes.UINT, ctypes.c_void_p,
                                ctypes.POINTER(BIH), wintypes.UINT]
    gdi32.GetDIBits.restype = ctypes.c_int
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.DeleteObject.restype = wintypes.BOOL
    shell32.SHParseDisplayName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p,
                                           ctypes.POINTER(ctypes.c_void_p),
                                           wintypes.ULONG,
                                           ctypes.POINTER(wintypes.ULONG)]
    shell32.SHParseDisplayName.restype = ctypes.c_long
    shell32.SHGetFileInfoW.argtypes = [ctypes.c_void_p, wintypes.DWORD,
                                       ctypes.POINTER(SHFILEINFO), wintypes.UINT,
                                       wintypes.UINT]
    shell32.SHGetFileInfoW.restype = ctypes.c_size_t
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]

    pidl = ctypes.c_void_p()
    try:
        hr = shell32.SHParseDisplayName(ctypes.c_wchar_p(shell_path), None,
                                        ctypes.byref(pidl), 0, None)
    except Exception as e:      # noqa: BLE001
        return None, '解析路径失败：%s' % e
    if hr < 0 or not pidl:
        return None, 'Shell 认不出这个路径'
    try:
        sfi = SHFILEINFO()
        got = shell32.SHGetFileInfoW(pidl, 0, ctypes.byref(sfi),
                                     ctypes.sizeof(sfi),
                                     0x00000100 | 0x00000008)   # ICON | PIDL
        if not got or not sfi.hIcon:
            return None, 'Shell 没给图标'
        try:
            ii = ICONINFO()
            if not user32.GetIconInfo(sfi.hIcon, ctypes.byref(ii)):
                return None, '读不出图标位图'
            try:
                hbm = ii.hbmColor or ii.hbmMask
                if not hbm:
                    return None, '图标没有位图'
                bm = BITMAP()
                gdi32.GetObjectW(hbm, ctypes.sizeof(bm), ctypes.byref(bm))
                w, h = bm.bmWidth, bm.bmHeight
                if not w or not h:
                    return None, '图标尺寸为 0'
                bi = BIH()
                bi.biSize = 40
                bi.biWidth = w
                bi.biHeight = -h
                bi.biPlanes = 1
                bi.biBitCount = 32
                bi.biCompression = 0
                buf = ctypes.create_string_buffer(w * h * 4)
                hdc = user32.GetDC(None)
                try:
                    ok = gdi32.GetDIBits(hdc, hbm, 0, h, buf,
                                         ctypes.byref(bi), 0)
                finally:
                    user32.ReleaseDC(None, hdc)
                if not ok:
                    return None, '读不出像素'
                img = Image.frombuffer('RGBA', (w, h), buf.raw, 'raw', 'BGRA', 0, 1).copy()
                if img.getchannel('A').getextrema()[1] == 0:   # 没有 alpha，按不透明算
                    img = img.convert('RGB').convert('RGBA')
                return img.resize((size, size), Image.LANCZOS), '系统当前图标'
            finally:
                if ii.hbmColor:
                    gdi32.DeleteObject(ii.hbmColor)
                if ii.hbmMask:
                    gdi32.DeleteObject(ii.hbmMask)
        finally:
            user32.DestroyIcon(sfi.hIcon)
    finally:
        if pidl:
            ole32.CoTaskMemFree(pidl)


def checkerboard(size=256, cell=12):
    """画棋盘格底，用来在界面上表示「透明」"""
    img = Image.new('RGBA', (size, size), (46, 48, 58, 255))
    px = img.load()
    for y in range(size):
        for x in range(size):
            if ((x // cell) + (y // cell)) % 2 == 0:
                px[x, y] = (58, 61, 74, 255)
    return img


def preview_bg(img, background='dark'):
    """把透明图标合成到底图上，便于 tkinter 直接显示（无 alpha 通道）"""
    base = checkerboard() if background == 'checker' else Image.new('RGBA', (256, 256), (245, 246, 248, 255))
    src = img.convert('RGBA')
    # 图标比底板大时（比如 512 的程序自带图标），不缩放就会被裁成左上角一块
    if src.size != base.size:
        src.thumbnail((base.width, base.height), Image.LANCZOS)
        tile = Image.new('RGBA', base.size, (0, 0, 0, 0))
        tile.paste(src, ((base.width - src.width) // 2,
                         (base.height - src.height) // 2))
        src = tile
    base.alpha_composite(src)
    return base.convert('RGB')
