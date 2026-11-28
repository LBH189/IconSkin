# -*- coding: utf-8 -*-
"""图标皮肤 IconSkin —— 图形界面（Qt 版）。

把软件图标抠成透明底，换到 Nexus 停靠栏、桌面和系统图标上。
"""
from . import __version__
import gc
import os
import sys
import time
import weakref
from collections import OrderedDict

from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets

from . import apply as A
from . import core
from . import fixup
from . import packs
from . import targets as T
from .jobs import Job
from .cursorpage import CursorPage
from .cutpage import CutPage
from .theme import QSS
from .widgets import TargetGrid, UploadBox
from .uifx import ButtonGlow, use_hand_cursor


class _LimCache(OrderedDict):
    """有上限的小缓存：图只留最近用到的那些，堆太满就扔最老的

    每张图标在内存里都是 256×256 RGBA（约 256KB），不设上限的话换几轮图就一路涨。
    """

    def __init__(self, cap):
        super().__init__()
        self.cap = cap

    def __setitem__(self, key, value):
        if key in self:
            super().__delitem__(key)
        super().__setitem__(key, value)
        while len(self) > self.cap:
            self.popitem(last=False)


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
    with Image.open(path) as im:
        im.load()
        img = im.convert('RGBA')
    return core.cut_image(img, params)


class MainWindow(QtWidgets.QMainWindow):
    # 后台扫描线程把进度发回来（跨线程走队列，界面不卡）
    boot_prog = QtCore.Signal(float, str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle('图标皮肤 IconSkin v%s' % __version__)
        self.resize(1000, 640)
        self.setMinimumSize(900, 560)
        icon = packs.asset_path('app.ico')
        if os.path.exists(icon):
            self.setWindowIcon(QtGui.QIcon(icon))

        self.targets = []
        self.jobs = []
        self.link_groups = {}
        self._src_cache = _LimCache(64)   # 目标 key -> (原图, 说明)，避免每拖一格都去读 exe
        self._pil_cache = _LimCache(256)  # (key, 图标值) -> 42×42 的 PIL 图，后台算、界面贴
        self._trimmed = False
        # 启动加载卡片：由 main.py 塞进来，扫描一结束就淡出
        self.boot = None
        self._boot_over = False
        # 扫描是整段后台活儿，中间没有里程碑：让进度自己慢慢爬，别一直定在一个数
        self._boot_soft = 0.0
        self._boot_timer = QtCore.QTimer(self)
        self._boot_timer.setInterval(160)
        self._boot_timer.timeout.connect(self._boot_creep)
        self.boot_prog.connect(self._boot_step)
        self._pv_key = None         # 上一次画出来的图标值，用来判断系统里有没有变
        self._lnk_cache = _LimCache(512)  # 快捷方式文件 -> (改动时间, IconLocation)
        # 这一项在别处被改（资源管理器、Nexus）时，预览自己跟上
        self._live_timer = QtCore.QTimer(self)
        self._live_timer.setInterval(1500)
        self._live_timer.timeout.connect(self._check_live_icon)
        self._live_timer.start()
        # 桌面快捷方式的图标值在后台批量读：一次 PowerShell 读全，界面不再自己起进程
        self._lnk_syncing = False
        self._lnk_timer = QtCore.QTimer(self)
        self._lnk_timer.setInterval(10000)
        self._lnk_timer.timeout.connect(self._sync_lnk_icons)
        self._lnk_timer.start()

        # 界面状态记忆：窗口位置、关闭窗口时是收托盘还是退出
        self.settings = QtCore.QSettings('IconSkin', 'IconSkin')
        self._quitting = False
        self.close_to_tray = self.settings.value('ui/close_to_tray', True, type=bool)
        self._tray_hint_shown = self.settings.value('ui/tray_hint_shown', False, type=bool)
        # 换了新版本就按新的默认尺寸开窗：老版本记住的大窗口不再沿用
        geo = self.settings.value('ui/geometry')
        if self.settings.value('ui/geometry_for') == __version__ and geo is not None:
            self.restoreGeometry(geo)
        else:
            self.resize(1000, 640)
            self.settings.setValue('ui/geometry_for', __version__)

        self._build()
        self._build_tray()
        use_hand_cursor(self)       # 按钮统一小手光标
        # 退出时先把后台线程收干净，否则 QThread 被销毁，进程以 0xC0000409 掉掉
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._stop_jobs)
        QtCore.QTimer.singleShot(60, self.scan_targets)

    # ---------- 界面 ----------
    def _build(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        outer = QtWidgets.QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.tabs = QtWidgets.QTabWidget()
        outer.addWidget(self.tabs)

        page = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(page)
        root.setContentsMargins(18, 10, 18, 10)
        root.setSpacing(11)
        self.tabs.addTab(page, '图标')

        try:
            icon_scale = int(self.settings.value('ui/icon_scale', 100) or 100)
        except (TypeError, ValueError):
            icon_scale = 100
        icon_scale = max(80, min(150, icon_scale))

        # ---- 抬头：图标 + 名字 + 版本，右边是主操作 ----
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(12)

        logo = QtWidgets.QLabel()
        logo.setObjectName('brandLogo')
        logo.setFixedSize(40, 40)
        logo.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        pm = QtGui.QPixmap(packs.asset_path('app.png'))
        if pm.isNull():
            pm = QtGui.QIcon(packs.asset_path('app.ico')).pixmap(36, 36)
        logo.setPixmap(pm.scaled(38, 38, QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                                 QtCore.Qt.TransformationMode.SmoothTransformation))
        head.addWidget(logo)

        title_box = QtWidgets.QVBoxLayout()
        title_box.setSpacing(1)
        trow = QtWidgets.QHBoxLayout()
        trow.setSpacing(8)
        t = QtWidgets.QLabel('图标皮肤')
        t.setObjectName('title')
        trow.addWidget(t, 0, QtCore.Qt.AlignmentFlag.AlignBottom)
        self.lbl_ver = QtWidgets.QLabel('v%s' % __version__)
        self.lbl_ver.setObjectName('verChip')
        trow.addWidget(self.lbl_ver, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
        trow.addStretch(1)
        s = QtWidgets.QLabel('拖一张图，换掉停靠栏、桌面和系统图标')
        s.setObjectName('subtitle')
        title_box.addLayout(trow)
        title_box.addWidget(s)
        head.addLayout(title_box)
        head.addStretch(1)

        self.btn_revert = QtWidgets.QPushButton('还原原图标')
        self.btn_revert.setObjectName('ghost')
        self.btn_revert.setMinimumHeight(34)
        self.btn_revert.clicked.connect(self.on_revert)
        head.addWidget(self.btn_revert)
        self.btn_apply = QtWidgets.QPushButton('一键修改')
        self.btn_apply.setObjectName('primary')
        self.btn_apply.setMinimumSize(104, 34)
        self.btn_apply.clicked.connect(self.on_apply)
        self.btn_glow = ButtonGlow(self.btn_apply)
        head.addWidget(self.btn_apply)
        root.addLayout(head)

        # ---- 工具条：搜、扫、修 ----
        tools = QtWidgets.QHBoxLayout()
        tools.setSpacing(8)
        self.filter = QtWidgets.QLineEdit()
        self.filter.setPlaceholderText('搜索程序名 …')
        self.filter.setFixedWidth(200)
        self.filter.setFixedHeight(30)
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._apply_filter)
        tools.addWidget(self.filter)
        QShortcut = QtGui.QShortcut
        sc_find = QShortcut(QtGui.QKeySequence('Ctrl+F'), self)
        sc_find.activated.connect(self.filter.setFocus)
        sc_esc = QShortcut(QtGui.QKeySequence('Esc'), self.filter)
        sc_esc.setContext(QtCore.Qt.ShortcutContext.WidgetShortcut)
        sc_esc.activated.connect(self.filter.clear)
        b_scan = QtWidgets.QPushButton('重新扫描')
        b_scan.setObjectName('mini')
        b_scan.setFixedHeight(30)
        b_scan.setToolTip('重新读一遍停靠栏、桌面快捷方式和系统图标')
        b_scan.clicked.connect(self.scan_targets)
        tools.addWidget(b_scan)
        tools.addStretch(1)
        self.btn_fix = QtWidgets.QPushButton('白图标修复')
        self.btn_fix.setObjectName('link')
        self.btn_fix.setToolTip('白图标＝图标缓存坏了 / 图标文件被删 / 程序本身没图标')
        self.btn_fix.clicked.connect(self.on_fix_icons)
        tools.addWidget(self.btn_fix)
        # 公共桌面上的快捷方式要管理员权限才写得动；给个按钮，重启一次以后不再弹 UAC
        self.btn_admin = None
        if not T.is_admin():
            self.btn_admin = QtWidgets.QPushButton('以管理员重启')
            self.btn_admin.setObjectName('mini')
            self.btn_admin.setFixedHeight(28)
            self.btn_admin.setToolTip('公共桌面（C:\\Users\\Public\\Desktop）上的快捷方式'
                                      '要管理员权限才改得动；重启一次就不用每次点 UAC')
            self.btn_admin.clicked.connect(self.on_relaunch_admin)
            tools.addWidget(self.btn_admin)
        root.addLayout(tools)

        split = QtWidgets.QHBoxLayout()
        split.setSpacing(12)
        root.addLayout(split, 1)

        # 左：图标墙（一格一个程序，点一格右边就出它的预览和上传入口）
        self.grid = TargetGrid()
        self.grid.itemSelectionChanged.connect(self._on_select)
        self.grid.files_dropped.connect(self.on_drop_files)
        self.grid.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._grid_menu)
        self.grid.itemDoubleClicked.connect(self._on_tile_double)
        split.addWidget(self.grid, 1)

        # 右：预览卡片 + 拖图区（上面可滚动，窗口矮的时候不至于挤成一团）
        right_pane = QtWidgets.QWidget()
        right_pane.setFixedWidth(300)
        rp = QtWidgets.QVBoxLayout(right_pane)
        rp.setContentsMargins(0, 0, 0, 0)
        rp.setSpacing(10)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QtWidgets.QFrame()
        inner.setObjectName('card')
        scroll.setWidget(inner)
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(14, 13, 14, 14)
        v.setSpacing(7)

        pv_head = QtWidgets.QHBoxLayout()
        pv_head.addWidget(self._strong('当前图标'))
        pv_head.addStretch(1)
        self.lbl_state = QtWidgets.QLabel('未选中')
        self.lbl_state.setObjectName('stateChip')
        pv_head.addWidget(self.lbl_state)
        v.addLayout(pv_head)

        self.lbl_before = self._preview_label(checker=True)
        v.addWidget(self.lbl_before, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        cap = QtWidgets.QLabel('现在在用')
        cap.setObjectName('muted')
        cap.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        v.addWidget(cap)

        self.lbl_sel = QtWidgets.QLabel('还没有选中图标')
        self.lbl_sel.setObjectName('selName')
        self.lbl_sel.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.lbl_sel.setWordWrap(True)
        v.addWidget(self.lbl_sel)

        self.lbl_note = QtWidgets.QLabel('在左边点一格，就能给它换图')
        self.lbl_note.setObjectName('muted')
        self.lbl_note.setWordWrap(True)
        self.lbl_note.setMinimumHeight(48)
        v.addWidget(self.lbl_note)

        scale_row = QtWidgets.QHBoxLayout()
        scale_row.setSpacing(6)
        lb_scale = QtWidgets.QLabel('换出的图标大小')
        lb_scale.setObjectName('muted')
        scale_row.addWidget(lb_scale)
        self.sl_icon_scale = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.sl_icon_scale.setRange(80, 150)
        self.sl_icon_scale.setSingleStep(2)
        self.sl_icon_scale.setPageStep(10)
        self.sl_icon_scale.setValue(icon_scale)
        self.sl_icon_scale.setToolTip('调到 100% 是原来的留白；往右调，图标里的图案会变大')
        scale_row.addWidget(self.sl_icon_scale, 1)
        self.lbl_icon_scale = QtWidgets.QLabel('%d%%' % icon_scale)
        self.lbl_icon_scale.setObjectName('statChip')
        self.lbl_icon_scale.setFixedWidth(34)
        scale_row.addWidget(self.lbl_icon_scale)
        v.addLayout(scale_row)
        self.sl_icon_scale.valueChanged.connect(self._on_icon_scale)

        self.btn_resize = QtWidgets.QPushButton('按这个大小重做当前图标')
        self.btn_resize.setObjectName('soft')
        self.btn_resize.setFixedHeight(28)
        self.btn_resize.setToolTip('把选中的这项已经换上的图，按上面的比例重新生成并写回桌面')
        self.btn_resize.clicked.connect(self.on_resize_custom)
        self.btn_resize.setEnabled(False)
        v.addWidget(self.btn_resize)

        v.addSpacing(2)
        # 拖图换图标：什么格式都行，自动转成 ico
        self.upload = UploadBox()
        self.upload.files_dropped.connect(self.on_drop_icon)
        self.upload.clicked.connect(self.on_pick_icon)
        v.addWidget(self.upload)
        v.addStretch(1)
        rp.addWidget(scroll, 1)
        split.addWidget(right_pane)

        # ---- 底部：日志（默认收起）、进度、状态条 ----
        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(92)
        self.log.setVisible(False)
        root.addWidget(self.log)

        self.pb = QtWidgets.QProgressBar()
        self.pb.setRange(0, 100)
        self.pb.setValue(0)
        self.pb.setVisible(False)
        root.addWidget(self.pb)

        sb = QtWidgets.QFrame()
        sb.setObjectName('statusbar')
        sbl = QtWidgets.QHBoxLayout(sb)
        sbl.setContentsMargins(2, 6, 2, 0)
        sbl.setSpacing(10)
        self.lbl_status = QtWidgets.QLabel('准备就绪')
        self.lbl_status.setObjectName('muted')
        self.lbl_status.setWordWrap(False)
        self.lbl_status.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,
                                      QtWidgets.QSizePolicy.Policy.Preferred)
        sbl.addWidget(self.lbl_status, 1)
        self.lbl_stat = QtWidgets.QLabel('')
        self.lbl_stat.setObjectName('statChip')
        sbl.addWidget(self.lbl_stat)
        self.btn_log = QtWidgets.QPushButton('日志')
        self.btn_log.setObjectName('link')
        self.btn_log.setCheckable(True)
        self.btn_log.setFixedWidth(46)
        self.btn_log.toggled.connect(self.log.setVisible)
        sbl.addWidget(self.btn_log)
        root.addWidget(sb)

        # 第二页：鼠标皮肤。第一次点进去才建，省启动时间和内存
        self.cursor_page = None
        self._cursor_host = QtWidgets.QWidget()
        self._cursor_host_lay = QtWidgets.QVBoxLayout(self._cursor_host)
        self._cursor_host_lay.setContentsMargins(0, 0, 0, 0)
        self._cursor_host_lay.setSpacing(0)
        self.tabs.addTab(self._cursor_host, '鼠标皮肤')

        # 第三页：抠图。也是点进去才建，不拖慢启动
        self.cut_page = None
        self._cut_host = QtWidgets.QWidget()
        self._cut_host_lay = QtWidgets.QVBoxLayout(self._cut_host)
        self._cut_host_lay.setContentsMargins(0, 0, 0, 0)
        self._cut_host_lay.setSpacing(0)
        self.tabs.addTab(self._cut_host, '抠图')

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self._update_stat()


    def _ensure_cut_page(self):
        if self.cut_page is None:
            self.cut_page = CutPage(self)
            self._cut_host_lay.addWidget(self.cut_page)
        return self.cut_page

    def _ensure_cursor_page(self):
        if self.cursor_page is None:
            self.cursor_page = CursorPage(self)
            self._cursor_host_lay.addWidget(self.cursor_page)
        return self.cursor_page

    def _on_tab_changed(self, index):
        if self.tabs.widget(index) is self._cursor_host:
            page = self._ensure_cursor_page()
            page.refresh()
        elif self.tabs.widget(index) is self._cut_host:
            page = self._ensure_cut_page()
            page.refresh()

    def _strong(self, text):
        lb = QtWidgets.QLabel(text)
        lb.setObjectName('cardTitle')
        return lb

    def _preview_label(self, checker=False):
        lb = QtWidgets.QLabel()
        lb.setFixedSize(112, 112)
        lb.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        lb.setStyleSheet('background:%s; border:1px solid #2b3343; border-radius:9px;'
                         % ('#232b3a' if checker else '#eff2f7'))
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
        self.tray.setToolTip('图标皮肤 IconSkin v%s' % __version__)
        menu = QtWidgets.QMenu()
        act_show = menu.addAction('显示主界面')
        act_show.triggered.connect(self._show_from_tray)
        menu.addSeparator()
        act_apply = menu.addAction('一键修改（停靠栏 + 桌面）')
        act_apply.triggered.connect(lambda: self._tray_then(self.on_apply))
        act_cursor = menu.addAction('换鼠标皮肤 …')
        act_cursor.triggered.connect(lambda: self._tray_then(self.open_cursors))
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
        except Exception:       # noqa: BLE001
            pass

    def _stop_jobs(self):
        """退出前等后台线程收尾：QThread 还在跑就被销毁，进程会以 0xC0000409 退出"""
        cut = getattr(self, 'cut_page', None)
        if cut is not None:
            cut.stop()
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
        self._trim_memory()         # 收进托盘时把图缓存放掉，常驻占的内存小一截
        if not self._tray_hint_shown:
            self.tray.showMessage(
                '图标皮肤',
                '窗口已收进托盘；右键托盘图标可以应用图标、换鼠标皮肤或退出。',
                QtWidgets.QSystemTrayIcon.MessageIcon.Information, 4000)
            self._tray_hint_shown = True
            self.settings.setValue('ui/tray_hint_shown', True)

    def _trim_memory(self):
        """放掉图标缓存：窗口不看着的时候，没必要把一堆 256×256 的图留在内存里"""
        self._src_cache.clear()
        self._pil_cache.clear()
        self._trimmed = True
        gc.collect()

    def changeEvent(self, event):
        # 最小化也按「没在看」处理
        if (event.type() == QtCore.QEvent.Type.WindowStateChange
                and self.isMinimized() and not self._quitting):
            self._trim_memory()
        super().changeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        # 从托盘 / 最小化回来时缓存已经清空了，重新画一遍格子
        if getattr(self, '_trimmed', False) and self.targets:
            self._trimmed = False
            QtCore.QTimer.singleShot(0, self._refresh_statuses)

    # ---------- 日志 ----------
    def write_log(self, msg):
        self.log.appendPlainText(msg)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
        # 日志收起来了，底部状态条就替它说话：总能看到正在干什么
        if getattr(self, 'lbl_status', None) is not None:
            one = ' '.join(str(msg).split())
            self.lbl_status.setText(one)
            self.lbl_status.setToolTip(one)

    def _start(self, fn, on_done, *args, busy=True):
        job = Job(fn, *args)
        job.log.connect(self.write_log)
        job.done.connect(on_done)
        # 线程真正结束再摘掉，别在 done 里摘：done 是 run() 最后一行，
        # 此时 QThread 还没完全停下，退出时会被销毁在跑线程上（0xC0000409）
        ref = weakref.ref(job)
        job.finished.connect(lambda ref=ref: self._forget_job(ref))
        self.jobs.append(job)
        if busy:
            self.pb.setVisible(True)
            self.pb.setRange(0, 0)          # 忙碌状态
        job.start()
        return job

    def _forget_job(self, ref):
        job = ref()
        if job is not None and job in self.jobs:
            self.jobs.remove(job)

    def _end_busy(self):
        self.pb.setRange(0, 100)
        self.pb.setValue(0)
        self.pb.setVisible(False)

    # ---------- 启动加载卡片 ----------
    def _boot_step(self, pct, text=None):
        sp = getattr(self, 'boot', None)
        if sp is not None and not self._boot_over:
            self._boot_soft = max(self._boot_soft, float(pct))
            sp.set_progress(pct, text)

    def _boot_creep(self):
        """没有新里程碑时，进度条自己往前挪，看起来一直在干活"""
        if self._boot_over or self.boot is None:
            self._boot_timer.stop()
            return
        if self._boot_soft < 0.94:
            self._boot_soft = min(0.94, self._boot_soft + 0.008)
            self.boot.set_progress(self._boot_soft)

    def _boot_done(self):
        if self._boot_over:
            return
        self._boot_over = True
        self._boot_timer.stop()
        sp = getattr(self, 'boot', None)
        if sp is not None:
            sp.set_progress(1.0, '准备就绪')
            sp.finish()
        reveal = getattr(self, 'reveal', None)
        if reveal is not None:
            reveal()

    # ---------- 扫描 ----------
    def scan_targets(self):
        if getattr(self, '_scanning', False):
            return
        self._scanning = True
        self.write_log('正在扫描停靠栏、桌面快捷方式和系统图标 …')
        if self.boot is not None:
            self._boot_timer.start()
        self._boot_step(0.08, '正在读取停靠栏与桌面快捷方式 …')

        def work(log=None):
            # 系统图标放最前面：这几项数量固定，排在顶上才好找
            self.boot_prog.emit(0.18, '正在读取系统图标 …')
            targets = T.load_system_targets()
            self.boot_prog.emit(0.34, '正在读取停靠栏 …')
            targets += T.load_dock_targets()
            self.boot_prog.emit(0.5, '正在读取桌面快捷方式 …')
            targets += T.load_desktop_targets()
            self.boot_prog.emit(0.68, '正在对接快捷方式 …')
            # 公共桌面的快捷方式普通权限改不动，先在这里探一遍：
            # 以前放在界面线程里，二十来个文件加上解析目标程序，界面要僵十几秒
            writable = {}
            for t in targets:
                if t.kind == 'desktop':
                    f = t.extra.get('file', '')
                    writable[t.key] = T.lnk_writable(f) if f else True
            groups = T.link_groups(targets)      # 停靠栏 ↔ 桌面：按真实程序路径对接
            self.boot_prog.emit(0.86, '正在排列图标墙 …')
            return targets, writable, groups

        self._start(work, self._after_scan)

    def _after_scan(self, result):
        self._scanning = False
        self._end_busy()
        self._boot_step(0.9, '正在排列图标墙 …')
        targets, writable, groups = result if result else ([], {}, {})
        self.targets = targets
        self._src_cache.clear()     # 重新扫描后程序路径可能变了
        self._pil_cache.clear()
        for t in self.targets:
            if t.kind == 'desktop':
                t.writable = writable.get(t.key, True)
        self.link_groups = groups
        self.grid.blockSignals(True)
        self.grid.clear()
        paired_groups = {k for k, v in self.link_groups.items() if len(v) > 1}
        # 同一程序在停靠栏和桌面各有一个入口时，图标墙里只占一格（否则 QQ、微信会各出现两次），
        # 应用时仍然两个入口一起写，见 _members
        rows = self._rows_for_display()
        # 停靠栏的「回收站」和桌面的「回收站系统图标」是两回事，同名就补个位置后缀
        counts = {}
        for t, _p in rows:
            counts[t.label] = counts.get(t.label, 0) + 1
        for t, partners in rows:
            label = t.label
            if counts.get(label, 0) > 1:
                if t.extra.get('system'):
                    label = '%s（停靠栏）' % label
                elif t.kind == 'system':
                    label = '%s（桌面）' % label
            item = self.grid.add_target(self._short_label(label), t.key)
            item.setData(QtCore.Qt.ItemDataRole.UserRole + 1, self._kind_text(t, partners))
        self.grid.blockSignals(False)
        self.write_log('扫描完成：%d 个目标' % len(self.targets))
        self._boot_step(0.8, '正在读取每格的图标 …')
        self._refresh_statuses()
        self._log_data_dir()
        if paired_groups:
            self.write_log('已自动对接 %d 组软件路径与快捷方式（同组共用一张图标）'
                           % len(paired_groups))
        if getattr(self, 'cut_page', None) is not None:
            self.cut_page.refresh()
        # 桌面快捷方式的图标值一次批量读回来，后面所有地方都只用缓存
        QtCore.QTimer.singleShot(800, self._sync_lnk_icons)

    # ---------- 换过几项 ----------
    def _custom_count(self):
        return sum(1 for t in self.targets if packs.custom_icon(t))

    def _update_stat(self):
        n = self._custom_count()
        total = len(self.targets)
        if not total:
            self.lbl_stat.setText('正在扫描 …')
        elif n:
            self.lbl_stat.setText('已换 %d 项 · %d 个程序' % (n, total))
        else:
            self.lbl_stat.setText('还没换过 · %d 个程序' % total)
        # 一项都没换过时，「一键修改 / 还原」点了也只能弹个提示，不如先灰着
        has = bool(n)
        for btn, tip in ((getattr(self, 'btn_apply', None),
                          '先给一个图标拖张图，换好后再点这里写进系统'),
                         (getattr(self, 'btn_revert', None),
                          '还没有换过的图标可以还原')):
            if btn is not None:
                btn.setEnabled(has)
                btn.setToolTip('' if has else tip)

    def _log_data_dir(self):
        """数据放哪了：程序目录写不进去时才提示（不然用户找不到 custom / backups）"""
        if os.environ.get('ICONSKIN_HOME'):
            return      # 自己指定的目录，不用解释
        root = packs.data_root()
        if getattr(sys, 'frozen', False):
            prog = os.path.dirname(sys.executable)
        else:
            prog = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if os.path.normcase(root) != os.path.normcase(prog):
            self.write_log('程序目录不可写，自换的图标和备份放在 %s' % root)

    def _kind_text(self, t, partners):
        """这一项从哪来：停靠栏 / 桌面 / 系统图标"""
        if t.kind == 'system':
            kind_text = '系统图标'
        elif len(partners) > 1:
            kinds = {p.kind for p in partners}
            kind_text = ('停靠栏+桌面' if kinds == {'dock', 'desktop'}
                         else ('停靠栏' if 'dock' in kinds else '桌面'))
        else:
            kind_text = '停靠栏' if t.kind == 'dock' else '桌面'
        if t.extra.get('system'):
            kind_text = '系统项'
        return kind_text

    def _status_of(self, t, ico):
        """(状态文字, 颜色)"""
        if ico and self._in_system(t, ico):
            return '已写入', '#5ad19a'
        if ico:
            return '已生成', '#8ba0c8'
        return '未生成', '#6b7288'

    def _short_label(self, label):
        """格子下面那行字：去掉「- 快捷方式 / .exe」，太长的截一下，完整名字放 tooltip"""
        s = label
        for tail in (' - 快捷方式', '- 快捷方式', ' 快捷方式', '.exe', '.lnk'):
            if s.lower().endswith(tail.lower()):
                s = s[:len(s) - len(tail)]
        s = s.strip()
        if len(s) > 18:
            s = s[:17] + '…'
        return s or label

    def _pick_icon_file(self, t):
        """这一项自己换过的那张 ico（没有就空）"""
        if t.kind == 'system':
            return T.system_icon_path(t)
        return packs.custom_icon(t)

    def _badge(self, pixmap, color):
        """图标右下角点个小圆点：绿＝系统里已经生效，蓝灰＝只是存好了，暗＝还没有"""
        if pixmap.isNull():
            return QtGui.QIcon()
        pm = pixmap.copy()
        d = max(8, pm.width() // 4)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        p.setPen(QtGui.QPen(QtGui.QColor('#151a23'), 2))
        p.setBrush(QtGui.QBrush(QtGui.QColor(color)))
        p.drawEllipse(pm.width() - d - 1, pm.height() - d - 1, d, d)
        p.end()
        return QtGui.QIcon(pm)

    def _live_tile_image(self, t):
        """这一格现在在系统里真正显示的那张图（PIL，读不到给 None）

        这个函数会在后台线程里跑，只管算图，不碰任何 Qt 对象
        """
        try:
            live = self._live_icon_string(t) or ''
        except Exception:       # noqa: BLE001
            return None
        if not live:
            return None
        key = (t.key, live)
        hit = self._pil_cache.get(key)
        if hit is not None:
            return hit
        img, _note = self._load_icon_string(live, t)
        if img is None:
            return None
        pic = img.convert('RGBA').resize((46, 46), Image.LANCZOS)
        self._pil_cache[key] = pic
        return pic

    def _tile_image(self, t):
        """格子上那张图（PIL）：系统现在用的 → 自己换过这张 → 程序自带 → None（画空板）"""
        pic = self._live_tile_image(t)
        if pic is None:
            ico = self._pick_icon_file(t)
            if ico and os.path.exists(ico):
                try:
                    with Image.open(ico) as im:
                        im.load()
                        pic = im.convert('RGBA').resize((46, 46), Image.LANCZOS)
                except OSError:
                    pic = None
        if pic is None:
            src = T.icon_source(t.path) if t.path else ''
            if src and os.path.exists(src):
                img, _how = self._load_icon_string(src + ',0', t)
                if img is not None:
                    pic = img.convert('RGBA').resize((46, 46), Image.LANCZOS)
        if pic is None and t.path and os.path.exists(t.path):
            nm, _e = core.shell_icon_image(t.path)
            if nm is not None:
                pic = nm.convert('RGBA').resize((46, 46), Image.LANCZOS)
        return pic

    def _blank_tile_pixmap(self):
        """包里没有、程序也拿不到图标：画个空板，别让这一格看着像没加载完"""
        pm = QtGui.QPixmap(46, 46)
        pm.fill(QtCore.Qt.GlobalColor.transparent)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QBrush(QtGui.QColor('#242d38')))
        p.drawRoundedRect(1, 1, 44, 44, 10, 10)
        p.end()
        return pm

    def _icon_from_pil(self, pic, color):
        """后台算好的 PIL 图 → 带状态小圆点的 QIcon（这一步必须在界面线程做）"""
        pm = QtGui.QPixmap()
        if pic is not None:
            data = pic.convert('RGBA').tobytes('raw', 'RGBA')
            qimg = QtGui.QImage(data, pic.width, pic.height, pic.width * 4,
                                QtGui.QImage.Format.Format_RGBA8888).copy()
            pm = QtGui.QPixmap.fromImage(qimg)
        if pm.isNull():
            pm = self._blank_tile_pixmap()
        return self._badge(pm, color)

    def _tile_tip(self, t, kind_text, status, reason, live=''):
        path, _idx = self._split_icon(live)
        cur = '现在在用的：%s\n' % os.path.basename(path) if path else ''
        return ('%s\n来源：%s\n图标名：%s\n%s状态：%s\n\n%s'
                % (t.label, kind_text or self._kind_text(t, self._members(t)),
                   t.icon_name, cur, status, reason))

    def _collect_tiles(self, rows):
        """后台线程：把每一格的图、状态、提示都算好，界面只负责贴上去"""
        out = []
        for key, kind_text in rows:
            t = self._target_of_key(key)
            if not t:
                continue
            ico = self._pick_icon_file(t)
            text, color = self._status_of(t, ico)
            pic = self._tile_image(t)
            try:
                live = self._live_icon_string(t) or ''
            except Exception:       # noqa: BLE001
                live = ''
            out.append((key, text, color, pic,
                        self._tile_tip(t, kind_text, text,
                                       self._status_reason(t, ico), live)))
        return out

    def _refresh_statuses(self):
        """图标墙刷新放到后台算：二十来格要读图标、解 PE 资源，以前全压界面线程，一刷就假死"""
        rows = []
        for i in range(self.grid.count()):
            item = self.grid.item(i)
            rows.append((item.data(QtCore.Qt.ItemDataRole.UserRole),
                         item.data(QtCore.Qt.ItemDataRole.UserRole + 1)))
        if not rows:
            self._boot_done()
            return
        self._snap_seq = getattr(self, '_snap_seq', 0) + 1
        seq = self._snap_seq

        def work(log=None):
            return self._collect_tiles(rows)

        def done(result):
            # 期间又刷过一次，这次的结果已经过期，直接丢掉
            if result is None or seq != getattr(self, '_snap_seq', seq):
                return
            by_key = {}
            for i in range(self.grid.count()):
                it = self.grid.item(i)
                by_key[it.data(QtCore.Qt.ItemDataRole.UserRole)] = it
            for key, text, color, pic, tip in result:
                item = by_key.get(key)
                if item is None:
                    continue
                item.setData(QtCore.Qt.ItemDataRole.UserRole + 2, text)
                item.setIcon(self._icon_from_pil(pic, color))
                item.setToolTip(tip)
            self._update_stat()
            # 刚应用/重新扫描完，系统里的图标值可能变了，顺手把预览也刷一遍
            if self.grid.count() and self.selected_targets():
                self.on_preview()
            self._boot_done()

        self._start(work, done, busy=False)

    def _sync_lnk_icons(self):
        """后台批量读桌面快捷方式的图标值：一次 PowerShell 读全，别让界面自己开机子"""
        if getattr(self, '_lnk_syncing', False) or not self.isVisible():
            return
        files = []
        for t in self.targets:
            if t.kind != 'desktop':
                continue
            f = t.extra.get('file') or ''
            if f.lower().endswith('.lnk') and os.path.exists(f):
                files.append(f)
        if not files:
            return
        self._lnk_syncing = True

        def work(log=None):
            return T.read_lnk_icons(files)

        def done(res):
            self._lnk_syncing = False
            if not res:
                return
            changed = False
            for f, icon in res.items():
                try:
                    mtime = os.path.getmtime(f)
                except OSError:
                    mtime = 0
                old = self._lnk_cache.get(f)
                if old is None or old[0] != mtime or old[1] != icon:
                    changed = True
                self._lnk_cache[f] = (mtime, icon)
            for t in self.targets:
                f = t.extra.get('file') or ''
                if f in res:
                    t.extra['current'] = res[f]
            if changed:
                sel = self.selected_targets()
                if len(sel) == 1 and self._live_icon_string(sel[0]) != self._pv_key:
                    self.on_preview()

        self._start(work, done, busy=False)

    def _in_system(self, t, ico):
        """系统里现在是不是就是这张图（重启程序后也能认出来，不只靠刚应用的标记）"""
        if getattr(t, 'applied', False):
            return True
        cur = (t.extra.get('current') or '').strip()
        if not cur or not ico:
            return False
        base = os.path.normcase(cur.split(',')[0])
        return base == os.path.normcase(ico)

    def _status_reason(self, t, ico):
        """鼠标停在「状态」上看：为什么是这个状态"""
        base = ''
        builtin = bool(ico) and 'sysicons' in os.path.normcase(ico)
        if ico and self._in_system(t, ico):
            base = ('已经写进系统了\n图标文件：%s\n停靠栏要 Nexus 重启后才刷新；'
                    '桌面按 F5 或重启资源管理器就变' % os.path.basename(ico))
        elif ico and builtin:
            if t.kind == 'system':
                base = ('系统图标用程序自带这一套（五项同一画法）\n'
                        '文件：%s\n'
                        '想换：点这一格拖张图进来' % os.path.basename(ico))
        elif ico:
            base = ('图已经存好，还没写进系统\n图标文件：%s\n'
                    '点「一键修改」才会真正生效' % os.path.basename(ico))
        else:
            base = '这一项还是程序自带图标\n把图拖进右栏的虚线框，或右键这一格「选本机图片或 ico…」'
        if getattr(t, 'writable', True) is False:
            base += ('\n注意：这条快捷方式在公共桌面，普通权限改不动，'
                     '应用失败时可以点提示里的「以管理员身份重启」')
        return base

    def _rows_for_display(self):
        """(代表项, 同程序的全部入口)。系统项各占一行，程序类按 exe 归组"""
        out, used = [], set()
        groups = self.link_groups or T.link_groups(self.targets)
        for t in self.targets:
            if t.key in used:
                continue
            if t.kind == 'system' or t.extra.get('system'):
                out.append((t, [t]))
                used.add(t.key)
                continue
            partners = [m for m in (groups.get(T.exe_key(t)) or []) if m.kind != 'system']
            partners = partners or [t]
            for m in partners:
                used.add(m.key)
            primary = next((m for m in partners if m.kind == 'dock'), partners[0])
            out.append((primary, partners))
        return out

    def _members(self, t):
        """这一行背后要一起改的入口：同一程序在停靠栏 / 桌面的全部入口"""
        if t is None or t.kind == 'system' or t.extra.get('system'):
            return [t] if t else []
        groups = self.link_groups or T.link_groups(self.targets)
        return [m for m in (groups.get(T.exe_key(t)) or []) if m.kind != 'system'] or [t]

    def _target_of_key(self, key):
        if not key:
            return None
        return next((t for t in self.targets if t.key == key), None)

    def _target_of_item(self, item):
        return self._target_of_key(item.data(QtCore.Qt.ItemDataRole.UserRole)) if item else None

    def selected_targets(self):
        return [t for t in (self._target_of_item(i) for i in self.grid.selectedItems()) if t]

    def _on_icon_scale(self, value):
        self.lbl_icon_scale.setText('%d%%' % value)
        self.settings.setValue('ui/icon_scale', int(value))

    def _custom_png_path(self, t):
        return os.path.splitext(packs.custom_icon_path(t))[0] + '.png'

    def _sync_resize_button(self, t=None):
        if not hasattr(self, 'btn_resize'):
            return
        if t is None:
            self.btn_resize.setEnabled(False)
            return
        png = self._custom_png_path(t)
        ico = packs.custom_icon(t)
        self.btn_resize.setEnabled(bool(ico and os.path.exists(ico))
                                    or os.path.exists(png))

    def _apply_filter(self, text):
        text = text.strip().lower()
        for i in range(self.grid.count()):
            item = self.grid.item(i)
            item.setHidden(bool(text) and text not in item.text().lower())

    # ---------- 参数与预览 ----------
    def current_params(self):
        return core.Params('logo', None, 22)

    def _on_select(self):
        # 选中就立刻重画：以前这里挂 150ms 的延时定时器，
        # 手快点两行或随手截屏时，右栏还停在上一条的图上，看着就是「预览错了」
        self.on_preview()

    def on_preview(self):
        self._preview_now()

    def _preview_now(self):
        sel = self.selected_targets()
        if not sel:
            self.lbl_sel.setText('还没有选中图标')
            self.lbl_state.setText('未选中')
            self.lbl_state.setStyleSheet('')
            self.lbl_note.setText('在左边点一格，就能给它换图')
            self._pv_key = None
            self._set_preview(Image.new('RGBA', (256, 256), (0, 0, 0, 0)))
            self._sync_resize_button(None)
            return
        t = sel[0]
        self.lbl_sel.setText(t.label)
        self._sync_resize_button(t)
        st, color = self._status_of(t, self._pick_icon_file(t))
        self.lbl_state.setText(st)
        self.lbl_state.setStyleSheet(
            'color:%s; background:#1a212b; border:1px solid #2b3644; border-radius:9px;'
            ' padding:2px 8px; font-size:10.5px;' % color)
        icon = self._live_icon_string(t)
        self._pv_key = icon
        # 快捷方式只写了「,0」（有序号没路径）时也算没图标：以前把 ',0' 当有值，
        # 于是不走兜底、直接报「读不到这张图标」，其实它用的是目标程序自带的图标
        path_only = self._split_icon(icon)[0].strip()
        has_path = bool(path_only)
        img, note = self._load_icon_string(icon, t)
        more = '' if len(sel) == 1 else '（选了 %d 项，先看第一项）' % len(sel)
        # 「你换过的图」和「系统现在用的」不是一回事：这张说明写清楚，别让人以为换完没生效
        own = packs.custom_icon(t)
        hint = ''
        if own and not self._in_system(t, own):
            hint = '\n你换的那张还在 custom\\%s，系统里没写进去 → 点「一键修改」' % os.path.basename(own)
        if img is None and not has_path:
            img = self._fallback_icon(t, note)
            if img is not None:
                self._set_preview(img)
                self.lbl_note.setText(self.lbl_note.text() + hint)
                return
        if img is None and has_path and not os.path.exists(path_only):
            # 指向的文件已经没了（多半是以前图标包留下的路径）：桌面就是空的，这里退回程序自带图标
            img = self._fallback_icon(t, note)
            self._set_preview(img or Image.new('RGBA', (256, 256), (0, 0, 0, 0)))
            self.lbl_note.setText(
                '「%s」桌面上那条快捷方式指向的图标文件没了（%s）\n'
                '所以桌面是空的，这里先显示程序自带图标%s'
                % (t.label, os.path.basename(path_only), hint))
            return
        if img is None:
            self._set_preview(Image.new('RGBA', (256, 256), (0, 0, 0, 0)))
            if t.extra.get('system') and not has_path:
                self.lbl_note.setText('「%s」是 Nexus 自己画的，没有图标文件可读%s'
                                      % (t.icon_name, more))
            elif t.kind == 'system' and not has_path:
                self.lbl_note.setText('「%s」现在用的是系统默认图标，没有可读的图标文件%s'
                                      % (t.icon_name, more))
            else:
                self.lbl_note.setText('「%s」读不到这张图标 ｜ %s%s'
                                      % (t.label, note or '文件不在了', more))
            return
        self._set_preview(img)
        self.lbl_note.setText('「%s」现在生效的图标 ｜ %s%s%s' % (t.label, note, more, hint))

    def _fallback_icon(self, t, note=''):
        """注册表/快捷方式里没有图标值（也就是没套自定义图标）时，
        显示它此刻本来用的那张：系统项问 Shell 要 Windows 默认图标，
        程序项从它自己的 exe / 快捷方式目标里取"""
        if t.kind == 'system':
            img, err = core.shell_icon_image(T.system_shell_path(t))
            if img is not None:
                self.lbl_note.setText('「%s」现在用系统默认图标'
                                      % t.icon_name)
            return img
        src = T.icon_source(t.path) if t.path else ''
        if src and os.path.exists(src):
            img, how = self._load_icon_string(src + ',0', t)
            if img is not None:
                self.lbl_note.setText('「%s」系统里还是它自带的图标（%s）'
                                      % (t.label, how))
            return img
        if t.path and os.path.exists(t.path):
            img, _err = core.shell_icon_image(t.path)
            if img is not None:
                self.lbl_note.setText('「%s」显示的是它本来那张图标' % t.label)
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
        """快捷方式当前写的 IconLocation；只用缓存

        以前这里每次都去起一个 PowerShell 读回来，而它被 1.5 秒的定时器和整墙刷新调用，
        于是一边读一边卡。现在值由 _sync_lnk_icons 在后台批量取，这里纯查表
        """
        f = t.extra.get('file') or ''
        if not f or not os.path.exists(f):
            return t.extra.get('current') or ''
        hit = self._lnk_cache.get(f)
        if hit:
            return hit[1]
        return t.extra.get('current') or ''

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
        if path.lower().endswith('.lnk'):
            # 停靠栏项有时把「快捷方式路径,0」整条记下来（比如 D:\ps\图标皮肤.lnk,0），
            # 快捷方式不是 PE，直接读 exe 头当然读不出来，先解析成它指向的目标
            real = ''
            try:
                real = T.icon_source(path)
            except Exception:       # noqa: BLE001
                real = ''
            if real and os.path.exists(real):
                path = real
            else:
                img2, _h = core.shell_icon_image(path)
                if img2 is not None:
                    return img2, os.path.basename(path)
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
        if not self._custom_count():
            QtWidgets.QMessageBox.information(
                self, '还没换过图标',
                '先在左边点一格，把图拖进右边的虚线框（或右键那一格「选本机图片或 ico…」），'
                '换好以后点「一键修改」，换过的那几项一次写进停靠栏、桌面和系统图标。')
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
        plan = A.plan_apply(self.targets, only)
        if plan['total'] == 0 and not plan['blocked']:
            QtWidgets.QMessageBox.information(
                self, '没有可写的项',
                '选中的这几项都还没换过图标。\n先点一格，把图拖进右边的虚线框，再点「一键修改」。')
            return

        # 一键修改：不再弹确认框。停靠栏真要写、而且 Nexus 正在跑，就顺带重启它刷新图标
        # 探活要起 PowerShell，放到后台线程里做，点按钮时窗口不跟着卡
        dock_planned = bool(plan['dock'])
        self.write_log('一键修改：%s；停靠栏 %d 项、快捷方式 %d 个、系统图标 %d 项'
                       % (scope, len(plan['dock']), len(plan['lnk']), len(plan.get('sys') or [])))

        def work(log=None):
            restart = dock_planned and T.nexus_alive()
            if restart:
                log('Nexus 正在运行，改完自动关掉再拉起')
            return A.apply_custom(self.targets, only, log=log, restart=restart)

        def done(res):
            self._end_busy()
            if res:
                self.write_log('应用完成：停靠栏 %d 项、快捷方式 %d 个、系统图标 %d 项'
                               % (res['dock'], res['lnk'], res.get('sys', 0)))
                if res['dock'] + res['lnk'] + res.get('sys', 0) == 0:
                    self.write_log('没有写出任何图标：先看下「状态」列是不是都写着未生成')
                if res['missing']:
                    self.write_log('这几项还没换过图标，跳过了：%s'
                                   % '、'.join(res['missing'][:10]))
                if res.get('unverified'):
                    self.write_log('[警告] 这几项注册表回读不一致：%s'
                                   % '、'.join(res['unverified'][:10]))
                if res.get('lnk_denied'):
                    self.write_log('[未写成] 这 %d 个公共桌面快捷方式没拿到管理员权限：%s'
                                   % (res['lnk_denied'],
                                      '、'.join(res.get('lnk_denied_labels') or [])))
                    QtWidgets.QMessageBox.warning(
                        self, '公共桌面这几项没改成',
                        '有 %d 个桌面快捷方式写在公共桌面上（C:\\Users\\Public\\Desktop），\n'
                        '必须用管理员权限才写得进去，这次提权没通过。\n\n'
                        '再点一次「一键修改」，在弹出的 UAC 框里点「是」就行；\n'
                        '或者右键本程序「以管理员身份运行」后再应用。'
                        % res['lnk_denied'])
            self._refresh_statuses()

        self._start(work, done)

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
            self._refresh_statuses()

        self._start(work, done)

    # ---------- 白图标修复 ----------
    def on_relaunch_admin(self):
        if T.relaunch_as_admin():
            self.write_log('已请求管理员权限：本窗口马上关掉，新开的窗口里换图就不用再点 UAC 了')
            QtCore.QTimer.singleShot(1500, QtWidgets.QApplication.quit)
        else:
            self.write_log('没拿到管理员权限（UAC 点了否，或系统不允许），这次只能改当前用户能写的东西')

    def on_fix_icons(self):
        if not self.targets:
            QtWidgets.QMessageBox.information(self, '提示', '先点「重新扫描」读一遍目标')
            return
        ok = QtWidgets.QMessageBox.question(
            self, '一键修复白图标',
            '会做三件事：\n'
            '1. 把指向丢失文件 / 序号越界的图标设置改正（这一项你自己换过图就用那张，'
            '没有就恢复程序自带图标）；\n'
            '2. 清掉系统的图标缓存并通知桌面刷新；\n'
            '3. 缓存被占用时会重启一次资源管理器（任务栏会闪一下）。\n\n'
            '开始修复？')
        if ok != QtWidgets.QMessageBox.StandardButton.Yes:
            return


        def work(log=None):
            res = fixup.repair(self.targets, log=log)
            return res

        def done(res):
            self._end_busy()
            if res.get('unresolved'):
                self.write_log('还有 %d 项修不了，请看上面日志：' % len(res['unresolved']))
            self._refresh_statuses()

        self._start(work, done)

    # ---------- 拖图换图标（右侧预览框） ----------
    def on_drop_icon(self, paths):
        sel = self.selected_targets()
        if len(sel) != 1:
            self.write_log('先在左边点一个图标，再拖图进来')
            return
        if len(paths) > 1:
            self.write_log('一次只换一项，多个文件里只用了 %s' % os.path.basename(paths[0]))
        self._apply_image_to(sel[0], paths[0])

    def on_pick_icon(self):
        sel = self.selected_targets()
        if len(sel) != 1:
            QtWidgets.QMessageBox.information(self, '提示', '先在左边点一个图标')
            return
        t = sel[0]
        path, _f = QtWidgets.QFileDialog.getOpenFileName(
            self, '选一张图当「%s」的图标（不用转 ico）' % t.label, '',
            '图片 (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.gif *.tif *.tiff *.ico);;'
            '所有文件 (*.*)')
        if path:
            self._apply_image_to(t, path)

    # ---------- 单项更换图标（右键菜单） ----------
    def _grid_menu(self, pos):
        t = self._target_of_key(self.grid.key_at(pos))
        if t is None:
            return
        self.grid.setCurrentItem(self.grid.itemAt(pos))
        self._change_menu(t)

    def _change_menu(self, t):
        menu = QtWidgets.QMenu(self)
        a_file = menu.addAction('选本机图片或 ico…')
        menu.addSeparator()
        a_orig = menu.addAction('换回程序自带图标')
        got = menu.exec(QtGui.QCursor.pos())
        if got is a_file:
            self._change_from_file(t)
        elif got is a_orig:
            self._restore_original(t)

    def _change_from_file(self, t):
        path, _f = QtWidgets.QFileDialog.getOpenFileName(
            self, '给「%s」换图标（图片直接选，不用转 ico）' % t.label, '',
            '图片 (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.gif *.tif *.tiff *.ico);;'
            '所有文件 (*.*)')
        if not path:
            return
        self._apply_image_to(t, path)

    def _apply_image_to(self, t, path, keep=False):
        # 先确认这是张能读的图：选错文件时给句人话，别让后台线程抛出「读不出这张图」
        if not packs.can_open_image(path):
            QtWidgets.QMessageBox.warning(
                self, '这张图打不开',
                '「%s」读不出来，可能不是图片，或者文件损坏了。\n'
                '换一张 png / jpg / webp 再试。' % os.path.basename(path))
            return
        # 抠图页已经手工抠好了，写回时不要再套一遍「白底 / 底板」自动抠
        params = core.Params('keep', None, 22) if keep else self.current_params()
        scale = self.sl_icon_scale.value() / 100.0
        # 一格背后常常是「停靠栏 + 桌面」两个入口：换图必须两个一起写，
        # 只写选中的那一个，桌面上就会一直是旧图标
        members = self._members(t) or [t]
        keys = {m.key for m in members}

        def work(log=None):
            base, note = image_to_icon(path, params)
            if base is None:
                raise RuntimeError('读不出这张图：%s' % path)
            stem = packs.custom_icon_stem(t)
            ico = os.path.join(packs.custom_dir(), stem + '.ico')
            # png 留的是 100% 底图，后面调大小都从它重算，不会越调越小
            core.save_icon(base, packs.custom_dir(), stem)
            if abs(scale - 1.0) > 0.001:
                core.save_ico(core.scale_icon(base, scale), ico)
            log('[更改] %s ← %s ｜ %s' % (t.label, os.path.basename(path), note))
            return A.apply_custom(members, only_keys=keys, log=log)

        self.write_log('正在把 %s 转成图标并应用 …' % os.path.basename(path))
        self._start(work, lambda res, t=t: self._finish_custom(
            t, res, '的图标已换成 %s（已转成多尺寸 ico 并写入）' % os.path.basename(path)))

    def _finish_custom(self, t, res, success):
        """换图 / 调大小共用的收尾：写日志、提示权限、刷新预览"""
        self._end_busy()
        res = res or {}
        denied = int(res.get('lnk_denied') or 0)
        wrote = int(res.get('applied') or 0)
        if wrote:
            self.write_log('「%s」写好了：停靠栏 %d 处、桌面快捷方式 %d 个、系统图标 %d 项'
                           % (t.label, res.get('dock', 0), res.get('lnk', 0),
                              res.get('sys', 0)))
        if denied:
            self.write_log('「%s」已经存成图标，但这条快捷方式在公共桌面（%s），'
                           '没拿到管理员权限，桌面上还是旧图标'
                           % (t.label, t.extra.get('file', '')))
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle('这项还没改到桌面上')
            box.setText(
                '「%s」的快捷方式在 C:\\Users\\Public\\Desktop，普通权限写不进去。\n\n'
                '点「以管理员身份重启」，在新窗口里再操作一次就写进去了；\n'
                '或者这次 UAC 弹出来点「是」。' % t.label)
            box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Yes
                                   | QtWidgets.QMessageBox.StandardButton.No)
            box.button(QtWidgets.QMessageBox.StandardButton.Yes).setText('以管理员身份重启')
            box.button(QtWidgets.QMessageBox.StandardButton.No).setText('先算了')
            if box.exec() == QtWidgets.QMessageBox.StandardButton.Yes:
                self.on_relaunch_admin()
        else:
            self.write_log('「%s」%s' % (t.label, success))
        self._refresh_statuses()
        self.on_preview()

    def on_resize_custom(self):
        """把选中的、已经换过的那张图按滑杆比例重做；png 底图留着不动"""
        sel = self.selected_targets()
        if not sel:
            return
        t = sel[0]
        ico = packs.custom_icon_path(t)
        png = self._custom_png_path(t)
        if not os.path.exists(ico) and not os.path.exists(png):
            self.write_log('「%s」还没有换过图，先拖一张图进去再调大小' % t.label)
            return
        scale = self.sl_icon_scale.value() / 100.0
        pct = self.sl_icon_scale.value()
        members = self._members(t) or [t]
        keys = {m.key for m in members}

        def work(log=None):
            src = png if os.path.exists(png) else ico
            with Image.open(src) as im:
                im.load()
                base = im.convert('RGBA')
            if not os.path.exists(png):
                base.save(png, 'PNG')
            core.save_ico(core.scale_icon(base, scale), ico)
            log('[大小] %s → %d%%' % (t.label, pct))
            return A.apply_custom(members, only_keys=keys, log=log)

        self.write_log('正在按 %d%% 重做「%s」的图标 …' % (pct, t.label))
        self._start(work, lambda res, t=t: self._finish_custom(
            t, res, '的图标大小已按 %d%% 重做并写回' % pct))

    def _on_tile_double(self, item):
        """双击一格：不用先去右边，直接弹选图框换这一格"""
        self.grid.clearSelection()
        item.setSelected(True)
        self.grid.setCurrentItem(item)
        self.on_pick_icon()

    def on_drop_files(self, key, paths):
        t = self._target_of_key(key)
        if t is None:
            return
        if len(paths) > 1:
            self.write_log('一次只换一项，多个文件里只用了 %s' % os.path.basename(paths[0]))
        self._apply_image_to(t, paths[0])

    def _restore_original(self, t):
        members = self._members(t)

        def work(log=None):
            has_dock = any(m.kind == 'dock' for m in members)
            exe = T.nexus_path() if has_dock else ''
            if has_dock:
                log('正在关闭 Nexus 以便改回原图标 …')
                T.run_ps('Stop-Process -Name Nexus -Force -ErrorAction SilentlyContinue')
                time.sleep(2)
            for m in members:
                A.revert_one(m, log=log)
            if has_dock:
                T.restart_nexus(exe)
            T.refresh_icon_cache()
            return True

        def done(_res):
            self._end_busy()
            self.write_log('「%s」已换回程序自带图标' % t.label)
            self._refresh_statuses()

        self._start(work, done)

    # ---------- 页签 ----------
    def open_cursors(self):
        self._ensure_cursor_page()
        self.tabs.setCurrentWidget(self._cursor_host)
        self.cursor_page.refresh()
        self.showNormal()
        self.raise_()
        self.activateWindow()


def main():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setStyleSheet(QSS)
    font = QtGui.QFont('Microsoft YaHei UI', 9)
    app.setFont(font)
    packs.custom_dir()
    win = MainWindow()
    win.show()
    app.exec()
