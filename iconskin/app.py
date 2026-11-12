# -*- coding: utf-8 -*-
"""图标皮肤 IconSkin —— 图形界面（Qt 版）。

把软件图标抠成透明底，生成图标包，并一键替换到 Nexus 停靠栏和桌面快捷方式。
"""
import os
import shutil
import sys
import time

from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets

from . import apply as A
from . import core
from . import fixup
from . import libs
from . import packs
from . import targets as T
from .jobs import Job
from .library import LibraryDialog

QSS = """
QWidget { background:#14161d; color:#e8ecf5; font-family:"Microsoft YaHei UI"; font-size:13px; }
QLabel { background:transparent; }
QLabel#title { font-size:22px; font-weight:600; color:#f3f6fc; }
QLabel#subtitle { color:#8992a8; font-size:12px; }
QLabel#muted { color:#79839a; }
QFrame#card { background:#1c1f27; border:1px solid #262b36; border-radius:12px; }
QFrame#hline { background:#262b36; max-height:1px; border:none; }
QPushButton { background:#242833; color:#dfe6f5; border:1px solid #2e3442;
              border-radius:8px; padding:8px 16px; }
QPushButton:hover { background:#2b3140; border-color:#3a4356; }
QPushButton:pressed { background:#333a4c; }
QPushButton:disabled { color:#5a6274; background:#1b1e26; border-color:#252a35; }
QPushButton#primary { background:#5b8cff; border:1px solid #5b8cff; color:#ffffff;
                      font-weight:600; }
QPushButton#primary:hover { background:#6f9bff; border-color:#6f9bff; }
QPushButton#primary:pressed { background:#4a7bf0; }
QPushButton#primary:disabled { background:#33415f; border-color:#33415f; color:#8e99ad; }
QPushButton#ghost { background:transparent; border:1px solid #2e3442; color:#c2cbdd; }
QPushButton#ghost:hover { background:#1f232c; border-color:#3a4356; }
QPushButton#ghost:pressed { background:#252b38; }
QPushButton#mini { padding:2px 8px; font-size:12px; border-radius:6px;
                   background:#242833; border:1px solid #2e3442; }
QPushButton#mini:hover { background:#2e3546; border-color:#3f4a60; }
QLineEdit, QComboBox { background:#1f232c; border:1px solid #2e3442; border-radius:8px;
                       padding:7px 10px; color:#dfe6f5;
                       selection-background-color:#31446b; }
QLineEdit:hover, QComboBox:hover { border-color:#3a4356; }
QLineEdit:focus, QComboBox:focus { border-color:#5b8cff; }
QComboBox::drop-down { border:none; width:20px; }
QComboBox QAbstractItemView { background:#1f232c; border:1px solid #2e3442; border-radius:8px;
                              selection-background-color:#31446b; outline:none; padding:4px; }
QTableWidget { background:#1c1f27; border:1px solid #262b36; border-radius:10px;
               gridline-color:transparent; }
QTableWidget::item { padding:6px 8px; }
QTableWidget::item:hover { background:#22262f; }
QTableWidget::item:selected { background:#2b3a58; color:#ffffff; }
QHeaderView::section { background:#1c1f27; color:#8d96ab; padding:9px 8px 9px 0px;
                       border:none; border-bottom:1px solid #2c313d; font-weight:600; }
QTableCornerButton::section { background:#1c1f27; border:none; }
QPlainTextEdit { background:#191c24; border:1px solid #262b36; border-radius:10px;
                 color:#8f98ad; font-family:Consolas; font-size:12px; padding:8px 10px; }
QProgressBar { background:#20242e; border:none; border-radius:2px; text-align:center;
               color:transparent; }
QProgressBar::chunk { background:#5b8cff; border-radius:2px; }
QSlider::groove:horizontal { height:4px; background:#2a3040; border-radius:2px; }
QSlider::sub-page:horizontal { background:#4d78e0; border-radius:2px; }
QSlider::handle:horizontal { width:14px; margin:-5px 0; background:#84a9ff;
                             border-radius:7px; }
QSlider::handle:horizontal:hover { background:#9dbbff; }
QSlider::groove:horizontal:disabled { background:#242a36; }
QSlider::handle:horizontal:disabled { background:#3a4254; }
QRadioButton { background:transparent; padding:3px 2px; spacing:8px; }
QRadioButton::indicator { width:15px; height:15px; border-radius:8px;
                          border:1px solid #454e63; background:transparent; }
QRadioButton::indicator:hover { border-color:#6f7d99; }
QRadioButton::indicator:checked { border:1px solid #5b8cff; background:#5b8cff; }
QRadioButton:disabled { color:#5a6274; }
QRadioButton::indicator:disabled { border-color:#343c4d; }
QCheckBox { background:transparent; padding:4px 0; }
QCheckBox::indicator { width:15px; height:15px; border-radius:5px;
                       border:1px solid #454e63; background:transparent; }
QCheckBox::indicator:checked { background:#5b8cff; border:1px solid #5b8cff; }
QScrollArea { background:transparent; border:none; }
QScrollArea > QWidget > QWidget { background:transparent; }
QScrollBar:vertical { background:transparent; width:8px; margin:2px; }
QScrollBar::handle:vertical { background:#333b4c; border-radius:4px; min-height:36px; }
QScrollBar::handle:vertical:hover { background:#414b60; }
QScrollBar::add-line, QScrollBar::sub-line { height:0; }
QScrollBar:horizontal { background:transparent; height:8px; margin:2px; }
QScrollBar::handle:horizontal { background:#333b4c; border-radius:4px; min-width:36px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0; }
QListWidget { background:#1c1f27; border:1px solid #262b36; border-radius:10px;
              padding:6px; outline:none; }
QListWidget::item { padding:10px 10px; border-radius:8px; color:#c9d1e2; }
QListWidget::item:hover { background:#22262f; }
QListWidget::item:selected { background:#2b3a58; color:#ffffff; }
QFrame#tileslot { background:#202431; border:1px solid #262b36; border-radius:10px; }
QFrame#tilebtn { background:#202431; border:1px solid #262b36; border-radius:10px; }
QFrame#tilebtn:hover { background:#252b38; border-color:#5b8cff; }
QLabel#tilecap { color:#9aa3b8; font-size:11px; }
QToolTip { background:#242833; color:#dfe6f5; border:1px solid #3a4356; padding:5px 8px; }
"""


def image_to_icon(path, params):
    """一张普通图片 / ico → 256×256 RGBA，返回 (图, 说明)"""
    if path.lower().endswith('.ico'):
        with Image.open(path) as im:
            im.load()
            img = im.convert('RGBA')
        side = max(img.size)
        square = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        square.alpha_composite(img, ((side - img.width) // 2,
                                     (side - img.height) // 2))
        return square.resize((256, 256), Image.LANCZOS), '取 ico 里最大的一张'
    img = Image.open(path)
    img.load()
    img = img.convert('RGBA')
    return core.cut_image(img, params)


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
        md = event.mimeData()
        if not md.hasUrls():
            return []
        out = []
        for u in md.urls():
            p = u.toLocalFile()
            if not p or not os.path.isfile(p):
                continue
            if p.lower().endswith(packs.IMAGE_EXTS + ('.ico',)):
                out.append(p)
        return out

    def dragEnterEvent(self, event):
        if self._paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if not self._paths(event):
            event.ignore()
            return
        row = self.rowAt(event.position().toPoint().y())
        if row >= 0:
            self.setCurrentCell(row, 0)
        event.acceptProposedAction()

    def dropEvent(self, event):
        paths = self._paths(event)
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
        self.setStyleSheet(
            'QFrame#upload { background:#1a1e27; border:1px dashed #3b465c;'
            ' border-radius:10px; }'
            'QFrame#upload:hover { border-color:#5b8cff; background:#1d2534; }')
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(5)
        lay.addStretch(1)
        self.lbl_main = QtWidgets.QLabel('在此处上传图片')
        self.lbl_main.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_main.setStyleSheet('font-size:14px; color:#cfd8ea; background:transparent;')
        lay.addWidget(self.lbl_main)
        self.lbl_hint = QtWidgets.QLabel('png / jpg / bmp / webp / gif / ico 都行，自动转成 ico')
        self.lbl_hint.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet('font-size:11px; color:#79839a; background:transparent;')
        lay.addWidget(self.lbl_hint)
        lay.addStretch(1)
        self.setToolTip('拖一张图进来，或点一下选图；换的是左侧选中的那一项')

    @staticmethod
    def _paths(event):
        md = event.mimeData()
        if not md.hasUrls():
            return []
        out = []
        for u in md.urls():
            p = u.toLocalFile()
            if p and os.path.isfile(p) and p.lower().endswith(packs.IMAGE_EXTS + ('.ico',)):
                out.append(p)
        return out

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
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self.files_dropped.emit(paths)

    def mouseReleaseEvent(self, event):
        self.clicked.emit()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('图标皮肤 IconSkin')
        self.resize(1200, 860)
        self.setMinimumSize(1060, 720)
        icon = packs.asset_path('app.ico')
        if os.path.exists(icon):
            self.setWindowIcon(QtGui.QIcon(icon))

        self.targets = []
        self.pack_list = []
        self.jobs = []
        self.link_groups = {}
        self._preview_cache = {}
        # 参数一动就重画预览：稍微延时合并连续拖动
        self._pv_timer = QtCore.QTimer(self)
        self._pv_timer.setSingleShot(True)
        self._pv_timer.timeout.connect(self._preview_now)
        self._src_cache = {}        # 目标 key -> (原图, 说明)，避免每拖一格都去读 exe
        self._pv_key = None         # 上一次画出来的图标值，用来判断系统里有没有变
        self._lib_autofill_done = False   # 本次运行是否已按本机程序补过图标库
        self._lnk_cache = {}        # 快捷方式文件 -> (改动时间, IconLocation)
        # 这一项在别处被改（资源管理器、Nexus）时，预览自己跟上
        self._live_timer = QtCore.QTimer(self)
        self._live_timer.setInterval(1500)
        self._live_timer.timeout.connect(self._check_live_icon)
        self._live_timer.start()

        # 界面状态记忆：窗口位置、上次用的图标包、关闭窗口时是收托盘还是退出
        self.settings = QtCore.QSettings('IconSkin', 'IconSkin')
        self._quitting = False
        self.close_to_tray = self.settings.value('ui/close_to_tray', True, type=bool)
        self._tray_hint_shown = self.settings.value('ui/tray_hint_shown', False, type=bool)
        geo = self.settings.value('ui/geometry')
        if geo is not None:
            self.restoreGeometry(geo)

        self._build()
        self._build_tray()
        QtCore.QTimer.singleShot(60, self.scan_targets)

    # ---------- 界面 ----------
    def _build(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root = QtWidgets.QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(12)

        head = QtWidgets.QHBoxLayout()
        title_box = QtWidgets.QVBoxLayout()
        t = QtWidgets.QLabel('图标皮肤')
        t.setObjectName('title')
        s = QtWidgets.QLabel('拖一张图进来变成图标，换到停靠栏、桌面和系统图标')
        s.setObjectName('subtitle')
        title_box.addWidget(t)
        title_box.addWidget(s)
        head.addLayout(title_box)
        head.addStretch(1)
        self.btn_revert = QtWidgets.QPushButton('还原原图标')
        self.btn_revert.setObjectName('ghost')
        self.btn_revert.clicked.connect(self.on_revert)
        head.addWidget(self.btn_revert)
        self.btn_apply = QtWidgets.QPushButton('应用到停靠栏 + 桌面')
        self.btn_apply.setObjectName('primary')
        self.btn_apply.clicked.connect(self.on_apply)
        head.addWidget(self.btn_apply)
        root.addLayout(head)

        # 图标包工具条
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel('图标包'))
        self.cb_pack = QtWidgets.QComboBox()
        self.cb_pack.setMinimumWidth(200)
        self.cb_pack.currentTextChanged.connect(self._on_pack_changed)
        bar.addWidget(self.cb_pack)
        self.btn_lib_open = QtWidgets.QPushButton('图标库 …')
        self.btn_lib_open.setToolTip('查看所有图标包，导入自己的图标或直接使用生成的图标库')
        self.btn_lib_open.clicked.connect(self.open_library)
        bar.addWidget(self.btn_lib_open)
        b_scan = QtWidgets.QPushButton('重新扫描')
        b_scan.clicked.connect(self.scan_targets)
        bar.addWidget(b_scan)
        self.lbl_pack = QtWidgets.QLabel('')
        self.lbl_pack.setObjectName('muted')
        bar.addWidget(self.lbl_pack)
        bar.addStretch(1)
        self.filter = QtWidgets.QLineEdit()
        self.filter.setPlaceholderText('筛选名称 …')
        self.filter.setFixedWidth(180)
        self.filter.textChanged.connect(self._apply_filter)
        bar.addWidget(self.filter)
        root.addLayout(bar)

        # 第二条：白图标修复 / 图标库
        bar2 = QtWidgets.QHBoxLayout()
        bar2.setSpacing(8)
        self.btn_fix = QtWidgets.QPushButton('一键修复白图标')
        self.btn_fix.clicked.connect(self.on_fix_icons)
        bar2.addWidget(self.btn_fix)
        self.btn_lib = QtWidgets.QPushButton('生成图标库')
        self.btn_lib.clicked.connect(self.on_build_lib)
        self.btn_lib.setToolTip('按本机程序和你电脑上的软件补齐四套图标库；'
                                '库里已经有的图标一律不动')
        bar2.addWidget(self.btn_lib)
        hint2 = QtWidgets.QLabel('白图标＝图标缓存坏了 / 图标文件被删 / 程序本身没图标')
        hint2.setObjectName('muted')
        bar2.addWidget(hint2)
        bar2.addStretch(1)
        root.addLayout(bar2)

        split = QtWidgets.QHBoxLayout()
        root.addLayout(split, 1)

        # 左：目标列表
        self.table = TargetTable(0, 4)
        self.table.setHorizontalHeaderLabels(['名称', '来源', '图标名', '状态'])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        hh = self.table.horizontalHeader()
        hh.setDefaultAlignment(QtCore.Qt.AlignmentFlag.AlignLeft
                               | QtCore.Qt.AlignmentFlag.AlignVCenter)
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Stretch)
        for i in (1, 2, 3):
            hh.setSectionResizeMode(i, QtWidgets.QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 112)
        self.table.setColumnWidth(2, 196)
        self.table.setColumnWidth(3, 96)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.table.files_dropped.connect(self.on_drop_files)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._table_menu)
        split.addWidget(self.table, 1)

        # 右：预览卡片（上面可滚动，操作按钮固定在下方）
        right_pane = QtWidgets.QWidget()
        right_pane.setFixedWidth(384)
        rp = QtWidgets.QVBoxLayout(right_pane)
        rp.setContentsMargins(0, 0, 0, 0)
        rp.setSpacing(8)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QtWidgets.QFrame()
        inner.setObjectName('card')
        scroll.setWidget(inner)
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(4)

        v.addWidget(self._strong('预览'))
        # 只留一格：显示这一项此刻在系统里真正在用的那张图标
        self.lbl_before = self._preview_label(checker=True)
        v.addWidget(self._with_caption('原图标', self.lbl_before), 0,
                    QtCore.Qt.AlignmentFlag.AlignHCenter)

        self.lbl_note = QtWidgets.QLabel('选中左侧项目查看效果')
        self.lbl_note.setObjectName('muted')
        self.lbl_note.setWordWrap(True)
        self.lbl_note.setMinimumHeight(30)
        v.addWidget(self.lbl_note)

        # 拖图换图标：把 png / jpg / bmp / webp / gif / ico 拖进来，自动转成 ico
        self.upload = UploadBox()
        self.upload.files_dropped.connect(self.on_drop_icon)
        self.upload.clicked.connect(self.on_pick_icon)
        v.addWidget(self.upload)

        v.addSpacing(4)
        v.addStretch(1)
        rp.addWidget(scroll, 1)
        split.addWidget(right_pane)

        self.pb = QtWidgets.QProgressBar()
        self.pb.setRange(0, 100)
        self.pb.setValue(0)
        root.addWidget(self.pb)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(92)
        root.addWidget(self.log)

    def _strong(self, text):
        lb = QtWidgets.QLabel(text)
        lb.setStyleSheet('font-weight:600; font-size:14px; color:#dfe6f5;')
        return lb

    def _preview_label(self, checker=False):
        lb = QtWidgets.QLabel()
        lb.setFixedSize(112, 112)
        lb.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        lb.setStyleSheet('background:%s; border:1px solid #313847; border-radius:10px;'
                         % ('#2a3040' if checker else '#eef0f5'))
        return lb

    def _with_caption(self, caption, widget):
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(widget, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        lb = QtWidgets.QLabel(caption)
        lb.setObjectName('muted')
        lb.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        box.addWidget(lb)
        w = QtWidgets.QWidget()
        w.setLayout(box)
        box.setContentsMargins(0, 0, 0, 0)
        return w

    # ---------- 托盘 ----------
    def _build_tray(self):
        """托盘常驻：不开着大窗口也能直接应用/还原（学 TranslucentTB、LinkEcho 的轻交互）"""
        self.tray = None
        if not QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
            self.close_to_tray = False
            return
        icon = QtGui.QIcon(packs.asset_path('app.ico'))
        self.tray = QtWidgets.QSystemTrayIcon(icon, self)
        self.tray.setToolTip('图标皮肤 IconSkin')
        menu = QtWidgets.QMenu()
        act_show = menu.addAction('显示主界面')
        act_show.triggered.connect(self._show_from_tray)
        menu.addSeparator()
        act_apply = menu.addAction('应用到停靠栏 + 桌面')
        act_apply.triggered.connect(lambda: self._tray_then(self.on_apply))
        act_lib = menu.addAction('换一套图标库 …')
        act_lib.triggered.connect(lambda: self._tray_then(self.open_library))
        act_fix = menu.addAction('一键修复白图标')
        act_fix.triggered.connect(lambda: self._tray_then(self.on_fix_icons))
        act_back = menu.addAction('还原原图标')
        act_back.triggered.connect(lambda: self._tray_then(self.on_revert))
        menu.addSeparator()
        self.act_close_tray = menu.addAction('关闭窗口时收进托盘')
        self.act_close_tray.setCheckable(True)
        self.act_close_tray.setChecked(bool(self.close_to_tray))
        self.act_close_tray.toggled.connect(self._set_close_to_tray)
        act_quit = menu.addAction('退出')
        act_quit.triggered.connect(self._quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason in (QtWidgets.QSystemTrayIcon.ActivationReason.Trigger,
                      QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick):
            self._show_from_tray()

    def _show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _tray_then(self, fn):
        """托盘点快捷操作时先把窗口带回来，免得对话框孤零零弹在桌面上"""
        self._show_from_tray()
        fn()

    def _set_close_to_tray(self, on):
        self.close_to_tray = bool(on)
        self.settings.setValue('ui/close_to_tray', self.close_to_tray)

    def _save_ui_state(self):
        try:
            self.settings.setValue('ui/geometry', self.saveGeometry())
            self.settings.setValue('ui/last_pack', self.current_pack() or '')
        except Exception:       # noqa: BLE001
            pass

    def _stop_jobs(self):
        """退出前等后台线程收尾：QThread 还在跑就被销毁，进程会以 0xC0000409 退出"""
        for j in list(getattr(self, 'jobs', [])):
            try:
                if j.isRunning():
                    j.wait(5000)
            except Exception:       # noqa: BLE001
                pass
        self.jobs = []

    def _quit_app(self):
        self._quitting = True
        self._save_ui_state()
        if self.tray is not None:
            self.tray.hide()
        self._stop_jobs()
        QtWidgets.QApplication.quit()

    def closeEvent(self, event):
        keep = (self.tray is not None and self.close_to_tray
                and not self._quitting)
        self._save_ui_state()
        if not keep:
            self._stop_jobs()
            super().closeEvent(event)
            return
        event.ignore()
        self.hide()
        if not self._tray_hint_shown:
            self.tray.showMessage(
                '图标皮肤',
                '窗口已收进托盘；右键托盘图标可以应用图标、换图标库或退出。',
                QtWidgets.QSystemTrayIcon.MessageIcon.Information, 4000)
            self._tray_hint_shown = True
            self.settings.setValue('ui/tray_hint_shown', True)

    # ---------- 日志 ----------
    def write_log(self, msg):
        self.log.appendPlainText(msg)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def _start(self, fn, on_done, *args):
        job = Job(fn, *args)
        job.log.connect(self.write_log)
        job.done.connect(on_done)
        job.done.connect(lambda _r, j=job: self.jobs.remove(j) if j in self.jobs else None)
        job.finished.connect(job.deleteLater)
        self.jobs.append(job)
        self.pb.setRange(0, 0)          # 忙碌状态
        job.start()
        return job

    def _end_busy(self):
        self.pb.setRange(0, 100)
        self.pb.setValue(0)

    # ---------- 扫描 ----------
    def scan_targets(self):
        if getattr(self, '_scanning', False):
            return
        self._scanning = True
        self.write_log('正在扫描停靠栏、桌面快捷方式和系统图标 …')

        def work(log=None):
            # 系统图标放最前面：这几项数量固定，排在顶上才好找
            return (T.load_system_targets() + T.load_dock_targets()
                    + T.load_desktop_targets())

        self._start(work, self._after_scan)

    def _after_scan(self, targets):
        self._scanning = False
        self._end_busy()
        self.targets = targets or []
        self._src_cache.clear()     # 重新扫描后程序路径可能变了
        # 桌面快捷方式有的写在公共桌面上，普通权限改不动，先探一下
        for t in self.targets:
            if t.kind == 'desktop':
                f = t.extra.get('file', '')
                t.writable = T.lnk_writable(f) if f else True
        # 停靠栏项 ↔ 桌面快捷方式：按真实程序路径自动对接
        self.link_groups = T.link_groups(self.targets)
        self.table.setRowCount(0)
        paired_groups = {k for k, v in self.link_groups.items() if len(v) > 1}
        for t in self.targets:
            r = self.table.rowCount()
            self.table.insertRow(r)
            name = QtWidgets.QTableWidgetItem(t.label)
            name.setData(QtCore.Qt.ItemDataRole.UserRole, t.key)
            self.table.setItem(r, 0, name)
            if t.kind == 'system':
                kind_text = '系统图标'
            elif T.exe_key(t) in paired_groups:
                kind_text = '停靠栏+桌面'
            else:
                kind_text = '停靠栏' if t.kind == 'dock' else '桌面'
            if t.extra.get('system'):
                kind_text = '系统项'
            kind = QtWidgets.QTableWidgetItem(kind_text)
            kind.setForeground(QtGui.QBrush(QtGui.QColor('#8b93a6')))
            self.table.setItem(r, 1, kind)
            ic = QtWidgets.QTableWidgetItem(t.icon_name)
            ic.setForeground(QtGui.QBrush(QtGui.QColor('#a9b2c6')))
            self.table.setItem(r, 2, ic)
            self.table.setItem(r, 3, QtWidgets.QTableWidgetItem(t.status))
        self.write_log('扫描完成：%d 个目标' % len(self.targets))
        self._log_data_dir()
        if paired_groups:
            self.write_log('已自动对接 %d 组软件路径与快捷方式（同组共用一张图标）'
                           % len(paired_groups))
        self.reload_packs()
        # 装完就能用：扫到的程序，四套包里没有对应图标的，按自家图标现算一套
        QtCore.QTimer.singleShot(400, self._autofill_library)

    # ---------- 按本机程序补齐图标库 ----------
    def _library_logos(self):
        """从本机程序自己的 exe/快捷方式里取图标，凑成 {图标名: 图}"""
        logos = {}
        for t in self.targets:
            if t.kind == 'system' or t.extra.get('system'):
                continue
            name = (t.icon_name or '').strip()
            if not name or name in logos:
                continue
            src = T.icon_source(t.path) if t.path else ''
            img = None
            if src and os.path.exists(src):
                img, _note = core.extract_best_icon(src)
                if img is None:
                    img, _err = core.shell_icon_image(src)
            if img is None and t.path and os.path.exists(t.path):
                img, _err = core.shell_icon_image(t.path)
            if img is not None:
                logos[name] = img
        # 开始菜单里的程序也算「他电脑上的软件」：名字和已收到的不重复才补
        taken = {packs._norm(n) for n in logos}
        for sm in T.start_menu_links():
            name = sm['name']
            if packs._norm(name) in taken:
                continue
            src = T.icon_source(sm['target']) if sm.get('target') else ''
            iconloc = (sm.get('icon') or '').split(',')[0].strip()
            if not (src and os.path.exists(src)):
                src = iconloc if iconloc and os.path.exists(iconloc) else ''
            img = None
            if src:
                img, _note = core.extract_best_icon(src)
                if img is None:
                    img, _err = core.shell_icon_image(src)
            if img is not None:
                logos[name] = img
                taken.add(packs._norm(name))
        return logos

    def _autofill_library(self, manual=False):
        if self._lib_autofill_done and not manual:
            return
        self._lib_autofill_done = True
        logos = self._library_logos()
        if not logos:
            if manual:
                self.write_log('没扫到能取图标的程序，先点「重新扫描」')
            return

        def work(log=None):
            return libs.build_from_logos(logos, log=log)

        def done(added):
            self._end_busy()
            if added:
                total = sum(added.values())
                self.write_log('按本机程序补齐图标库：%s（共 %d 个）'
                               % ('、'.join('%s +%d' % (k, v) for k, v in added.items()), total))
                self.reload_packs(self.current_pack())
            elif manual:
                self.write_log('四套包里已经有本机这些程序的图标了，没有新增')

        self._start(work, done)

    # ---------- 图标包 ----------
    def reload_packs(self, select=None):
        self.pack_list = packs.list_packs()
        names = [p['name'] for p in self.pack_list]
        self.cb_pack.blockSignals(True)
        self.cb_pack.clear()
        self.cb_pack.addItems(names)
        if select and select in names:
            self.cb_pack.setCurrentText(select)
        elif not select:
            # 回到上次用的那套，省得每次启动都重新挑
            saved = self.settings.value('ui/last_pack', '') if hasattr(self, 'settings') else ''
            if saved in names:
                self.cb_pack.setCurrentText(saved)
        self.cb_pack.blockSignals(False)
        self._on_pack_changed(self.cb_pack.currentText())

    def current_pack(self):
        return self.cb_pack.currentText()

    def _on_pack_changed(self, name):
        if hasattr(self, 'settings'):
            self.settings.setValue('ui/last_pack', name or '')
        for p in self.pack_list:
            if p['name'] == name:
                self.lbl_pack.setText('%d 个图标 · %s' % (
                    p['count'], packs.pack_kind(name)))
                self._refresh_statuses(name)
                return
        self.lbl_pack.setText('')

    def _log_data_dir(self):
        """数据放哪了：程序目录写不进去时明确告诉用户（不然用户找不到 packs / backups）"""
        root = packs.data_root()
        if getattr(sys, 'frozen', False):
            prog = os.path.dirname(sys.executable)
        else:
            prog = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if os.path.normcase(root) != os.path.normcase(prog):
            self.write_log('程序目录不可写，图标包和备份放在 %s' % root)

    def _refresh_statuses(self, pack_name):
        icons = packs.pack_icons(pack_name) if pack_name else {}
        for r in range(self.table.rowCount()):
            t = self._target_at(r)
            if not t:
                continue
            ico = (packs.custom_icon(t)
                   or (T.system_icon_path(t, icons, pack_name) if t.kind == 'system' else (
                       packs.find_icon(icons, t.icon_name) if icons else None)))
            item = self.table.item(r, 3)
            if ico and self._in_system(t, ico):
                text, color = '已写入', '#5ad19a'
            elif ico:
                text, color = '已生成', '#9aa3b8'
            else:
                text, color = '未生成', '#6b7288'
            item.setText(text)
            item.setForeground(QtGui.QBrush(QtGui.QColor(color)))
            item.setToolTip(self._status_reason(t, ico, pack_name, icons))
            name_item = self.table.item(r, 2)
            if name_item is not None:
                name_item.setToolTip('图标名「%s」＝包里的文件名，应用时靠它匹配'
                                     % t.icon_name)
        # 刚应用/重新扫描完，系统里的图标值可能变了，顺手把预览也刷一遍
        if self.table.rowCount() and self.selected_targets():
            self.on_preview()

    def _in_system(self, t, ico):
        """系统里现在是不是就是这张图（重启程序后也能认出来，不只靠刚应用的标记）"""
        if getattr(t, 'applied', False):
            return True
        cur = (t.extra.get('current') or '').strip()
        if not cur or not ico:
            return False
        base = os.path.normcase(cur.split(',')[0])
        return base == os.path.normcase(ico)

    def _status_reason(self, t, ico, pack_name, icons):
        """鼠标停在「状态」上看：为什么是这个状态"""
        base = ''
        builtin = bool(ico) and 'sysicons' in os.path.normcase(ico)
        if ico and self._in_system(t, ico):
            base = ('已经写进系统了\n包内文件：%s\n停靠栏要 Nexus 重启后才刷新；'
                    '桌面按 F5 或重启资源管理器就变' % os.path.basename(ico))
        elif ico and builtin:
            if t.kind == 'system':
                base = ('系统图标统一用程序自带这一套（五项同一画法），免得和包里的单张图标混搭\n'
                        '文件：%s\n'
                        '想换成包里的：包里把这五项都放齐，就会整体改用包里的' % os.path.basename(ico))
            else:
                base = ('包里没有这张，用程序自带的系统图标顶上\n文件：%s\n'
                        '点「应用到停靠栏 + 桌面」才会写进系统' % os.path.basename(ico))
        elif ico:
            base = ('图标已经在包里，还没写进系统\n包内文件：%s\n'
                    '点「应用到停靠栏 + 桌面」才会真正生效' % os.path.basename(ico))
        elif not pack_name:
            base = '还没有选中图标包：先在左上角「图标包」里挑一套'
        elif not icons:
            base = ('「%s」还是空包\n在图标库里点「导入图片」，或把图拖进右栏的虚线框现做一张'
                    % pack_name)
        else:
            base = ('「%s」里没有名为「%s」的图标\n两种补法：右键这一行「从图标库里挑一张」；'
                    '把 png / jpg / ico 拖进右栏的虚线框' % (pack_name, t.icon_name))
        if getattr(t, 'writable', True) is False:
            base += ('\n注意：这条快捷方式在公共桌面，普通权限改不动，'
                     '应用失败时可以点提示里的「以管理员身份重启」')
        return base

    def _target_at(self, row):
        item = self.table.item(row, 0)
        if not item:
            return None
        key = item.data(QtCore.Qt.ItemDataRole.UserRole)
        return next((t for t in self.targets if t.key == key), None)

    def selected_targets(self):
        rows = {i.row() for i in self.table.selectionModel().selectedRows()}
        return [self._target_at(r) for r in sorted(rows) if self._target_at(r)]

    def _apply_filter(self, text):
        text = text.strip().lower()
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 0)
            hidden = bool(text) and text not in item.text().lower()
            self.table.setRowHidden(r, hidden)

    # ---------- 参数与预览 ----------
    def current_params(self):
        return core.Params('logo', None, 22)

    def _on_select(self):
        # 选中就立刻重画：以前这里挂 150ms 的延时定时器，
        # 手快点两行或随手截屏时，右栏还停在上一条的图上，看着就是「预览错了」
        self.on_preview()

    def on_preview_auto(self):
        self.on_preview()

    # ---------- 预览 ----------
    def _schedule_preview(self, *_a):
        """参数变了：合并 200ms 内的连续变化，再重画一次"""
        if len(self.selected_targets()) != 1:
            return
        self._pv_timer.start(200)

    def on_preview(self):
        self._pv_timer.stop()
        self._preview_now()

    def _preview_now(self):
        sel = self.selected_targets()
        if not sel:
            self.lbl_note.setText('先在左侧选中一项')
            self._pv_key = None
            self._set_preview(Image.new('RGBA', (256, 256), (0, 0, 0, 0)))
            return
        t = sel[0]
        icon = self._live_icon_string(t)
        self._pv_key = icon
        img, note = self._load_icon_string(icon, t)
        more = '' if len(sel) == 1 else '（选了 %d 项，先看第一项）' % len(sel)
        if img is None and not icon:
            img = self._fallback_icon(t, note)
            if img is not None:
                self._set_preview(img)
                return
        if img is None:
            self._set_preview(Image.new('RGBA', (256, 256), (0, 0, 0, 0)))
            if t.extra.get('system') and not icon:
                self.lbl_note.setText('「%s」是 Nexus 自己画的，没有图标文件可读%s'
                                      % (t.icon_name, more))
            elif t.kind == 'system' and not icon:
                self.lbl_note.setText('「%s」现在用的是系统默认图标，没有可读的图标文件%s'
                                      % (t.icon_name, more))
            else:
                self.lbl_note.setText('「%s」读不到这张图标 ｜ %s%s'
                                      % (t.label, note or '文件不在了', more))
            return
        self._set_preview(img)
        self.lbl_note.setText('「%s」现在生效的图标 ｜ %s%s' % (t.label, note, more))

    def _fallback_icon(self, t, note=''):
        """注册表/快捷方式里没有图标值（也就是没套自定义图标）时，
        显示它此刻本来用的那张：系统项问 Shell 要 Windows 默认图标，
        程序项从它自己的 exe / 快捷方式目标里取"""
        if t.kind == 'system':
            img, err = core.shell_icon_image(T.system_shell_path(t))
            if img is not None:
                self.lbl_note.setText('「%s」没套自定义图标，现在显示的是 Windows 默认图标'
                                      % t.icon_name)
            return img
        src = T.icon_source(t.path) if t.path else ''
        if src and os.path.exists(src):
            img, how = self._load_icon_string(src + ',0', t)
            if img is not None:
                self.lbl_note.setText('「%s」没套自定义图标，现在显示的是程序自带的图标（%s）'
                                      % (t.label, how))
            return img
        if t.path and os.path.exists(t.path):
            img, _err = core.shell_icon_image(t.path)
            if img is not None:
                self.lbl_note.setText('「%s」没套自定义图标，显示的是它本来那张图标' % t.label)
            return img
        return None

    def _live_icon_string(self, t):
        """这一项此刻在系统里真正指向的图标值（路径,序号）"""
        if t.kind == 'system':
            try:
                return T.read_system_icon(t)
            except Exception:       # noqa: BLE001
                return t.extra.get('current') or ''
        if t.extra.get('dock') is not None:
            try:
                return T.read_dock_icon(t)
            except Exception:       # noqa: BLE001
                return ''
        if t.kind == 'desktop':
            return self._lnk_icon_live(t)
        return ''

    def _lnk_icon_live(self, t):
        """快捷方式当前写的 IconLocation；文件没动就吃缓存，动了才重新读"""
        f = t.extra.get('file') or ''
        if not f or not os.path.exists(f):
            return t.extra.get('current') or ''
        try:
            mtime = os.path.getmtime(f)
        except OSError:
            mtime = 0
        hit = self._lnk_cache.get(f)
        if hit and hit[0] == mtime:
            return hit[1]
        try:
            icon = T.read_lnk_icon(f) or ''
        except Exception:       # noqa: BLE001
            icon = t.extra.get('current') or ''
        self._lnk_cache[f] = (mtime, icon)
        t.extra['current'] = icon
        return icon

    @staticmethod
    def _split_icon(icon):
        """'C:\\a\\b.ico,3'、'%SystemRoot%\\system32\\imageres.dll,-109' -> (路径, 序号)"""
        icon = (icon or '').strip().strip('"')
        path, idx = icon, 0
        if ',' in icon:
            head, tail = icon.rsplit(',', 1)
            try:
                idx = int(tail.strip())
                path = head.strip()
            except ValueError:
                path, idx = icon, 0
        path = os.path.expandvars(path)
        return path, idx

    def _load_icon_string(self, icon, t):
        """把图标值变成一张图；返回 (图 或 None, 说明)"""
        path, idx = self._split_icon(icon)
        if not path:
            return None, ''
        if not os.path.exists(path):
            return None, '文件不在了：%s' % path
        if path.lower().endswith(('.ico', '.png', '.bmp', '.jpg', '.jpeg', '.gif', '.webp')):
            try:
                with Image.open(path) as im:
                    im.load()
                    return (im.convert('RGBA').resize((256, 256), Image.LANCZOS),
                            os.path.basename(path))
            except OSError as e:
                return None, '%s（%s）' % (path, e)
        cache_key = (path, idx)
        hit = self._src_cache.get(t.key)
        if hit and hit[0] == cache_key:
            return hit[1], '%s ｜ %s' % (os.path.basename(path), hit[2])
        img, note = core.extract_best_icon(path)
        if img is None:
            return None, path
        self._src_cache[t.key] = (cache_key, img, note)
        return img, '%s ｜ %s' % (os.path.basename(path), note)

    def _check_live_icon(self):
        """定时看一眼：这一项的图标在别处被换了，就重画预览"""
        if not self.isVisible():
            return
        sel = self.selected_targets()
        if len(sel) != 1:
            return
        try:
            now = self._live_icon_string(sel[0])
        except Exception:       # noqa: BLE001
            return
        if now != self._pv_key:
            self.on_preview()

    def _set_preview(self, img):
        # 按格子实际大小画（留 5px 给描边和圆角），别用固定 132 —— 否则图比格子大，会被裁掉一圈
        side = max(48, min(self.lbl_before.width(), self.lbl_before.height()) - 10)
        pic = core.preview_bg(img, 'checker').resize((side, side), Image.LANCZOS)
        data = pic.tobytes('raw', 'RGB')
        qimg = QtGui.QImage(data, side, side, side * 3, QtGui.QImage.Format.Format_RGB888).copy()
        self.lbl_before.setPixmap(QtGui.QPixmap.fromImage(qimg))

    # ---------- 应用 / 还原 ----------
    def on_apply(self):
        pack_name = self.current_pack()
        if not pack_name:
            return
        sel = self.selected_targets()
        only = None
        scope = '全部 %d 项' % len(self.targets)
        if sel:
            # 选中一项时，把同一程序的停靠栏 / 桌面入口一起算进来，
            # 否则会出现「停靠栏换了、桌面快捷方式还是旧的」这种半截状态
            groups = self.link_groups or T.link_groups(self.targets)
            only = {t.key for t in sel}
            for t in sel:
                for m in groups.get(T.exe_key(t)) or []:
                    only.add(m.key)
            scope = '选中的 %d 项' % len(sel)
            if len(only) > len(sel):
                scope += '（连同同一程序的其它入口，共 %d 项）' % len(only)
        plan = A.plan_apply(pack_name, self.targets, only)
        if plan['total'] == 0:
            has_dock_only = bool(plan['dock'])
            if not has_dock_only:
                msg = ['「%s」没有可写的图标：' % pack_name]
                if plan['missing']:
                    msg.append('· 包里没有对应图标 %d 项：%s'
                               % (len(plan['missing']), '、'.join(plan['missing'][:8])))
                if plan['blocked']:
                    msg.append('· 公共桌面没有写权限 %d 项：%s'
                               % (len(plan['blocked']), '、'.join(plan['blocked'][:8])))
                QtWidgets.QMessageBox.information(self, '没有可写的项', '\n'.join(msg))
                return

        box, btn_yes, btn_plain = self.build_apply_box(pack_name, scope, plan)
        box.exec()
        clicked = box.clickedButton()
        if clicked is None or clicked is not btn_yes and clicked is not btn_plain:
            return
        restart = bool(btn_plain is not None and clicked is btn_yes)
        if clicked is btn_plain:
            self.write_log('按你的选择：只写入，不重启 Nexus（停靠栏图标要等下次启动才刷新）')

        def work(log=None):
            # 整包应用 = 这套包说了算：以前单项插过的图挪到 custom\旧图标，不再拦住
            return A.apply_pack(pack_name, self.targets, only, log=log, restart=restart,
                                drop_custom=True)

        def done(res):
            self._end_busy()
            if res:
                self.write_log('应用完成：停靠栏 %d 项、快捷方式 %d 个、系统图标 %d 项'
                               % (res['dock'], res['lnk'], res.get('sys', 0)))
                if res['dock'] + res['lnk'] + res.get('sys', 0) == 0:
                    self.write_log('没有写出任何图标：先看下「状态」列是不是都写着未生成')
                if res['missing']:
                    self.write_log('包里没有对应图标：%s（可用「更改」逐项补）'
                                   % '、'.join(res['missing'][:10]))
                if res.get('unverified'):
                    self.write_log('[警告] 这几项注册表回读不一致：%s'
                                   % '、'.join(res['unverified'][:10]))
                if res.get('lnk_denied'):
                    self.write_log('其中 %d 个快捷方式在公共桌面，不进管理员权限改不了'
                                   % res['lnk_denied'])
                    ask = QtWidgets.QMessageBox.question(
                        self, '需要管理员权限',
                        '有 %d 个桌面快捷方式写在公共桌面上，普通权限改不动。\n'
                        '要以管理员身份重启本程序再应用一次吗？（会弹一次 UAC）'
                        % res['lnk_denied'])
                    if ask == QtWidgets.QMessageBox.StandardButton.Yes:
                        self._relaunch_as_admin()
                        return
            self._refresh_statuses(pack_name)

        self._start(work, done)

    def build_apply_box(self, pack_name, scope, plan):
        """应用前的确认框：列出会改哪些、哪些跳过，并让用户选要不要重启 Nexus"""
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle('应用图标')
        box.setIcon(QtWidgets.QMessageBox.Icon.Question)
        box.setText('把「%s」应用到%s？' % (pack_name, scope))
        lines = ['停靠栏 %d 项、桌面快捷方式 %d 个、系统图标 %d 项，共 %d 项'
                 % (len(plan['dock']), len(plan['lnk']), len(plan.get('sys') or []),
                    plan['total'])]
        skip = []
        if plan['blocked']:
            skip.append('公共桌面没权限 %d 项' % len(plan['blocked']))
        if plan['missing']:
            skip.append('包里没有图标 %d 项' % len(plan['missing']))
        if skip:
            lines.append('跳过：' + '；'.join(skip))
        lines.append('会先把原图标备份到 backups\\，随时能还原。点「显示详情」看逐项清单。')
        box.setInformativeText('\n'.join(lines))
        detail = ['【停靠栏】'] + (plan['dock'] or ['（无）'])
        detail += ['', '【桌面快捷方式】'] + (plan['lnk'] or ['（无）'])
        if plan.get('sys'):
            detail += ['', '【系统图标】'] + plan['sys']
        if plan['blocked']:
            detail += ['', '【跳过 · 需要管理员权限】'] + plan['blocked']
        if plan['missing']:
            detail += ['', '【跳过 · 包里没有同名图标】'] + plan['missing']
        box.setDetailedText('\n'.join(detail))
        if plan['dock']:
            btn_yes = box.addButton('应用并重启 Nexus',
                                    QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            btn_plain = box.addButton('只写入，先不重启',
                                      QtWidgets.QMessageBox.ButtonRole.ActionRole)
        else:
            btn_yes = box.addButton('应用', QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            btn_plain = None
        box.addButton('取消', QtWidgets.QMessageBox.ButtonRole.RejectRole)
        return box, btn_yes, btn_plain

    def _relaunch_as_admin(self):
        """以管理员身份重新拉起自己（用于修改公共桌面上的快捷方式）"""
        import ctypes
        exe = sys.executable
        params = '' if getattr(sys, 'frozen', False) else '"%s"' % os.path.abspath(sys.argv[0])
        rc = ctypes.windll.shell32.ShellExecuteW(None, 'runas', exe, params, None, 1)
        if rc > 32:
            self.write_log('已以管理员身份重新打开，请在新窗口里再点一次「应用」')
            QtCore.QTimer.singleShot(300, self.close)
        else:
            self.write_log('[警告] 没能提权启动（错误码 %d），可以手动右键程序选「以管理员身份运行」' % rc)

    def on_revert(self):
        ok = QtWidgets.QMessageBox.question(
            self, '还原',
            '把停靠栏、桌面快捷方式和系统图标都换回程序本来的图标？\n'
            '（清掉套上去的图标，不再套用备份里记着的旧自定义图标；Nexus 会重启一次）')
        if ok != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        def work(log=None):
            return A.revert(self.targets, log=log)

        def done(res):
            self._end_busy()
            if res:
                self.write_log('还原完成，有 %d 项没改回去：%s' % (len(res), '、'.join(res)))
            else:
                self.write_log('已还原成程序自带图标')
            self._refresh_statuses(self.current_pack())

        self._start(work, done)

    # ---------- 白图标修复 ----------
    def on_fix_icons(self):
        if not self.targets:
            QtWidgets.QMessageBox.information(self, '提示', '先点「重新扫描」读一遍目标')
            return
        ok = QtWidgets.QMessageBox.question(
            self, '一键修复白图标',
            '会做三件事：\n'
            '1. 把指向丢失文件 / 序号越界的图标设置改正（当前包里有同名图标就用它，'
            '没有就恢复程序自带图标）；\n'
            '2. 清掉系统的图标缓存并通知桌面刷新；\n'
            '3. 缓存被占用时会重启一次资源管理器（任务栏会闪一下）。\n\n'
            '开始修复？')
        if ok != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        pack_name = self.current_pack()

        def work(log=None):
            res = fixup.repair(self.targets, pack_name, log=log)
            return res

        def done(res):
            self._end_busy()
            if res.get('unresolved'):
                self.write_log('还有 %d 项修不了，请看上面日志：' % len(res['unresolved']))
            self._refresh_statuses(self.current_pack())

        self._start(work, done)

    # ---------- 图标库 ----------
    def on_build_lib(self):
        menu = QtWidgets.QMenu(self)
        actions = {}
        machine_act = menu.addAction('按本机程序补齐四套（霓虹/玻璃/科技/纯logo）')
        actions[machine_act] = []
        menu.addSeparator()
        for key, name, desc in libs.STYLES:
            act = menu.addAction('%s —— %s' % (name, desc))
            actions[act] = [key]
        menu.addSeparator()
        all_act = menu.addAction('全部生成（%d 套一起）' % len(libs.STYLES))
        actions[all_act] = [k for k, _n, _d in libs.STYLES]
        chosen = menu.exec(self.btn_lib.mapToGlobal(
            QtCore.QPoint(0, self.btn_lib.height())))
        if chosen is None:
            return
        keys = actions.get(chosen, [])

        def work(log=None):
            # 先把本机程序自己的图标算进四套包（库里已有的不动）
            logos = self._library_logos()
            added = libs.build_from_logos(logos, log=log) if logos else {}
            if added:
                log('按本机程序补齐：%s'
                    % '、'.join('%s +%d' % (k, v) for k, v in added.items()))
            last = ''
            for k in keys:
                log('正在生成：%s' % dict((s[0], s[1]) for s in libs.STYLES)[k])
                last, count = libs.build_library(k, log=log)
                log('「%s」完成，共 %d 个' % (last, count))
            return last or (list(added)[0] if added else '')

        def done(name):
            self._end_busy()
            self._lib_autofill_done = True
            if name:
                self.reload_packs(name)
                self.write_log('图标库已生成并切换：%s' % name)

        self._start(work, done)

    # ---------- 拖图换图标（右侧预览框） ----------
    def on_drop_icon(self, paths):
        sel = self.selected_targets()
        if len(sel) != 1:
            self.write_log('先在左侧选中要换图标的那一项，再拖图进来')
            return
        if len(paths) > 1:
            self.write_log('一次只换一项，多个文件里只用了 %s' % os.path.basename(paths[0]))
        self._apply_image_to(sel[0], paths[0])

    def on_pick_icon(self):
        sel = self.selected_targets()
        if len(sel) != 1:
            QtWidgets.QMessageBox.information(self, '提示', '先在左侧选中要换图标的那一项')
            return
        t = sel[0]
        path, _f = QtWidgets.QFileDialog.getOpenFileName(
            self, '选一张图当「%s」的图标' % t.label, '',
            '图片 (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.ico);;所有文件 (*.*)')
        if path:
            self._apply_image_to(t, path)

    # ---------- 单项更换图标（右键菜单） ----------
    def _table_menu(self, pos):
        t = self._target_at(self.table.rowAt(pos.y()))
        if t is None:
            return
        self._change_menu(t)

    def on_change_icon(self, key):
        t = next((x for x in self.targets if x.key == key), None)
        if t is None:
            return
        self._change_menu(t)

    def _change_menu(self, t):
        menu = QtWidgets.QMenu(self)
        a_lib = menu.addAction('从图标库里挑一张…')
        a_file = menu.addAction('选本机图片或 ico…')
        menu.addSeparator()
        a_orig = menu.addAction('换回程序自带图标')
        got = menu.exec(QtGui.QCursor.pos())
        if got is a_lib:
            self._change_from_lib(t)
        elif got is a_file:
            self._change_from_file(t)
        elif got is a_orig:
            self._restore_original(t)

    def _change_from_lib(self, t):
        pack_name = self.current_pack()
        if not pack_name:
            QtWidgets.QMessageBox.information(self, '提示', '先在主界面选一个图标包')
            return
        dlg = LibraryDialog(self, pack_name, pick=True)
        if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted or not dlg.picked_icon:
            return
        src_pack, icon_name, ico = dlg.picked_icon
        if not os.path.exists(ico):
            QtWidgets.QMessageBox.warning(self, '图没了', '这张图标文件不见了：%s' % ico)
            return

        def work(log=None):
            # 图标库只读：换图标只写进 custom 目录，不改库里那张
            shutil.copyfile(ico, packs.custom_icon_path(t))
            log('[更改] %s ← %s / %s' % (t.label, src_pack, icon_name))
            return A.apply_pack(pack_name, [t], only_keys={t.key}, log=log)

        def done(res):
            self._end_busy()
            self.reload_packs(pack_name)
            self.write_log('「%s」的图标已换成 %s 里的「%s」' % (t.label, src_pack, icon_name))

        self.write_log('正在给「%s」换图标 …' % t.label)
        self._start(work, done)

    def _change_from_file(self, t):
        path, _f = QtWidgets.QFileDialog.getOpenFileName(
            self, '给「%s」换图标（png / jpg / ico 都行）' % t.label, '',
            '图片 (*.png *.jpg *.jpeg *.bmp *.webp *.ico);;所有文件 (*.*)')
        if not path:
            return
        self._apply_image_to(t, path)

    def _apply_image_to(self, t, path):
        pack_name = self.current_pack()
        if not pack_name:
            QtWidgets.QMessageBox.information(self, '提示', '先在主界面选一个图标包')
            return
        params = self.current_params()

        def work(log=None):
            img, note = image_to_icon(path, params)
            if img is None:
                raise RuntimeError('读不出这张图：%s' % path)
            # 图标库只读：这张图只给当前这项用，写进 custom 目录
            core.save_icon(img, packs.custom_dir(), packs.custom_icon_stem(t))
            log('[更改] %s ← %s ｜ %s' % (t.label, os.path.basename(path), note))
            return A.apply_pack(pack_name, [t], only_keys={t.key}, log=log)

        def done(res):
            self._end_busy()
            self.reload_packs(pack_name)
            self.write_log('「%s」的图标已换成 %s（已转成多尺寸 ico 并写入）'
                           % (t.label, os.path.basename(path)))
            self._refresh_statuses(pack_name)
            self.on_preview()

        self.write_log('正在把 %s 转成图标并应用 …' % os.path.basename(path))
        self._start(work, done)

    def on_drop_files(self, row, paths):
        t = self._target_at(row)
        if t is None:
            return
        if len(paths) > 1:
            self.write_log('一次只换一项，多个文件里只用了 %s' % os.path.basename(paths[0]))
        self._apply_image_to(t, paths[0])

    def _restore_original(self, t):
        def work(log=None):
            if t.kind == 'dock':
                log('正在关闭 Nexus 以便改回原图标 …')
                T.run_ps('Stop-Process -Name Nexus -Force -ErrorAction SilentlyContinue')
                time.sleep(2)
            A.revert_one(t, log=log)
            if t.kind == 'dock':
                T.restart_nexus()
            T.refresh_icon_cache()
            return True

        def done(_res):
            self._end_busy()
            self.write_log('「%s」已换回程序自带图标' % t.label)
            self._refresh_statuses(self.current_pack())

        self._start(work, done)

    # ---------- 图标库窗口 ----------
    def open_library(self):
        dlg = LibraryDialog(self, self.current_pack())
        if dlg.exec() == QtWidgets.QDialog.DialogCode.Accepted and dlg.picked:
            self.reload_packs(dlg.picked)
            self.write_log('已切换到图标包：%s' % dlg.picked)


def main():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    font = QtGui.QFont('Microsoft YaHei UI', 9)
    app.setFont(font)
    packs.ensure_starter()
    win = MainWindow()
    win.show()
    app.exec()
