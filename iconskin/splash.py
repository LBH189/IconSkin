# -*- coding: utf-8 -*-
"""启动时的加载卡片：圆角深色面板 + 会跑的进度条，扫描完自动淡出

纯自绘，不依赖样式表，避免主窗口那套 QSS 把它带歪。
"""
import math
import os
import time

from PySide6 import QtCore, QtGui, QtWidgets

W, H = 420, 178
MIN_SHOW_MS = 1100          # 再快也让动画走完一遍，别一闪就没


class Splash(QtWidgets.QWidget):
    """启动loading：set_progress 推进度，finish 收尾"""

    def __init__(self, version='', icon_path=''):
        super().__init__(None,
                         QtCore.Qt.WindowType.SplashScreen
                         | QtCore.Qt.WindowType.FramelessWindowHint
                         | QtCore.Qt.WindowType.WindowStaysOnTopHint
                         | QtCore.Qt.WindowType.NoDropShadowWindowHint)
        self.setWindowTitle('图标皮肤 · 正在启动')
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(W, H)
        self._target = 0.0
        self._val = 0.0
        self._phase = 0.0
        self._status = '正在准备 …'
        self._version = version or ''
        self._subtitle = ('v%s · 正在读取桌面图标' % version) if version else '正在读取桌面图标'
        self._logo = QtGui.QPixmap(icon_path) if icon_path and os.path.exists(icon_path) \
            else QtGui.QPixmap()
        self._t0 = time.monotonic()
        self._done = False
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._center()

    # ---------- 外部接口 ----------
    def set_progress(self, value, status=None):
        """value 0..1；status 传了就换一行说明"""
        self._target = max(self._target, min(1.0, float(value)))
        if status:
            self._status = status
        self.update()

    def finish(self):
        """把进度推到 100%，到最短展示时间后淡出"""
        if self._done:
            return
        self._done = True
        self._target = 1.0
        left = MIN_SHOW_MS - int((time.monotonic() - self._t0) * 1000)
        QtCore.QTimer.singleShot(max(0, left) + 120, self._fade_out)

    # ---------- 内部 ----------
    def _center(self):
        screen = QtWidgets.QApplication.primaryScreen()
        if not screen:
            return
        geo = screen.availableGeometry()
        self.move(geo.center().x() - W // 2, int(geo.center().y() - H * 0.42))

    def _tick(self):
        self._val += (self._target - self._val) * 0.18
        if self._target - self._val < 0.002:
            self._val = self._target
        self._phase += 0.055
        self.update()

    def _fade_out(self):
        anim = QtCore.QPropertyAnimation(self, b'windowOpacity', self)
        anim.setDuration(220)
        anim.setStartValue(self.windowOpacity())
        anim.setEndValue(0.0)
        anim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        anim.finished.connect(self.close)
        self._fade = anim
        anim.start()

    def paintEvent(self, event):      # noqa: N802
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = QtCore.QRectF(0.5, 0.5, W - 1, H - 1)
        path = QtGui.QPainterPath()
        path.addRoundedRect(rect, 16, 16)

        # 卡片底：深色竖向渐变
        bg = QtGui.QLinearGradient(0, 0, 0, H)
        bg.setColorAt(0.0, QtGui.QColor('#1a2030'))
        bg.setColorAt(1.0, QtGui.QColor('#12161f'))
        p.fillPath(path, bg)

        # 左上角一点绿光，微微呼吸
        glow = 0.5 + 0.5 * (1 + math.sin(self._phase))
        radial = QtGui.QRadialGradient(60, 40, 190)
        c = QtGui.QColor('#5ad19a')
        c.setAlpha(int(10 + 10 * glow))
        radial.setColorAt(0.0, c)
        c2 = QtGui.QColor('#5ad19a')
        c2.setAlpha(0)
        radial.setColorAt(1.0, c2)
        p.fillPath(path, radial)

        # 描边
        p.setPen(QtGui.QPen(QtGui.QColor('#2b3343'), 1))
        p.drawPath(path)

        # 图标
        box = QtCore.QRectF(26, 30, 60, 60)
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor('#1d2536'))
        rp = QtGui.QPainterPath()
        rp.addRoundedRect(box, 12, 12)
        p.fillPath(rp, QtGui.QColor('#1d2536'))
        p.setPen(QtGui.QPen(QtGui.QColor(90, 209, 154, int(40 + 40 * glow)), 1))
        p.drawPath(rp)
        if not self._logo.isNull():
            pm = self._logo.scaled(40, 40,
                                   QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                                   QtCore.Qt.TransformationMode.SmoothTransformation)
            x = box.center().x() - pm.width() / 2
            y = box.center().y() - pm.height() / 2
            p.drawPixmap(int(x), int(y), pm)

        # 标题
        p.setPen(QtGui.QColor('#eff2f7'))
        f = QtGui.QFont('Microsoft YaHei UI', 13)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QtCore.QRectF(102, 26, 250, 28),
                   QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter,
                   '图标皮肤 IconSkin')

        p.setPen(QtGui.QColor('#6b7288'))
        f2 = QtGui.QFont('Microsoft YaHei UI', 8)
        p.setFont(f2)
        p.drawText(QtCore.QRectF(103, 52, 250, 20),
                   QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter,
                   self._subtitle)

        # 状态行
        p.setPen(QtGui.QColor('#8ba0c8'))
        f3 = QtGui.QFont('Microsoft YaHei UI', 9)
        p.setFont(f3)
        p.drawText(QtCore.QRectF(26, 100, W - 100, 20),
                   QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter,
                   self._status)
        p.setPen(QtGui.QColor('#6b7288'))
        p.setFont(QtGui.QFont('Microsoft YaHei UI', 8))
        p.drawText(QtCore.QRectF(W - 74, 100, 48, 20),
                   QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter,
                   '%d%%' % int(round(self._val * 100)))

        # 进度槽
        track = QtCore.QRectF(26, 132, W - 52, 6)
        tp = QtGui.QPainterPath()
        tp.addRoundedRect(track, 3, 3)
        p.fillPath(tp, QtGui.QColor('#232b3a'))

        w = track.width() * max(0.0, min(1.0, self._val))
        if w > 0.5:
            fill = QtCore.QRectF(track.x(), track.y(), w, track.height())
            fp = QtGui.QPainterPath()
            fp.addRoundedRect(fill, 3, 3)
            grad = QtGui.QLinearGradient(fill.left(), 0, fill.right(), 0)
            grad.setColorAt(0.0, QtGui.QColor('#3fbf8a'))
            grad.setColorAt(1.0, QtGui.QColor('#6fe3b3'))
            p.fillPath(fp, grad)
            # 一道高光沿着进度条跑
            if w > 24:
                pos = (self._phase * 0.9) % 2.0
                shift = (pos - 1.0) * fill.width()
                hl = QtCore.QRectF(fill.center().x() + shift - 14, fill.y(), 28, fill.height())
                hg = QtGui.QLinearGradient(hl.left(), 0, hl.right(), 0)
                hg.setColorAt(0.0, QtGui.QColor(255, 255, 255, 0))
                hg.setColorAt(0.5, QtGui.QColor(255, 255, 255, 70))
                hg.setColorAt(1.0, QtGui.QColor(255, 255, 255, 0))
                p.setClipPath(fp)
                p.fillRect(hl, hg)
                p.setClipping(False)

        # 底部一行小字
        p.setPen(QtGui.QColor('#555d70'))
        p.setFont(QtGui.QFont('Microsoft YaHei UI', 8))
        p.drawText(QtCore.QRectF(26, 146, W - 52, 18),
                   QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter,
                   '第一次打开会慢一点，之后快很多')
