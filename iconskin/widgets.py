# -*- coding: utf-8 -*-
"""两个能接拖放的小控件：目标列表和右下角的「在此处上传图片」框。

两者原来各自写了一份一样的「从拖放事件里挑出图片路径」，这里只留一份。
"""
import os

from PySide6 import QtCore, QtGui, QtWidgets

from . import packs

def drop_paths(event):
    """拖放事件里那些本机存在的图片 / ico 路径"""
    md = event.mimeData()
    if not md.hasUrls():
        return []
    return [p for p in (u.toLocalFile() for u in md.urls())
            if p and os.path.isfile(p)
            and (p.lower().endswith('.ico') or packs.is_image(p))]

class TargetGrid(QtWidgets.QListWidget):
    """图标墙：一格一个程序，图标并排铺开。

    点一格就在右栏出它的预览和上传入口；鼠标停上去看详细说明；
    把图片直接拖到某一格上，也能给那一项换图标。
    """
    files_dropped = QtCore.Signal(str, list)      # (目标 key, 图片路径)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('icongrid')
        self.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        self.setFlow(QtWidgets.QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        self.setMovement(QtWidgets.QListView.Movement.Static)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setIconSize(QtCore.QSize(46, 46))
        self.setGridSize(QtCore.QSize(100, 112))
        self.setSpacing(2)
        self.setWordWrap(True)
        self.setUniformItemSizes(True)
        self.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QtWidgets.QAbstractItemView.DragDropMode.DropOnly)

    # ---------- 往里放格子 ----------
    def add_target(self, label, key, icon=None, tip=''):
        it = QtWidgets.QListWidgetItem(icon or QtGui.QIcon(), label)
        it.setData(QtCore.Qt.ItemDataRole.UserRole, key)
        it.setToolTip(tip)
        it.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter
                            | QtCore.Qt.AlignmentFlag.AlignTop)
        it.setSizeHint(self.gridSize())
        self.addItem(it)
        return it

    def key_at(self, pos):
        it = self.itemAt(pos)
        return it.data(QtCore.Qt.ItemDataRole.UserRole) if it else ''

    # ---------- 拖放 ----------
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
        key = self.key_at(event.position().toPoint())
        if key:
            self.files_dropped.emit(key, paths)


class UploadBox(QtWidgets.QFrame):
    """预览下方那块空框：把任意图片拖进来，或点一下选图，自动转成 ico"""
    files_dropped = QtCore.Signal(list)
    clicked = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('upload')
        self.setAcceptDrops(True)
        self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.setMinimumHeight(100)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(3)
        lay.addStretch(1)
        self.lbl_plus = QtWidgets.QLabel('＋')
        self.lbl_plus.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_plus.setObjectName('dropPlus')
        lay.addWidget(self.lbl_plus)
        self.lbl_main = QtWidgets.QLabel('把图片拖到这里')
        self.lbl_main.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_main.setObjectName('dropMain')
        lay.addWidget(self.lbl_main)
        self.lbl_hint = QtWidgets.QLabel('png / jpg / webp / gif / bmp 都行\n不用转 ico，自动转成多种尺寸')
        self.lbl_hint.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setObjectName('dropHint')
        lay.addWidget(self.lbl_hint)
        lay.addStretch(1)
        self.setToolTip('图片什么格式都行，不用先转 ico；换的是左侧选中的那一项')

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
