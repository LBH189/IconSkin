# -*- coding: utf-8 -*-
"""抽象图标：不看原 logo 的形状，按每个软件自己的特点重画几何符号。

每个图标由 2~4 个基本形（圆、圆角块、弧、折线、三角）组成，主色沿用品牌色，
副色是同色系浅调；透明底 + 轻投影，深色浅色壁纸都看得清。
坐标统一写在 0..256 的画布里，内部 3 倍超采样再缩回，边缘不锯齿。

    from iconskin import abstracts
    img = abstracts.render('微信')          # -> PIL RGBA 256x256
"""
from PIL import Image, ImageDraw, ImageFilter

SIZE = 256
SS = 3                                   # 超采样倍数
_PAD = 26                                # 画布内边距（0..256 空间）

GLYPHS = ('豆包', '回收站', '剪映', '开始菜单', '夸克', '汽水音乐', '图吧工具箱', '微信',
          'DeepSeek Harness', 'DeepSeek', 'DownKyi', 'Edge', 'GitHub', 'JianyingPro',
          'Microsoft Edge', 'Nexus', 'QQ', 'Steam', 'UU远程', 'Visual Studio Code',
          'VS Code', 'WeGame', 'WorkBuddy', 'WPS Office', 'WPS')

# 别名：同一个软件的不同文件名共用一张图形
ALIAS = {'JianyingPro': '剪映', 'Microsoft Edge': 'Edge',
         'VS Code': 'Visual Studio Code', 'WPS Office': 'WPS',
         'DeepSeek Harness': 'DeepSeek'}

BRAND = {
    '豆包': (76, 110, 245), '回收站': (96, 120, 140), '剪映': (60, 64, 74),
    '开始菜单': (58, 140, 240), '夸克': (52, 116, 246), '汽水音乐': (34, 190, 190),
    '图吧工具箱': (238, 150, 52), '微信': (42, 190, 106), 'DeepSeek': (62, 104, 246),
    'DownKyi': (44, 178, 224), 'Edge': (24, 170, 190), 'GitHub': (52, 60, 74),
    'Nexus': (120, 136, 168),
    'QQ': (24, 172, 238), 'Steam': (56, 92, 140), 'UU远程': (52, 168, 132),
    'Visual Studio Code': (36, 122, 214), 'WeGame': (72, 84, 104),
    'WorkBuddy': (128, 92, 226), 'WPS': (214, 60, 58),
}


# ---------- 画布与基本形 ----------
def _mix(c, t, other=(255, 255, 255)):
    return tuple(int(c[i] * (1 - t) + other[i] * t) for i in range(3))


def _s(v):
    return int(round(v * SS))


class Canvas:
    def __init__(self):
        self.img = Image.new('RGBA', (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def rr(self, box, r=0, fill=None, width=0):
        self.d.rounded_rectangle([_s(box[0]), _s(box[1]), _s(box[2]), _s(box[3])],
                                 radius=_s(r), fill=fill,
                                 width=max(1, _s(width)) if width else 0)

    def el(self, box, fill=None, width=0):
        self.d.ellipse([_s(box[0]), _s(box[1]), _s(box[2]), _s(box[3])], fill=fill,
                       width=max(1, _s(width)) if width else 0)

    def arc(self, box, start, end, fill, width):
        self.d.arc([_s(box[0]), _s(box[1]), _s(box[2]), _s(box[3])], start, end,
                   fill=fill, width=max(1, _s(width)))

    def pie(self, box, start, end, fill):
        self.d.pieslice([_s(box[0]), _s(box[1]), _s(box[2]), _s(box[3])], start, end, fill=fill)

    def poly(self, pts, fill):
        self.d.polygon([(_s(x), _s(y)) for x, y in pts], fill=fill)

    def line(self, pts, fill, width):
        self.d.line([(_s(x), _s(y)) for x, y in pts], fill=fill,
                    width=max(1, _s(width)), joint='curve')

    def layer(self):
        """拿一张同尺寸空画布，用来画需要旋转的东西"""
        return Image.new('RGBA', self.img.size, (0, 0, 0, 0))


# ---------- 每个软件的抽象形 ----------
def _wechat(c, c1, c2):
    c.rr((54, 78, 166, 162), 32, c1)
    c.poly([(72, 152), (72, 182), (104, 156)], c1)
    c.rr((116, 108, 204, 184), 28, c2)
    c.poly([(186, 176), (196, 196), (170, 186)], c2)
    for cx, cy in ((96, 116), (132, 112)):          # 两只眼睛
        c.el((cx - 7, cy - 7, cx + 7, cy + 7), (255, 255, 255))


def _qq(c, c1, c2):
    c.el((84, 46, 172, 118), c1)                    # 头
    c.el((70, 104, 186, 200), c1)                   # 身体
    c.el((96, 176, 132, 200), c2)                    # 左脚
    c.el((124, 176, 160, 200), c2)                   # 右脚
    c.poly([(112, 84), (144, 84), (128, 104)], c2)   # 喙
    for cx in (112, 144):
        c.el((cx - 6, 68, cx + 6, 80), (255, 255, 255))


def _steam(c, c1, c2):
    c.img.alpha_composite(_ring(c1))
    for dx, dy in ((0, -1), (-0.87, 0.5), (0.87, 0.5)):
        c.line([(128, 128), (128 + dx * 52, 128 + dy * 52)], c1, 18)
    c.el((112, 112, 144, 144), c2)


def _ring(color, box=(40, 40, 216, 216), w=22):
    img = Image.new('RGBA', (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([_s(box[0]), _s(box[1]), _s(box[2]), _s(box[3])],
                                outline=color, width=_s(w))
    return img


def _edge(c, c1, c2):
    c.arc((46, 52, 210, 216), 292, 130, c1, 30)
    c.arc((80, 86, 176, 182), 300, 120, c2, 24)
    c.poly([(150, 86), (196, 86), (196, 132)], c1)


def _vscode(c, c1, c2):
    c.line([(74, 70), (128, 190)], c1, 34)
    c.line([(182, 70), (128, 190)], c1, 34)
    c.line([(182, 70), (182, 86)], c2, 22)
    c.poly([(56, 104), (74, 70), (78, 138)], c2)


def _wps(c, c1, c2):
    # 三页扇开的稿纸：不再用字母 W
    sheets = c.layer()
    for i, (dx, dy, tone) in enumerate(((-26, 14, _mix(c1, 0.34)), (0, 0, c1),
                                        (26, 14, _mix(c1, 0.16)))):
        page = Image.new('RGBA', sheets.size, (0, 0, 0, 0))
        pd = ImageDraw.Draw(page)
        pd.rounded_rectangle([_s(62 + dx), _s(48 + dy), _s(190 + dx), _s(198 + dy)],
                             radius=_s(14), fill=tone + (255,))
        for row in range(4):
            y = 80 + dy + row * 26
            pd.rounded_rectangle([_s(82 + dx), _s(y), _s(170 + dx), _s(y + 8)],
                                 radius=_s(4), fill=(255, 255, 255, 215))
        if i == 0:
            page = page.rotate(-9, center=(SIZE * SS // 2, SIZE * SS // 2),
                               resample=Image.BICUBIC)
        sheets.alpha_composite(page)
    c.img.alpha_composite(sheets)


def _doubao(c, c1, c2):
    c.rr((52, 88, 204, 188), 60, c1)                # 豆子
    c.el((92, 118, 112, 138), (255, 255, 255))      # 眼
    c.arc((104, 122, 176, 176), 20, 160, (255, 255, 255), 12)   # 笑
    c.el((176, 96, 210, 130), c2)


def _jianying(c, c1, c2):
    # 剪刀（剪辑）+ 底部时间线：两条交叉刀片 + 两枚手柄环 + 一条轨道
    c.line([(70, 62), (150, 158)], c1, 22)
    c.line([(186, 62), (106, 158)], c1, 22)
    c.img.alpha_composite(_ring(c2, (52, 152, 100, 200), 9))
    c.img.alpha_composite(_ring(c2, (156, 152, 204, 200), 9))
    c.rr((64, 214, 192, 226), 6, c2)


def _quark(c, c1, c2):
    c.img.alpha_composite(_ring(c1, (52, 52, 204, 204), 24))
    orbit = c.layer()
    od = ImageDraw.Draw(orbit)
    od.ellipse([_s((52)), _s(100), _s(204), _s(156)], outline=c2, width=_s(12))
    orbit = orbit.rotate(-30, center=(SIZE * SS // 2, SIZE * SS // 2), resample=Image.BICUBIC)
    c.img.alpha_composite(orbit)


def _soda(c, c1, c2):
    c.el((50, 50, 206, 206), c1)
    c.line([(128, 84), (128, 152)], c2, 14)                 # 音符杆
    c.el((96, 140, 132, 176), c2)
    c.arc((96, 92, 160, 140), 200, 340, c2, 12)


def _toolbox(c, c1, c2):
    c.rr((50, 104, 206, 202), 20, c1)                       # 箱体
    c.arc((92, 56, 164, 116), 180, 360, c2, 16)              # 提手
    c.rr((112, 118, 144, 152), 8, (255, 255, 255))           # 锁扣


def _deepseek(c, c1, c2):
    c.line([(66, 60), (66, 196)], c1, 26)                   # D 的竖
    c.arc((66, 60, 202, 196), 270, 90, c1, 26)               # D 的弧
    c.line([(92, 128), (150, 128)], c2, 12)
    c.arc((120, 132, 178, 168), 200, 340, c2, 10)


def _downkyi(c, c1, c2):
    c.line([(128, 54), (128, 146)], c1, 26)                  # 箭杆
    c.poly([(92, 138), (164, 138), (128, 190)], c1)
    c.arc((68, 150, 188, 214), 20, 160, c2, 14)              # 接住它的托盘


def _nexus(c, c1, c2):
    c.poly([(128, 44), (196, 82), (196, 158), (128, 196), (60, 158), (60, 82)], c1)
    c.el((102, 106, 154, 158), c2)


def _uu(c, c1, c2):
    c.line([(86, 156), (86, 74)], c1, 22)                    # 上行
    c.poly([(58, 96), (114, 96), (86, 58)], c1)
    c.line([(170, 100), (170, 182)], c2, 22)                 # 下行
    c.poly([(142, 160), (198, 160), (170, 198)], c2)


def _wegame(c, c1, c2):
    c.img.alpha_composite(_ring(c1, (44, 44, 212, 212), 26))
    c.poly([(146, 62), (92, 134), (126, 134), (110, 194), (168, 112), (132, 112)], c2)


def _workbuddy(c, c1, c2):
    c.rr((54, 92, 202, 188), 18, c1)                         # 公文箱
    c.arc((96, 56, 160, 108), 180, 360, c2, 14)               # 提手
    c.rr((104, 124, 152, 148), 10, (255, 255, 255))


def _github(c, c1, c2):
    # 猫头：两只耳朵 + 圆角脸 + 两只白眼，不放字母
    c.poly([(68, 96), (64, 46), (106, 74)], c1)
    c.poly([(188, 96), (192, 46), (150, 74)], c1)
    c.rr((60, 70, 196, 192), 46, c1)
    c.el((92, 112, 116, 138), (255, 255, 255))
    c.el((140, 112, 164, 138), (255, 255, 255))
    c.arc((104, 150, 152, 182), 20, 160, c2, 10)


def _start(c, c1, c2):
    c.rr((58, 58, 120, 120), 12, c1)
    c.rr((136, 58, 198, 120), 12, c2)
    c.rr((58, 136, 120, 198), 12, c2)
    c.rr((136, 136, 198, 198), 12, c1)


def _recycle(c, c1, c2):
    c.poly([(76, 96), (180, 96), (166, 196), (90, 196)], c1)  # 桶身
    c.rr((66, 80, 190, 102), 10, c2)                          # 盖子
    c.arc((104, 54, 152, 86), 180, 360, c2, 10)               # 提手
    for x in (104, 128, 152):
        c.line([(x, 118), (x, 178)], (255, 255, 255), 8)


_DRAW = {
    '微信': _wechat, 'QQ': _qq, 'Steam': _steam, 'Edge': _edge,
    'Visual Studio Code': _vscode, 'WPS': _wps, '豆包': _doubao, '剪映': _jianying,
    '夸克': _quark, '汽水音乐': _soda, '图吧工具箱': _toolbox, 'DeepSeek': _deepseek,
    'DownKyi': _downkyi, 'Nexus': _nexus, 'UU远程': _uu, 'WeGame': _wegame,
    'WorkBuddy': _workbuddy, '开始菜单': _start, '回收站': _recycle,
    'GitHub': _github,
}


def render(name):
    """按图标名画一张 256×256 透明底抽象图"""
    key = ALIAS.get(name, name)
    if key not in _DRAW:
        raise KeyError('还没有「%s」的抽象图形' % name)
    base = BRAND.get(key, (96, 128, 240))
    c1, c2 = base, _mix(base, 0.45)
    c = Canvas()
    _DRAW[key](c, c1, c2)
    mark = c.img.resize((SIZE, SIZE), Image.LANCZOS)

    # 轻投影：让纯色块在浅色壁纸上也有边界
    shadow = mark.getchannel('A').filter(ImageFilter.GaussianBlur(6 * SS // 2))
    shadow = shadow.point(lambda v: int(v * 0.22))
    canvas = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    sh = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    sh.putalpha(shadow)
    canvas.alpha_composite(sh, (0, 3))
    canvas.alpha_composite(mark)
    return canvas
