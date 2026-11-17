"""按钮的小动效。

QSS 没有 transition，想动只能靠属性动画：这里动 QGraphicsDropShadowEffect 的
模糊半径，鼠标停留时亮一圈蓝光，按下去光收一点，像按钮被压进桌面。
"""
from PySide6 import QtCore, QtGui, QtWidgets


class ButtonGlow(QtCore.QObject):
    """给主按钮挂一圈会呼吸的柔光"""

    def __init__(self, btn, rgb=(91, 140, 255), parent=None):
        super().__init__(parent or btn)
        self.btn = btn
        fx = QtWidgets.QGraphicsDropShadowEffect(btn)
        fx.setOffset(0, 4)
        fx.setBlurRadius(0)
        c = QtGui.QColor(rgb[0], rgb[1], rgb[2], 0)
        fx.setColor(c)
        btn.setGraphicsEffect(fx)
        self.fx = fx
        self._a = QtCore.QPropertyAnimation(fx, b'blurRadius', self)
        self._a.setDuration(170)
        self._a.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        btn.installEventFilter(self)

    def _go(self, blur, alpha, offset_y):
        c = self.fx.color()
        c.setAlpha(alpha)
        self.fx.setColor(c)
        self.fx.setOffset(0, offset_y)
        self._a.stop()
        self._a.setStartValue(self.fx.blurRadius())
        self._a.setEndValue(blur)
        self._a.start()

    def eventFilter(self, obj, ev):
        et = ev.type()
        if et == QtCore.QEvent.Type.Enter:
            self._go(24, 120, 6)
        elif et == QtCore.QEvent.Type.Leave:
            self._go(0, 0, 4)
        elif et == QtCore.QEvent.Type.MouseButtonPress:
            self._go(10, 70, 2)
        elif et == QtCore.QEvent.Type.MouseButtonRelease:
            if self.btn.underMouse():
                self._go(24, 120, 6)
            else:
                self._go(0, 0, 4)
        elif et == QtCore.QEvent.Type.Hide:
            self._go(0, 0, 4)
        return False


def use_hand_cursor(widget):
    """整窗的按钮都用小手光标，别再是箭头"""
    for b in widget.findChildren(QtWidgets.QPushButton):
        b.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
