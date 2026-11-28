# -*- coding: utf-8 -*-
"""抠图页：拖张图进来，自动去底或点背景手动抠，成品能直接当图标。

算法还是 core 里那套（纯色泛洪 / 渐变泛洪），这里只是把参数交给用户：
容差可以调，点哪块背景就抠哪块，抠完能撤销。
"""
import math
import os
import tempfile
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from PySide6 import QtCore, QtGui, QtWidgets

from . import core, cursorgen, cursors, packs
from .jobs import Job

MAX_SIDE = 1600          # 再大就先缩到这个边，不然一下点上几秒界面像死了


def auto_cut(img, tol=24, log=None):
    """整张图自动抠底，返回 (新图, 一句说明)；纯函数，放后台线程跑"""
    img = img.convert('RGBA')
    if core._border_transparent_ratio(img) > 0.18:
        return img, '这张图已经带透明底，不用再抠'
    col, uni = core._border_plate(img)
    if col is not None and uni >= 0.55:
        seeds = _border_seeds(img, col, max(tol + 12, 45))
        if seeds:
            out = _flood_fast(img, col, tol, seeds)
            if core._opaque_ratio(out) >= 0.04:
                return out, '去掉了四周的纯色底（容差 %d）' % tol
    # 纯色底没找到：按主体外缘往外泛洪，适合渐变 / 花底
    seeds = core._content_edge_seeds(img)
    if seeds:
        out = core._flood_remove_gradient(img, seeds, step=10)
        if core._opaque_ratio(out) >= 0.04:
            return out, '去掉了渐变底（沿主体边缘）'
    return img, '没找到能自动抠的底色，直接点一下背景试试'


def wand_cut(img, xy, tol=24, soft=True, log=None):
    """点一下背景，抠掉相连的同色块；纯函数"""
    img = img.convert('RGBA')
    x, y = int(xy[0]), int(xy[1])
    if x < 0 or y < 0 or x >= img.width or y >= img.height:
        return img, '点偏了，没点到图上'
    if img.getpixel((x, y))[3] < 20:
        return img, '这里是透明的，换一处背景点'
    bg = img.getpixel((x, y))[:3]
    out = _flood_fast(img, bg, tol, [(x, y)], hard=not soft)
    if core._opaque_ratio(out) < 0.03:
        return img, '这一下把图抠空了，已撤回'
    return out, '抠掉了点到的这块底（RGB %d, %d, %d）' % bg


def stroke_is_closed(points, radius):
    """笔画首尾靠得够近、围出的面积也够大，就当成「圈了一圈」"""
    if not points or len(points) < 8:
        return False
    r = float(max(1, int(radius)))
    x0, y0 = points[0]
    x1, y1 = points[-1]
    if math.hypot(x1 - x0, y1 - y0) > max(r * 2.0, 16.0):
        return False
    area = 0.0
    for i, (xa, ya) in enumerate(points):
        xb, yb = points[(i + 1) % len(points)]
        area += xa * yb - xb * ya
    area = abs(area) / 2.0
    return area >= max(320.0, (r * 2.5) ** 2)


def brush_apply(img, src, mode, points, radius, feather=3):
    """把一笔「画笔圈画」落到图上。

    mode='erase' 擦掉画过的地方；mode='restore' 从原图找回来。
    首尾合拢的笔画会填满圈住的一片，没合拢就按笔画宽度擦一条。
    只在笔画附近裁一小块做蒙版，图画得再大也不拖慢。
    """
    if not points or img is None:
        return img
    img = img.convert('RGBA')
    src = src.convert('RGBA')
    if src.size != img.size:
        src = src.resize(img.size, Image.LANCZOS)
    r = max(1, int(radius))
    closed = stroke_is_closed(points, r)
    xs = [int(p[0]) for p in points]
    ys = [int(p[1]) for p in points]
    pad = r + feather + 2
    box = (max(0, min(xs) - pad), max(0, min(ys) - pad),
           min(img.width, max(xs) + pad + 1), min(img.height, max(ys) + pad + 1))
    if box[2] <= box[0] or box[3] <= box[1]:
        return img
    crop = img.crop(box)
    w, h = crop.size
    mask = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(mask)
    local = [(x - box[0], y - box[1]) for x, y in zip(xs, ys)]
    if len(local) == 1:
        d.ellipse((local[0][0] - r, local[0][1] - r,
                   local[0][0] + r, local[0][1] + r), fill=255)
    else:
        if closed:
            d.polygon(local, fill=255)
        d.line(local, fill=255, width=max(1, r * 2), joint='curve')
        for x, y in (local[0], local[-1]):
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    if feather:
        mask = mask.filter(ImageFilter.GaussianBlur(feather))

    if mode == 'restore':
        out_crop = Image.composite(src.crop(box), crop, mask)
    else:
        alpha = ImageChops.multiply(crop.getchannel('A'),
                                    ImageChops.invert(mask))
        out_crop = crop.copy()
        out_crop.putalpha(alpha)

    out = img.copy()
    out.paste(out_crop, box)
    return out



def _border_seeds(img, col, tol):
    """只扫最外一圈：底板泛洪的起点（比 core 的全图像素扫描快一个数量级）"""
    w, h = img.size
    px = img.load()
    b0, b1, b2 = col
    out = []

    def ok(p):
        return (p[3] > 60 and -tol <= p[0] - b0 <= tol
                and -tol <= p[1] - b1 <= tol and -tol <= p[2] - b2 <= tol)

    for x in range(w):
        if ok(px[x, 0]):
            out.append((x, 0))
        if ok(px[x, h - 1]):
            out.append((x, h - 1))
    for y in range(1, h - 1):
        if ok(px[0, y]):
            out.append((0, y))
        if ok(px[w - 1, y]):
            out.append((w - 1, y))
    return out


def _flood_fast(img, bg, tol, seeds, hard=False):
    """和 core._flood_remove 一样的效果，但按“行”推进

    core 那版一个像素往栈里塞四个邻居，1600 的图要点上好几秒；
    这里一次把一整行同色像素走完，只把上下两行压栈，并避开 abs() 调用。
    """
    out = img.copy()
    w, h = out.size
    px = img.load()
    opx = out.load()
    visited = bytearray(w * h)
    stack = list(seeds)
    b0, b1, b2 = bg
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        if visited[y * w + x]:
            continue
        p = px[x, y]
        if p[3] == 0:
            continue
        if not (-tol <= p[0] - b0 <= tol and -tol <= p[1] - b1 <= tol
                and -tol <= p[2] - b2 <= tol):
            continue
        # 往左右把这一整段同色像素走完
        x0 = x
        while x0 - 1 >= 0:
            q = px[x0 - 1, y]
            if visited[y * w + x0 - 1] or q[3] == 0:
                break
            if not (-tol <= q[0] - b0 <= tol and -tol <= q[1] - b1 <= tol
                    and -tol <= q[2] - b2 <= tol):
                break
            x0 -= 1
        x1 = x
        while x1 + 1 < w:
            q = px[x1 + 1, y]
            if visited[y * w + x1 + 1] or q[3] == 0:
                break
            if not (-tol <= q[0] - b0 <= tol and -tol <= q[1] - b1 <= tol
                    and -tol <= q[2] - b2 <= tol):
                break
            x1 += 1
        for xx in range(x0, x1 + 1):
            q = px[xx, y]
            visited[y * w + xx] = 1
            if hard:
                opx[xx, y] = (q[0], q[1], q[2], 0)
            else:
                dr, dg, db = q[0] - b0, q[1] - b1, q[2] - b2
                d = dr if dr >= 0 else -dr
                if dg > d:
                    d = dg if dg >= 0 else -dg
                if db > d:
                    d = db if db >= 0 else -db
                opx[xx, y] = (q[0], q[1], q[2], min(235, int(255 * d / float(tol + 1))))
            if y > 0:
                up = px[xx, y - 1]
                if (not visited[(y - 1) * w + xx] and up[3] != 0
                        and -tol <= up[0] - b0 <= tol and -tol <= up[1] - b1 <= tol
                        and -tol <= up[2] - b2 <= tol):
                    stack.append((xx, y - 1))
            if y + 1 < h:
                dn = px[xx, y + 1]
                if (not visited[(y + 1) * w + xx] and dn[3] != 0
                        and -tol <= dn[0] - b0 <= tol and -tol <= dn[1] - b1 <= tol
                        and -tol <= dn[2] - b2 <= tol):
                    stack.append((xx, y + 1))
    return out


def trim_image(img, pad=0.06):
    """按不透明像素裁掉四周空白，留一点边"""
    img = img.convert('RGBA')
    bbox = img.getchannel('A').getbbox()
    if not bbox:
        return img
    x0, y0, x1, y1 = bbox
    m = int(max(x1 - x0, y1 - y0) * pad)
    return img.crop((max(0, x0 - m), max(0, y0 - m),
                     min(img.width, x1 + m), min(img.height, y1 + m)))


class CutView(QtWidgets.QWidget):
    """画布：棋盘底 + 居中显示的图；点背景发坐标，开画笔后按住拖能圈画"""
    picked = QtCore.Signal(int, int)
    strokeDone = QtCore.Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 330)
        self.setMouseTracking(True)
        self._pix = None
        self._img_size = (0, 0)
        self._msg = '把图片拖进来\n或点右上角「打开图片」'
        self._busy = False
        self._mark = None
        self._shot = self._make_checker()
        self._brush = False
        self._brush_mode = 'erase'
        self._brush_size = 22
        self._stroke = None
        self._hover = None

    @staticmethod
    def _make_checker():
        cell = 14
        pm = QtGui.QPixmap(cell * 2, cell * 2)
        pm.fill(QtGui.QColor('#20262f'))
        p = QtGui.QPainter(pm)
        p.fillRect(0, 0, cell, cell, QtGui.QColor('#262d37'))
        p.fillRect(cell, cell, cell, cell, QtGui.QColor('#262d37'))
        p.end()
        return pm

    def set_image(self, pix, size):
        self._pix = pix
        self._img_size = size
        self._mark = None
        self._stroke = None
        self.update()

    def set_brush(self, on, mode='erase', size=22):
        self._brush = bool(on)
        self._brush_mode = mode
        self._brush_size = max(6, int(size))
        self._stroke = None
        if not self._busy:
            self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.CrossCursor))
        self.update()

    def set_busy(self, on):
        self._busy = bool(on)
        if self._busy:
            self._stroke = None
        self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.BusyCursor if on
                                     else QtCore.Qt.CursorShape.CrossCursor))
        self.update()

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        r = self.rect().adjusted(1, 1, -1, -1)
        path = QtGui.QPainterPath()
        path.addRoundedRect(QtCore.QRectF(r), 12, 12)
        p.setClipPath(path)
        p.fillRect(r, QtGui.QBrush(self._shot))
        if self._pix is not None and not self._pix.isNull():
            target = self._target_rect()
            p.drawPixmap(target, self._pix)
            if self._mark:
                mx, my = self._mark
                cx = target.x() + (mx + 0.5) * target.width() / max(1, self._img_size[0])
                cy = target.y() + (my + 0.5) * target.height() / max(1, self._img_size[1])
                p.setPen(QtGui.QPen(QtGui.QColor('#4fd6a0'), 2))
                p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
                p.drawEllipse(QtCore.QPointF(cx, cy), 6, 6)
            self._paint_stroke(p, target)
            self._paint_hover(p, target)
        else:
            p.setPen(QtGui.QColor('#8a95a6'))
            f = p.font()
            f.setPointSize(10)
            p.setFont(f)
            p.drawText(r, QtCore.Qt.AlignmentFlag.AlignCenter, self._msg)
        if self._busy:
            p.fillRect(r, QtGui.QColor(13, 17, 22, 190))
            p.setPen(QtGui.QColor('#9fe8c9'))
            f = p.font()
            f.setPointSize(11)
            p.setFont(f)
            p.drawText(r, QtCore.Qt.AlignmentFlag.AlignCenter, '正在抠 …')
        p.end()

    def _target_rect(self):
        area = self.rect().adjusted(22, 22, -22, -22)
        if self._pix is None or self._pix.isNull():
            return QtCore.QRect()
        w, h = self._pix.width(), self._pix.height()
        scale = min(area.width() / max(1, w), area.height() / max(1, h))
        w2, h2 = int(w * scale), int(h * scale)
        return QtCore.QRect(area.x() + (area.width() - w2) // 2,
                            area.y() + (area.height() - h2) // 2, w2, h2)

    def _to_image(self, pos):
        r = self._target_rect()
        if r.width() <= 0 or not r.contains(pos):
            return None
        x = int((pos.x() - r.x()) * self._img_size[0] / r.width())
        y = int((pos.y() - r.y()) * self._img_size[1] / r.height())
        x = max(0, min(self._img_size[0] - 1, x))
        y = max(0, min(self._img_size[1] - 1, y))
        return x, y

    def _paint_stroke(self, p, target):
        if not self._stroke or not self._img_size[0]:
            return
        pts = self._stroke['points']
        r_img = max(1, self._stroke['r'])
        r_disp = r_img * target.width() / float(max(1, self._img_size[0]))
        if self._stroke['mode'] == 'restore':
            color = QtGui.QColor(84, 214, 160, 88)
        else:
            color = QtGui.QColor(255, 105, 110, 82)
        qpts = [QtCore.QPointF(
            target.x() + (x + 0.5) * target.width() / max(1, self._img_size[0]),
            target.y() + (y + 0.5) * target.height() / max(1, self._img_size[1]))
            for x, y in pts]
        pen = QtGui.QPen(color, max(1.0, r_disp * 2))
        pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(QtCore.Qt.PenJoinStyle.RoundJoin)
        if len(qpts) > 2 and stroke_is_closed(pts, r_img):
            fill = QtGui.QColor(color)
            fill.setAlpha(46)
            poly = QtGui.QPainterPath()
            poly.addPolygon(QtGui.QPolygonF(qpts))
            p.fillPath(poly, fill)
        p.setPen(pen)
        p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        if len(qpts) == 1:
            p.setBrush(color)
            p.setPen(QtCore.Qt.PenStyle.NoPen)
            p.drawEllipse(qpts[0], r_disp, r_disp)
        else:
            path = QtGui.QPainterPath(qpts[0])
            for pt in qpts[1:]:
                path.lineTo(pt)
            p.setPen(pen)
            p.drawPath(path)

    def _paint_hover(self, p, target):
        if not self._brush or self._hover is None:
            return
        if not target.contains(self._hover):
            return
        if self._stroke:
            r_disp = self._stroke['r'] * target.width() / float(max(1, self._img_size[0]))
        else:
            r_disp = self._brush_size / 2.0
        color = (QtGui.QColor(84, 214, 160, 190)
                 if self._brush_mode == 'restore'
                 else QtGui.QColor(255, 120, 125, 190))
        p.setPen(QtGui.QPen(color, 1.4))
        p.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        p.drawEllipse(QtCore.QPointF(self._hover), r_disp, r_disp)

    def mousePressEvent(self, event):
        if self._pix is None or self._pix.isNull() or self._busy:
            return
        pos = event.position().toPoint()
        pt = self._to_image(pos)
        if pt is None:
            return
        if self._brush:
            r = self._target_rect()
            r_img = max(1, int(round(self._brush_size / 2.0
                                     * self._img_size[0] / max(1, r.width()))))
            self._stroke = {'mode': self._brush_mode, 'r': r_img, 'points': [pt]}
            self._hover = pos
            self.update()
            return
        self._mark = pt
        self.update()
        self.picked.emit(pt[0], pt[1])

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._stroke is not None:
            pt = self._to_image(pos)
            if pt is None:
                return
            last = self._stroke['points'][-1]
            step = max(1, self._stroke['r'] // 2)
            dx, dy = pt[0] - last[0], pt[1] - last[1]
            dist = max(abs(dx), abs(dy))
            if dist > step:
                n = int(dist // step)
                for i in range(1, n + 1):
                    self._stroke['points'].append(
                        (last[0] + int(dx * i / float(n + 1)),
                         last[1] + int(dy * i / float(n + 1))))
            self._stroke['points'].append(pt)
            self.update()
            return
        self._hover = pos if self._brush else None
        if self._brush:
            self.update()

    def mouseReleaseEvent(self, event):
        if self._stroke is None:
            return
        stroke = self._stroke
        self._stroke = None
        self.update()
        self.strokeDone.emit(stroke)

    def leaveEvent(self, _e):
        self._hover = None
        self.update()


class CutPage(QtWidgets.QWidget):
    """一个独立的抠图页：左画布、右参数，底下一排操作"""

    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        self.src = None
        self.work = None
        self._undo = []
        self._job = None
        self._build()
        self.setAcceptDrops(True)

    # ---------- 界面 ----------
    def _build(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(18, 10, 18, 10)
        root.setSpacing(11)

        head = QtWidgets.QHBoxLayout()
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(1)
        t = QtWidgets.QLabel('抠图')
        t.setObjectName('title')
        s = QtWidgets.QLabel('自动去底、点背景抠，拿画笔圈掉多余部分；抠好能直接设成图标或鼠标皮肤，也能存成透明 PNG')
        s.setObjectName('subtitle')
        box.addWidget(t)
        box.addWidget(s)
        head.addLayout(box)
        head.addStretch(1)

        self.btn_open = QtWidgets.QPushButton('打开图片')
        self.btn_open.setObjectName('ghost')
        self.btn_open.setMinimumHeight(34)
        self.btn_open.clicked.connect(self.on_open)
        head.addWidget(self.btn_open)
        self.btn_save = QtWidgets.QPushButton('保存 PNG')
        self.btn_save.setObjectName('ghost')
        self.btn_save.setMinimumHeight(34)
        self.btn_save.clicked.connect(self.on_save)
        head.addWidget(self.btn_save)
        self.btn_use = QtWidgets.QPushButton('设为图标')
        self.btn_use.setObjectName('primary')
        self.btn_use.setMinimumHeight(34)
        self.btn_use.clicked.connect(self.on_use_icon)
        head.addWidget(self.btn_use)
        root.addLayout(head)

        split = QtWidgets.QHBoxLayout()
        split.setSpacing(12)
        root.addLayout(split, 1)

        canvas = QtWidgets.QFrame()
        canvas.setObjectName('card')
        cl = QtWidgets.QVBoxLayout(canvas)
        cl.setContentsMargins(10, 10, 10, 10)
        cl.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(6)
        self.btn_brush = QtWidgets.QPushButton('手动画笔')
        self.btn_brush.setObjectName('pvchip')
        self.btn_brush.setCheckable(True)
        self.btn_brush.setMinimumHeight(26)
        self.btn_brush.setToolTip('按住鼠标在图上拖，圈住要擦掉或要找回的地方')
        self.btn_brush.toggled.connect(self.on_brush_toggle)
        bar.addWidget(self.btn_brush)
        self.btn_erase = QtWidgets.QPushButton('擦掉')
        self.btn_erase.setObjectName('pvchip')
        self.btn_erase.setCheckable(True)
        self.btn_erase.setChecked(True)
        self.btn_erase.setToolTip('把画笔圈住的地方擦成透明')
        self.btn_erase.clicked.connect(lambda: self.on_brush_mode('erase'))
        bar.addWidget(self.btn_erase)
        self.btn_restore = QtWidgets.QPushButton('找回')
        self.btn_restore.setObjectName('pvchip')
        self.btn_restore.setCheckable(True)
        self.btn_restore.setToolTip('把误擦掉的地方从原图找回来')
        self.btn_restore.clicked.connect(lambda: self.on_brush_mode('restore'))
        bar.addWidget(self.btn_restore)
        bar.addSpacing(5)
        lab = QtWidgets.QLabel('大小')
        lab.setObjectName('muted')
        bar.addWidget(lab)
        self.sl_brush = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.sl_brush.setRange(6, 90)
        self.sl_brush.setValue(22)
        self.sl_brush.setFixedWidth(92)
        self.sl_brush.setToolTip('画笔大小；圈大块背景调大，修边角调小')
        self.sl_brush.valueChanged.connect(self._on_brush_size)
        bar.addWidget(self.sl_brush)
        self.lbl_brush = QtWidgets.QLabel('22')
        self.lbl_brush.setObjectName('muted')
        self.lbl_brush.setFixedWidth(20)
        bar.addWidget(self.lbl_brush)
        bar.addStretch(1)
        cl.addLayout(bar)

        self.view = CutView()
        self.view.picked.connect(self.on_picked)
        self.view.strokeDone.connect(self.on_brush_stroke)
        cl.addWidget(self.view, 1)
        self.tip = QtWidgets.QLabel('点一下背景＝抠掉相连的同色区域；开「手动画笔」后按住拖，圈住要处理的地方。')
        self.tip.setObjectName('muted')
        self.tip.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        cl.addWidget(self.tip)
        split.addWidget(canvas, 1)

        right = QtWidgets.QWidget()
        right.setFixedWidth(300)
        rp = QtWidgets.QVBoxLayout(right)
        rp.setContentsMargins(0, 0, 0, 0)
        rp.setSpacing(10)

        card = QtWidgets.QFrame()
        card.setObjectName('card')
        v = QtWidgets.QVBoxLayout(card)
        v.setContentsMargins(14, 13, 14, 14)
        v.setSpacing(9)
        v.addWidget(self._strong('抠图设置'))

        self.btn_auto = QtWidgets.QPushButton('自动抠底')
        self.btn_auto.setObjectName('soft')
        self.btn_auto.setMinimumHeight(34)
        self.btn_auto.setToolTip('先试四周纯色底，不成再沿主体边缘去渐变底')
        self.btn_auto.clicked.connect(self.on_auto)
        v.addWidget(self.btn_auto)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        lab = QtWidgets.QLabel('容差')
        lab.setObjectName('muted')
        row.addWidget(lab)
        self.sl_tol = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.sl_tol.setRange(6, 90)
        self.sl_tol.setValue(24)
        self.sl_tol.setToolTip('调大＝连颜色差得多的底也一起抠；调小＝只抠几乎一样的颜色')
        self.sl_tol.valueChanged.connect(self._on_tol)
        row.addWidget(self.sl_tol, 1)
        self.lbl_tol = QtWidgets.QLabel('24')
        self.lbl_tol.setObjectName('muted')
        self.lbl_tol.setFixedWidth(22)
        self.lbl_tol.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight
                                  | QtCore.Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.lbl_tol)
        v.addLayout(row)

        self.chk_soft = QtWidgets.QCheckBox('边缘柔和（羽化一点，缩成小图标不毛）')
        self.chk_soft.setChecked(True)
        v.addWidget(self.chk_soft)
        self.chk_trim = QtWidgets.QCheckBox('导出前裁掉四周空白')
        self.chk_trim.setChecked(True)
        v.addWidget(self.chk_trim)

        line = QtWidgets.QFrame()
        line.setObjectName('hline')
        v.addWidget(line)

        v.addWidget(self._strong('设到图标或鼠标'))
        self.cb_target = QtWidgets.QComboBox()
        self.cb_target.setMinimumHeight(30)
        self.cb_target.setMaxVisibleItems(18)
        v.addWidget(self.cb_target)

        self.btn_cursor = QtWidgets.QPushButton('设为鼠标皮肤 …')
        self.btn_cursor.setObjectName('soft')
        self.btn_cursor.setMinimumHeight(30)
        self.btn_cursor.setToolTip('把抠好的图做成鼠标指针；点一下选要换哪个位置')
        self.btn_cursor.clicked.connect(self.on_use_cursor)
        v.addWidget(self.btn_cursor)

        self.lbl_info = QtWidgets.QLabel('还没有图片。打开一张，或直接拖进来。')
        self.lbl_info.setObjectName('muted')
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setMinimumHeight(52)
        v.addWidget(self.lbl_info)

        tips = QtWidgets.QLabel('· 纯色底：直接点背景最快\n'
                                '· 渐变 / 花底：先按「自动抠底」\n'
                                '· 画笔：画过擦一条；圈一圈，圈住的一片都擦')
        tips.setObjectName('muted')
        tips.setWordWrap(True)
        v.addWidget(tips)
        v.addStretch(1)

        row2 = QtWidgets.QHBoxLayout()
        row2.setSpacing(8)
        self.btn_undo = QtWidgets.QPushButton('撤销')
        self.btn_undo.setObjectName('link')
        self.btn_undo.clicked.connect(self.on_undo)
        row2.addWidget(self.btn_undo)
        self.btn_reset = QtWidgets.QPushButton('还原原图')
        self.btn_reset.setObjectName('link')
        self.btn_reset.clicked.connect(self.on_reset)
        row2.addWidget(self.btn_reset)
        row2.addStretch(1)
        v.addLayout(row2)
        rp.addWidget(card, 1)

        hint = QtWidgets.QLabel('自动抠不干净就点背景，或开手动画笔擦一条 / 圈一圈；抠图不会改原图，随时能还原。')
        hint.setObjectName('muted')
        hint.setWordWrap(True)
        rp.addWidget(hint)
        split.addWidget(right)

        self._set_buttons(False)

    def _strong(self, text):
        lb = QtWidgets.QLabel(text)
        lb.setObjectName('cardTitle')
        return lb

    def _set_buttons(self, has_img):
        self.btn_auto.setEnabled(has_img)
        self.btn_save.setEnabled(has_img)
        self.btn_undo.setEnabled(bool(self._undo))
        self.btn_reset.setEnabled(has_img)
        self.btn_use.setEnabled(has_img and bool(self.cb_target.currentData()))
        self.btn_cursor.setEnabled(has_img)
        self.btn_brush.setEnabled(has_img)
        self.btn_erase.setEnabled(has_img)
        self.btn_restore.setEnabled(has_img)
        self.sl_brush.setEnabled(has_img)

    # ---------- 载入 / 显示 ----------
    def load_file(self, path, quiet=False):
        try:
            with Image.open(path) as im:
                im.load()
                img = im.convert('RGBA')
        except Exception as e:       # noqa: BLE001
            self.lbl_info.setText('这张图打不开：%s' % e)
            return False
        note = ''
        if max(img.size) > MAX_SIDE:
            old = img.size
            scale = MAX_SIDE / float(max(img.size))
            img = img.resize((max(1, int(img.width * scale)),
                              max(1, int(img.height * scale))), Image.LANCZOS)
            note = '原图 %d×%d，已缩到 %d×%d 处理' % (old[0], old[1], img.width, img.height)
        self.src = img
        self.work = img.copy()
        self._undo = []
        if self.btn_brush.isChecked():
            self.btn_brush.setChecked(False)
        self.view.set_brush(False, 'erase', self.sl_brush.value())
        self._show()
        self._set_buttons(True)
        self.lbl_info.setText('%s%s' % (note + '；' if note else '',
                                        '点「自动抠底」，或直接在图上点背景；要精修就开「手动画笔」。'))
        return True

    def _show(self):
        img = self.work
        if img is None:
            return
        data = img.tobytes('raw', 'RGBA')
        qimg = QtGui.QImage(data, img.width, img.height, img.width * 4,
                            QtGui.QImage.Format.Format_RGBA8888).copy()
        self.view.set_image(QtGui.QPixmap.fromImage(qimg), img.size)

    def _push_undo(self):
        if self.work is None:
            return
        self._undo.append(self.work.copy())
        if len(self._undo) > 5:
            self._undo.pop(0)

    def _run(self, fn, *args):
        if self._job is not None:
            try:
                if self._job.isRunning():
                    return
            except RuntimeError:        # 线程已经结束并删了，就当没有
                self._job = None
        self.view.set_busy(True)
        self._set_buttons(False)
        job = Job(fn, *args)
        job.done.connect(lambda res, j=job: self._done(res, j))
        self._job = job
        job.start()

    def _done(self, result, job):
        self._job = None
        # 断开信号，别让 job 和 lambda 互相抓着；QThread 交给 Python 析构最稳
        try:
            job.done.disconnect()
        except (RuntimeError, TypeError):
            pass
        try:
            job.wait(300)
        except RuntimeError:
            pass
        self.view.set_busy(False)
        if job.error:
            self.lbl_info.setText('处理失败：%s' % job.error)
        elif result:
            img, note = result
            self.work = img
            self._show()
            self.lbl_info.setText('%s ｜ 现在是 %d×%d' % (note, img.width, img.height))
        self._set_buttons(self.work is not None)

    def stop(self):
        """关窗 / 退出前把还在跑的抠图线程收干净，不然 QThread 被销毁会崩"""
        job = self._job
        self._job = None
        if job is not None:
            try:
                job.done.disconnect()
            except (RuntimeError, TypeError):
                pass
            try:
                job.wait(5000)
            except RuntimeError:
                pass

    # ---------- 操作 ----------
    def _on_tol(self, value):
        self.lbl_tol.setText(str(value))

    def on_brush_toggle(self, on):
        if on:
            if not self.btn_erase.isChecked() and not self.btn_restore.isChecked():
                self.btn_erase.setChecked(True)
            mode = 'erase' if self.btn_erase.isChecked() else 'restore'
            self.view.set_brush(True, mode, self.sl_brush.value())
            self.tip.setText('画笔：画过擦一条；想成片擦掉，就按住拖一圈，首尾合上再松手。再点一次「手动画笔」切回点背景。')
            self.lbl_info.setText('画笔已开：画一笔擦一条；圈一圈，松开后圈住的一片都擦掉。')
        else:
            self.view.set_brush(False, 'erase', self.sl_brush.value())
            self.btn_erase.setChecked(False)
            self.btn_restore.setChecked(False)
            self.tip.setText('点一下背景＝抠掉相连的同色区域；开「手动画笔」后按住拖，圈住要处理的地方。')

    def on_brush_mode(self, mode):
        self.btn_erase.setChecked(mode == 'erase')
        self.btn_restore.setChecked(mode == 'restore')
        if not self.btn_brush.isChecked():
            self.btn_brush.setChecked(True)
        else:
            self.view.set_brush(True, mode, self.sl_brush.value())
        if mode == 'restore':
            self.lbl_info.setText('画笔：找回模式。画过找一条；圈一圈，圈住的一片一起找回。')
        else:
            self.lbl_info.setText('画笔：擦掉模式。画过擦一条；圈一圈，圈住的一片一起擦掉。')

    def _on_brush_size(self, value):
        self.lbl_brush.setText(str(value))
        if self.btn_brush.isChecked():
            self.view.set_brush(True, 'erase' if self.btn_erase.isChecked() else 'restore',
                                value)

    def on_brush_stroke(self, stroke):
        if self.work is None or not stroke:
            return
        mode = stroke.get('mode')
        self._push_undo()
        try:
            out = brush_apply(self.work, self.src, mode, stroke.get('points'),
                              stroke.get('r'))
        except Exception as e:       # noqa: BLE001
            if self._undo:
                self._undo.pop()
            self.lbl_info.setText('画笔没生效：%s' % e)
            return
        self.work = out
        self._show()
        if stroke_is_closed(stroke.get('points'), stroke.get('r')):
            where = '圈住的一片'
        else:
            where = '画过的一条'
        self.lbl_info.setText('画笔：%s了%s ｜ 现在是 %d×%d'
                              % ('找回' if mode == 'restore' else '擦掉',
                                 where, out.width, out.height))
        self._set_buttons(True)

    def on_open(self):
        path, _f = QtWidgets.QFileDialog.getOpenFileName(
            self, '选一张要抠的图', '',
            '图片 (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.gif *.tif *.tiff);;所有文件 (*.*)')
        if path:
            self.load_file(path)

    def on_auto(self):
        if self.work is None:
            return
        self._push_undo()
        self._run(auto_cut, self.work.copy(), self.sl_tol.value())

    def on_picked(self, x, y):
        if self.work is None:
            return
        self._push_undo()
        self._run(wand_cut, self.work.copy(), (x, y), self.sl_tol.value(),
                  self.chk_soft.isChecked())

    def on_undo(self):
        if not self._undo:
            return
        self.work = self._undo.pop()
        self._show()
        self.lbl_info.setText('退回上一步 ｜ 现在是 %d×%d' % self.work.size)
        self._set_buttons(True)

    def on_reset(self):
        if self.src is None:
            return
        self.work = self.src.copy()
        self._undo = []
        self._show()
        self.lbl_info.setText('已还原到打开时的图 ｜ %d×%d' % self.work.size)
        self._set_buttons(True)

    def on_save(self):
        if self.work is None:
            return
        img = trim_image(self.work) if self.chk_trim.isChecked() else self.work
        path, _f = QtWidgets.QFileDialog.getSaveFileName(
            self, '保存抠好的图', '抠图-%s.png' % time.strftime('%m%d-%H%M'), 'PNG (*.png)')
        if not path:
            return
        if not path.lower().endswith('.png'):
            path += '.png'
        try:
            img.save(path, 'PNG')
        except Exception as e:      # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, '没存上', str(e))
            return
        self.lbl_info.setText('存好了：%s ｜ %d×%d' % (os.path.basename(path),
                                                     img.width, img.height))

    def on_use_icon(self):
        if self.work is None:
            return
        key = self.cb_target.currentData()
        t = self.win._target_of_key(key) if key else None
        if t is None:
            QtWidgets.QMessageBox.information(self, '先选一个图标',
                                              '在右边下拉里挑一个要换的程序')
            return
        img = trim_image(self.work) if self.chk_trim.isChecked() else self.work
        tmp = os.path.join(tempfile.gettempdir(), 'IconSkin-cut-%d.png' % int(time.time() * 100))
        try:
            img.save(tmp, 'PNG')
        except Exception as e:      # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, '没存上临时文件', str(e))
            return
        self.win.tabs.setCurrentIndex(0)
        self.win._apply_image_to(t, tmp, keep=True)

    def on_use_cursor(self):
        """把抠好的图直接当鼠标皮肤：先选位置，再写进系统"""
        if self.work is None:
            return
        menu = QtWidgets.QMenu(self)
        for slot, label, _keys in cursors.available_slots():
            act = menu.addAction(label)
            act.triggered.connect(
                lambda _checked=False, s=slot: self._apply_cursor(s))
        menu.exec(self.btn_cursor.mapToGlobal(
            QtCore.QPoint(0, self.btn_cursor.height())))

    def _apply_cursor(self, slot):
        img = trim_image(self.work) if self.chk_trim.isChecked() else self.work
        tmp = os.path.join(tempfile.gettempdir(),
                           'IconSkin-cut-cur-%d.png' % int(time.time() * 100))
        try:
            img.save(tmp, 'PNG')
            cur = cursorgen.convert(tmp, name='抠图-%s' % slot)
            cursors.backup_current()
            merged = cursors.stash_files({slot: cur}, '抠图')
            n = cursors.apply_mapping(merged, '抠图')
        except Exception as e:      # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, '没换成鼠标皮肤', str(e))
            return
        label = next((l for s, l, _k in cursors.available_slots() if s == slot), slot)
        self.win.write_log('「抠图」设为鼠标皮肤：%s（%d 个位置）' % (label, n))
        page = self.win._ensure_cursor_page()
        page.state = slot
        page.refresh()
        page.show_state(slot)
        self.win.tabs.setCurrentWidget(self.win._cursor_host)
        self.lbl_info.setText('已设为鼠标皮肤「%s」；不满意可在鼠标皮肤页「回到换之前」。' % label)

    # ---------- 下拉 ----------
    def refresh(self):
        """进这一页时把图标列表对一遍；尽量保留原来选的那一项"""
        old = self.cb_target.currentData()
        self.cb_target.blockSignals(True)
        self.cb_target.clear()
        sel = self.win.selected_targets()
        sel_key = sel[0].key if sel else ''
        for t in self.win.targets:
            self.cb_target.addItem(t.label, t.key)
        if not self.win.targets:
            self.cb_target.addItem('还没有扫描到图标', '')
        want = old or sel_key
        if want:
            i = self.cb_target.findData(want)
            if i >= 0:
                self.cb_target.setCurrentIndex(i)
        self.cb_target.blockSignals(False)
        self._set_buttons(self.work is not None)

    # ---------- 拖放 ----------
    def dragEnterEvent(self, event):
        if self._paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if self._paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = self._paths(event)
        if paths:
            event.acceptProposedAction()
            self.load_file(paths[0])

    @staticmethod
    def _paths(event):
        md = event.mimeData()
        if not md.hasUrls():
            return []
        return [p for p in (u.toLocalFile() for u in md.urls())
                if p and os.path.isfile(p) and packs.is_image(p)]
