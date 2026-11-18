# -*- coding: utf-8 -*-
"""两个能接拖放的小控件：目标列表和右下角的「在此处上传图片」框。

两者原来各自写了一份一样的「从拖放事件里挑出图片路径」，这里只留一份。
"""
import os

from PySide6 import QtCore, QtGui, QtWidgets

from . import packs

DROP_EXTS = packs.IMAGE_EXTS + ('.ico',)


def drop_paths(event):
    """拖放事件里那些本机存在的图片 / ico 路径"""
    md = event.mimeData()
    if not md.hasUrls():
        return []
    return [p for p in (u.toLocalFile() for u in md.urls())
            if p and os.path.isfile(p) and p.lower().endswith(DROP_EXTS)]


class TargetTable(QtWidgets.QTableWidget):
    """目标列表：把图片 / ico 拖到哪一行，就给那一项换图标"""
    files_dropped = QtCore.Signal(int, list)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.DropOnly)

    @staticmethod
    def _paths(event):
        return drop_paths(event)

    def dragEnterEvent(self, event):
        if drop_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if not drop_paths(event):
            event.ignore()
            return
        row = self.rowAt(event.position().toPoint().y())
        if row >= 0:
            self.setCurrentCell(row, 0)
        event.acceptProposedAction()

    def dropEvent(self, event):
        paths = drop_paths(event)
        if not paths:
            event.ignore()
            return
        row = self.rowAt(event.position().toPoint().y())
        if row >= 0:
            self.files_dropped.emit(row, paths)
        event.acceptProposedAction()


class UploadBox(QtWidgets.QFrame):
    """预览下方那块空框：把任意图片拖进来，或点一下选图，自动转成 ico"""
    files_dropped = QtCore.Signal(list)
    clicked = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('upload')
        self.setAcceptDrops(True)
        self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.setMinimumHeight(104)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(5)
        lay.addStretch(1)
        self.lbl_main = QtWidgets.QLabel('在此处上传图片')
        self.lbl_main.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_main.setObjectName('dropMain')
        lay.addWidget(self.lbl_main)
        self.lbl_hint = QtWidgets.QLabel('png / jpg / bmp / webp / gif / ico 都行，自动转成 ico')
        self.lbl_hint.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('dropHint')
        lay.addWidget(self.lbl_hint)
        lay.addStretch(1)
        self.setToolTip('拖一张图进来，或点一下选图；换的是左侧选中的那一项')

    def dragEnterEvent(self, event):
        if drop_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if drop_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = drop_paths(event)
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self.files_dropped.emit(paths)

    def mouseReleaseEvent(self, event):
        self.clicked.emit()
