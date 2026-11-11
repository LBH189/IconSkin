# -*- coding: utf-8 -*-
"""自动生成几套图标库：不需要外部素材，拿现有的纯 logo 图标算出整包换肤结果。

三套风格：
    玻璃渐变  彩色圆角底板 + 斜向渐变 + 顶部高光，标志居中（浅底上的暗标志会自动加白描边）
    霓虹发光  透明底，标志边缘发彩色光，手机/深色壁纸上很跳
    单色白    透明底白色剪影 + 柔影，适合壁纸颜色比较花的时候
"""
import os
import shutil

from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

from . import core
from . import packs

SIZE = 256

STYLES = [
    ('glass', '图标库·玻璃', '彩色圆角底板 + 渐变高光'),
    ('neon', '图标库·霓虹', '透明底 + 标志发光'),
    ('sticker', '图标库·白卡', '白色圆角贴纸 + 原色标志'),
    ('rim', '图标库·描边', '白色圆角卡 + 主色描边'),
]


# ---------- 取色 ----------
def dominant_color(img):
    """标志里最主要的颜色（跳过接近纯白 / 纯黑的像素）"""
    img = img.convert('RGBA')
    small = img.resize((64, 64))
    rs = gs = bs = n = 0
    for r, g, b, a in small.getdata():
        if a < 140:
            continue
        lum = (r * 299 + g * 587 + b * 114) / 1000
        if lum > 238 or lum < 22:
            continue
        rs += r
        gs += g
        bs += b
        n += 1
    if not n:
        return (91, 140, 255)
    return (rs // n, gs // n, bs // n)


def _tint(color, factor):
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def _fit(img, box):
    w, h = img.size
    scale = min(box / w, box / h)
    return img.resize((max(1, int(w * scale)), max(1, int(h * scale)), ), Image.LANCZOS)


def _mean_lum(img):
    img = img.convert('RGBA')
    small = img.resize((48, 48))
    total = 0
    n = 0
    for r, g, b, a in small.getdata():
        if a < 140:
            continue
        total += (r * 299 + g * 587 + b * 114) / 1000
        n += 1
    return total / n if n else 0


def _add_outline(img, color=(255, 255, 255), radius=3):
    """给标志加一圈描边（用 alpha 膨胀做，不破坏原图）"""
    fill = color if len(color) == 4 else tuple(color) + (255,)
    alpha = img.getchannel('A')
    grown = alpha.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    grown = grown.point(lambda v: 255 if v > 60 else 0)
    outline = Image.new('RGBA', img.size, fill)
    outline.putalpha(grown)
    out = Image.new('RGBA', img.size, (0, 0, 0, 0))
    out.alpha_composite(outline)
    out.alpha_composite(img)
    return out


def _shadow(img, offset=(0, 6), blur=10, opacity=0.32):
    alpha = img.getchannel('A').filter(ImageFilter.GaussianBlur(blur))
    if opacity:
        alpha = alpha.point(lambda v: int(v * opacity))
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0))
    sh.putalpha(alpha)
    canvas = Image.new('RGBA', img.size, (0, 0, 0, 0))
    canvas.alpha_composite(sh, offset)
    canvas.alpha_composite(img)
    return canvas


# ---------- 三种风格 ----------
def style_glass(logo):
    # 满底图（照片 / 自带方块底的图标）直接做成圆角 app 图标，避免铺满整块底板
    if _opaque_ratio(logo) > 0.72:
        return _rounded_icon(logo)

    color = dominant_color(logo)
    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    inset, radius = 10, 54

    # 斜向渐变底板
    top, bottom = _tint(color, 1.22), _tint(color, 0.62)
    grad = Image.new('RGBA', (SIZE, SIZE))
    px = grad.load()
    for y in range(SIZE):
        for x in range(SIZE):
            t = (x + y) / (2 * (SIZE - 1))
            px[x, y] = (int(top[0] * (1 - t) + bottom[0] * t),
                        int(top[1] * (1 - t) + bottom[1] * t),
                        int(top[2] * (1 - t) + bottom[2] * t), 255)
    mask = Image.new('L', (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [inset, inset, SIZE - inset, SIZE - inset], radius=radius, fill=255)
    canvas.paste(grad, (0, 0), mask)

    # 顶部高光
    hi = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    d.ellipse([inset - 20, inset - 70, SIZE - inset + 20, inset + 60], fill=(255, 255, 255, 54))
    hi = hi.filter(ImageFilter.GaussianBlur(18))
    hi.putalpha(Image.composite(hi.getchannel('A'), Image.new('L', (SIZE, SIZE), 0), mask))
    canvas.alpha_composite(hi)

    big = _fit(logo, int(SIZE * 0.66))
    if abs(_mean_lum(logo) - _mean_lum(canvas)) < 52:
        big = _add_outline(big, (255, 255, 255, 235), 3)
    layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    layer.alpha_composite(big, ((SIZE - big.width) // 2, (SIZE - big.height) // 2))
    layer = _shadow(layer, (0, 4), 8, 0.28)
    canvas.alpha_composite(layer)
    return canvas


def style_neon(logo):
    color = dominant_color(logo)
    bright = ImageEnhance.Brightness(logo).enhance(1.12)
    big = _fit(bright, int(SIZE * 0.72))
    layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    layer.alpha_composite(big, ((SIZE - big.width) // 2, (SIZE - big.height) // 2))

    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    tint = Image.new('RGBA', layer.size, color + (255,))
    tint.putalpha(layer.getchannel('A'))
    for blur, alpha in ((14, 150), (26, 110)):
        glow = tint.filter(ImageFilter.GaussianBlur(blur))
        glow.putalpha(glow.getchannel('A').point(lambda v: int(v * alpha / 255)))
        canvas.alpha_composite(glow)
    canvas.alpha_composite(layer)
    return canvas


def _opaque_ratio(img):
    """不透明像素占比：接近 1 说明是照片 / 满底图，剪影化会糊成一块"""
    small = img.convert('RGBA').resize((48, 48))
    n = 0
    for _r, _g, _b, a in small.getdata():
        if a > 140:
            n += 1
    return n / (48 * 48)


def _card_fill(img):
    """白卡底：标志本身就是白的（亮度很高）时改用浅灰蓝底，否则白 logo 会看不见"""
    return (206, 211, 224, 255) if _mean_lum(img) > 205 else (250, 251, 253, 255)


def _rounded_card(img, inset=12, radius=46, color=None):
    color = color or _card_fill(img)
    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    mask = Image.new('L', (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [inset, inset, SIZE - inset, SIZE - inset], radius=radius, fill=255)
    card = Image.new('RGBA', (SIZE, SIZE), color)
    card.putalpha(mask)
    inner = _fit(img, int(SIZE * 0.62))
    layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    layer.alpha_composite(inner, ((SIZE - inner.width) // 2, (SIZE - inner.height) // 2))
    layer = _shadow(layer, (0, 3), 7, 0.25)
    card.alpha_composite(layer)
    canvas.alpha_composite(_shadow(card, (0, 5), 9, 0.30))
    return canvas


def _rounded_icon(img, inset=8, radius=52):
    """把满底图裁成圆角方块（macOS 那种 app 图标的样子）"""
    box = SIZE - inset * 2
    scaled = img.convert('RGBA').resize((box, box), Image.LANCZOS)
    mask = Image.new('L', (box, box), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, box - 1, box - 1], radius=radius, fill=255)
    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    layer = Image.new('RGBA', (box, box), (0, 0, 0, 0))
    layer.paste(scaled, (0, 0), mask)
    canvas.alpha_composite(_shadow(layer, (0, 5), 8, 0.30), (inset, inset))
    return canvas


def style_sticker(logo):
    """白色圆角贴纸：底色干净，标志保留原色"""
    return _rounded_card(logo, inset=10, radius=48)


def style_rim(logo):
    """白色圆角卡 + 主色描边：干净又有品牌色"""
    color = dominant_color(logo)
    fill = _card_fill(logo)
    inset, radius, width = 10, 48, 4
    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    box = [inset, inset, SIZE - inset - 1, SIZE - inset - 1]
    card = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle(box, radius=radius, fill=fill,
                        outline=_tint(color, 0.95) + (255,), width=width)
    inner = _fit(logo, int(SIZE * 0.58))
    layer = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    layer.alpha_composite(inner, ((SIZE - inner.width) // 2, (SIZE - inner.height) // 2))
    layer = _shadow(layer, (0, 3), 7, 0.25)
    card.alpha_composite(layer)
    canvas.alpha_composite(_shadow(card, (0, 5), 9, 0.30))
    return canvas


BUILDERS = {'glass': style_glass, 'neon': style_neon,
            'sticker': style_sticker, 'rim': style_rim}


# ---------- 生成整包 ----------
def _source_pack(prefer=('纯logo版', '标准版')):
    icons = packs.list_packs()
    names = {p['name'] for p in icons}
    for want in prefer:
        if want in names:
            return want
    return icons[0]['name'] if icons else ''


def _load_logo(ico_path):
    with Image.open(ico_path) as im:
        im.load()
        img = im.convert('RGBA')
    if img.size != (SIZE, SIZE):
        side = max(img.size)
        square = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        square.alpha_composite(img, ((side - img.width) // 2, (side - img.height) // 2))
        img = square.resize((SIZE, SIZE), Image.LANCZOS)
    return img


def build_library(style, source_pack=None, log=None, overwrite=False):
    """按风格生成整包图标，返回 (包名, 生成数量)"""
    log = log or (lambda msg: None)
    if style not in BUILDERS:
        raise ValueError('没有这种风格：%s' % style)
    pack_name = dict((k, name) for k, name, _d in STYLES)[style]
    source_pack = source_pack or _source_pack()
    if not source_pack:
        raise RuntimeError('没有可用的源图标包')

    src_icons = packs.pack_icons(source_pack)
    if not src_icons:
        raise RuntimeError('源图标包「%s」是空的' % source_pack)

    dest = packs.pack_path(pack_name)
    if os.path.isdir(dest) and overwrite:
        shutil.rmtree(dest)
    os.makedirs(dest, exist_ok=True)
    if not os.path.isdir(dest):
        packs.create_pack(pack_name, 'logo')

    builder = BUILDERS[style]
    ok = 0
    for name, ico in sorted(src_icons.items()):
        try:
            logo = _load_logo(ico)
            out = builder(logo)
            core.save_icon(out, dest, name)
            packs.add_item_to_meta(pack_name, {'name': name, 'label': name,
                                               'style': style, 'from': source_pack})
            ok += 1
        except Exception as exc:
            log('[跳过] %s：%s' % (name, exc))
    log('已生成 %d 个图标' % ok)
    return pack_name, ok
