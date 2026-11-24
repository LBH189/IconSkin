# -*- coding: utf-8 -*-
"""图标皮肤 IconSkin —— 图形界面（Qt 版）。

把软件图标抠成透明底，生成图标包，并一键替换到 Nexus 停靠栏和桌面快捷方式。
"""
from . import __version__
import gc
import os
import sys
import time
from collections import OrderedDict

from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets

from . import apply as A
from . import core
from . import fixup
from . import libs
from . import packs
from . import targets as T
from .jobs import Job
from .cursorpage import CursorPage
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
    def __init__(self):
        super().__init__()
        self.setWindowTitle('图标皮肤 IconSkin v%s' % __version__)
        self.resize(1000, 640)
        self.setMinimumSize(900, 560)
        icon = packs.asset_path('app.ico')
        if os.path.exists(icon):
            self.setWindowIcon(QtGui.QIcon(icon))

        self.targets = []
        self.pack_list = []
        self.jobs = []
        self.link_groups = {}
        # 参数一动就重画预览：稍微延时合并连续拖动
        self._pv_timer = QtCore.QTimer(self)
        self._pv_timer.setSingleShot(True)
        self._pv_timer.timeout.connect(self._preview_now)
        self._src_cache = _LimCache(64)   # 目标 key -> (原图, 说明)，避免每拖一格都去读 exe
        self._pil_cache = _LimCache(256)  # (key, 图标值) -> 42×42 的 PIL 图，后台算、界面贴
        self._trimmed = False
        self._pv_key = None         # 上一次画出来的图标值，用来判断系统里有没有变
        self._lib_autofill_done = False   # 本次运行是否已按本机程序补过图标包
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

        # 界面状态记忆：窗口位置、上次用的图标包、关闭窗口时是收托盘还是退出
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
        outer.setContentsMargins(8, 6, 8, 6)
        outer.setSpacing(5)

        self.tabs = QtWidgets.QTabWidget()
        outer.addWidget(self.tabs)

        page = QtWidgets.QWidget()
        root = QtWidgets.QVBoxLayout(page)
        root.setContentsMargins(5, 3, 5, 0)
        root.setSpacing(6)
        self.tabs.addTab(page, '图标')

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
        self.btn_revert.setMinimumHeight(26)
        self.btn_revert.clicked.connect(self.on_revert)
        head.addWidget(self.btn_revert)
        self.btn_apply = QtWidgets.QPushButton('一键修改')
        self.btn_apply.setObjectName('primary')
        self.btn_apply.setMinimumHeight(26)
        self.btn_apply.clicked.connect(self.on_apply)
        self.btn_glow = ButtonGlow(self.btn_apply)
        head.addWidget(self.btn_apply)
        root.addLayout(head)

        # 图标包工具条
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(QtWidgets.QLabel('图标包'))
        self.cb_pack = QtWidgets.QComboBox()
        self.cb_pack.setMinimumWidth(150)
        self.cb_pack.currentTextChanged.connect(self._on_pack_changed)
        bar.addWidget(self.cb_pack)
        b_scan = QtWidgets.QPushButton('重新扫描')
        b_scan.clicked.connect(self.scan_targets)
        bar.addWidget(b_scan)
        self.lbl_pack = QtWidgets.QLabel('')
        self.lbl_pack.setObjectName('muted')
        bar.addWidget(self.lbl_pack)
        bar.addStretch(1)
        self.filter = QtWidgets.QLineEdit()
        self.filter.setPlaceholderText('筛选名称 …')
        self.filter.setFixedWidth(140)
        self.filter.textChanged.connect(self._apply_filter)
        bar.addWidget(self.filter)
        root.addLayout(bar)

        # 第二条：白图标修复
        bar2 = QtWidgets.QHBoxLayout()
        bar2.setSpacing(8)
        self.btn_fix = QtWidgets.QPushButton('一键修复白图标')
        self.btn_fix.clicked.connect(self.on_fix_icons)
        bar2.addWidget(self.btn_fix)
        hint2 = QtWidgets.QLabel('白图标＝图标缓存坏了 / 图标文件被删 / 程序本身没图标')
        hint2.setObjectName('muted')
        bar2.addWidget(hint2)
        bar2.addStretch(1)
        root.addLayout(bar2)

        split = QtWidgets.QHBoxLayout()
        root.addLayout(split, 1)

        # 左：图标墙（一格一个程序，点一格右边就出它的预览和上传入口）
        self.grid = TargetGrid()
        self.grid.itemSelectionChanged.connect(self._on_select)
        self.grid.files_dropped.connect(self.on_drop_files)
        self.grid.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._grid_menu)
        split.addWidget(self.grid, 1)

        # 右：预览卡片（上面可滚动，操作按钮固定在下方）
        right_pane = QtWidgets.QWidget()
        right_pane.setFixedWidth(272)
        rp = QtWidgets.QVBoxLayout(right_pane)
        rp.setContentsMargins(0, 0, 0, 0)
        rp.setSpacing(6)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QtWidgets.QFrame()
        inner.setObjectName('card')
        scroll.setWidget(inner)
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(9, 8, 9, 8)
        v.setSpacing(3)

        v.addWidget(self._strong('预览'))
        # 只留一格：显示这一项此刻在系统里真正在用的那张图标
        self.lbl_before = self._preview_label(checker=True)
        v.addWidget(self._with_caption('原图标', self.lbl_before), 0,
                    QtCore.Qt.AlignmentFlag.AlignHCenter)

        self.lbl_note = QtWidgets.QLabel('点一个图标，这里出预览')
        self.lbl_note.setObjectName('muted')
        self.lbl_note.setWordWrap(True)
        self.lbl_note.setMinimumHeight(22)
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
        self.log.setFixedHeight(56)
        root.addWidget(self.log)

        # 第二页：鼠标皮肤。第一次点进去才建，省启动时间和内存
        self.cursor_page = None
        self._cursor_host = QtWidgets.QWidget()
        self._cursor_host_lay = QtWidgets.QVBoxLayout(self._cursor_host)
        self._cursor_host_lay.setContentsMargins(0, 0, 0, 0)
        self._cursor_host_lay.setSpacing(0)
        self.tabs.addTab(self._cursor_host, '鼠标皮肤')
        self.tabs.currentChanged.connect(self._on_tab_changed)

    def _ensure_cursor_page(self):
        if self.cursor_page is None:
            self.cursor_page = CursorPage(self)
            self._cursor_host_lay.addWidget(self.cursor_page)
        return self.cursor_page

    def _on_tab_changed(self, index):
        if self.tabs.widget(index) is self._cursor_host:
            page = self._ensure_cursor_page()
            page.refresh()

    def _strong(self, text):
        lb = QtWidgets.QLabel(text)
        lb.setObjectName('cardTitle')
        return lb

    def _preview_label(self, checker=False):
        lb = QtWidgets.QLabel()
        lb.setFixedSize(72, 72)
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
            QtCore.QTimer.singleShot(0, lambda: self._refresh_statuses(self.current_pack()))

    # ---------- 日志 ----------
    def write_log(self, msg):
        self.log.appendPlainText(msg)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def _start(self, fn, on_done, *args, busy=True):
        job = Job(fn, *args)
        job.log.connect(self.write_log)
        job.done.connect(on_done)
        job.done.connect(lambda _r, j=job: self.jobs.remove(j) if j in self.jobs else None)
        job.finished.connect(job.deleteLater)
        self.jobs.append(job)
        if busy:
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
        self._pil_cache.clear()
        # 桌面快捷方式有的写在公共桌面上，普通权限改不动，先探一下
        for t in self.targets:
            if t.kind == 'desktop':
                f = t.extra.get('file', '')
                t.writable = T.lnk_writable(f) if f else True
        # 停靠栏项 ↔ 桌面快捷方式：按真实程序路径自动对接
        self.link_groups = T.link_groups(self.targets)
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
        self._log_data_dir()
        if paired_groups:
            self.write_log('已自动对接 %d 组软件路径与快捷方式（同组共用一张图标）'
                           % len(paired_groups))
        self.reload_packs()
        # 装完就能用：扫到的程序，四套包里没有对应图标的，按自家图标现算一套
        QtCore.QTimer.singleShot(400, self._autofill_library)
        # 桌面快捷方式的图标值一次批量读回来，后面所有地方都只用缓存
        QtCore.QTimer.singleShot(800, self._sync_lnk_icons)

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
        if not packs.list_packs():
            # 程序不带现成图标包，这套「按本机程序补齐」也就不跑了
            return
        self._lib_autofill_done = True

        def work(log=None):
            # 取图标要读一大堆 exe / 快捷方式，以前在界面线程拼完才开线程，开一次卡一次
            logos = self._library_logos()
            if not logos:
                return None
            return libs.build_from_logos(logos, log=log)

        def done(added):
            self._end_busy()
            if added:
                total = sum(added.values())
                self.write_log('按本机程序补齐图标库：%s（共 %d 个）'
                               % ('、'.join('%s +%d' % (k, v) for k, v in added.items()), total))
                self.reload_packs(self.current_pack())
            elif manual:
                if added is None:
                    self.write_log('没扫到能取图标的程序，先点「重新扫描」')
                else:
                    self.write_log('包里已经有本机这些程序的图标了，没有新增')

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
        if names:
            self.cb_pack.setPlaceholderText('')
        else:
            self.cb_pack.setPlaceholderText('还没有图标包')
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
        # 没有包也要把格子里的图画出来（画的是系统里现在那张）
        self._refresh_statuses('')

    def _log_data_dir(self):
        """数据放哪了：程序目录写不进去时明确告诉用户（不然用户找不到 packs / backups）"""
        root = packs.data_root()
        if getattr(sys, 'frozen', False):
            prog = os.path.dirname(sys.executable)
        else:
            prog = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if os.path.normcase(root) != os.path.normcase(prog):
            self.write_log('程序目录不可写，图标包和备份放在 %s' % root)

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

    def _pick_icon_file(self, t, icons, pack_name):
        """这一项在包里对应的 ico 文件（没有就空）"""
        return (packs.custom_icon(t)
                or (T.system_icon_path(t, icons, pack_name) if t.kind == 'system'
                    else (packs.find_icon(icons, t.icon_name) if icons else None)))

    def _badge(self, pixmap, color):
        """图标右下角点个小圆点：绿＝系统里已经生效，蓝灰＝只在包里，暗＝还没有"""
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
        pic = img.convert('RGBA').resize((42, 42), Image.LANCZOS)
        self._pil_cache[key] = pic
        return pic

    def _tile_image(self, t, icons, pack_name):
        """格子上那张图（PIL）：系统现在用的 → 包里这张 → 程序自带 → None（画空板）"""
        pic = self._live_tile_image(t)
        if pic is None:
            ico = self._pick_icon_file(t, icons, pack_name)
            if ico and os.path.exists(ico):
                try:
                    with Image.open(ico) as im:
                        im.load()
                        pic = im.convert('RGBA').resize((42, 42), Image.LANCZOS)
                except OSError:
                    pic = None
        if pic is None:
            src = T.icon_source(t.path) if t.path else ''
            if src and os.path.exists(src):
                img, _how = self._load_icon_string(src + ',0', t)
                if img is not None:
                    pic = img.convert('RGBA').resize((42, 42), Image.LANCZOS)
        if pic is None and t.path and os.path.exists(t.path):
            nm, _e = core.shell_icon_image(t.path)
            if nm is not None:
                pic = nm.convert('RGBA').resize((42, 42), Image.LANCZOS)
        return pic

    def _blank_tile_pixmap(self):
        """包里没有、程序也拿不到图标：画个空板，别让这一格看着像没加载完"""
        pm = QtGui.QPixmap(42, 42)
        pm.fill(QtCore.Qt.GlobalColor.transparent)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        p.setPen(QtCore.Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QBrush(QtGui.QColor('#262f3e')))
        p.drawRoundedRect(1, 1, 40, 40, 9, 9)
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

    def _collect_tiles(self, pack_name, rows):
        """后台线程：把每一格的图、状态、提示都算好，界面只负责贴上去"""
        icons = packs.pack_icons(pack_name) if pack_name else {}
        out = []
        for key, kind_text in rows:
            t = self._target_of_key(key)
            if not t:
                continue
            ico = self._pick_icon_file(t, icons, pack_name)
            text, color = self._status_of(t, ico)
            pic = self._tile_image(t, icons, pack_name)
            try:
                live = self._live_icon_string(t) or ''
            except Exception:       # noqa: BLE001
                live = ''
            out.append((key, text, color, pic,
                        self._tile_tip(t, kind_text, text,
                                       self._status_reason(t, ico, pack_name, icons), live)))
        return out

    def _refresh_statuses(self, pack_name):
        """图标墙刷新放到后台算：二十来格要读图标、解 PE 资源，以前全压界面线程，一刷就假死"""
        rows = []
        for i in range(self.grid.count()):
            item = self.grid.item(i)
            rows.append((item.data(QtCore.Qt.ItemDataRole.UserRole),
                         item.data(QtCore.Qt.ItemDataRole.UserRole + 1)))
        if not rows:
            return
        self._snap_seq = getattr(self, '_snap_seq', 0) + 1
        seq = self._snap_seq

        def work(log=None):
            return self._collect_tiles(pack_name, rows)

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
            # 刚应用/重新扫描完，系统里的图标值可能变了，顺手把预览也刷一遍
            if self.grid.count() and self.selected_targets():
                self.on_preview()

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
                        '点「一键修改」才会写进系统' % os.path.basename(ico))
        elif ico:
            base = ('图标已经在包里，还没写进系统\n包内文件：%s\n'
                    '点「一键修改」才会真正生效' % os.path.basename(ico))
        elif not pack_name:
            base = '现在还没有图标包：把图拖进右栏虚线框，换好第一项会自动建一套「我的图标」'
        elif not icons:
            base = ('「%s」还是空包\n把 png / jpg / ico 拖进右栏的虚线框，现做一张'
                    % pack_name)
        else:
            base = ('「%s」里没有名为「%s」的图标\n把图拖进右栏的虚线框，或右键这一格「选本机图片或 ico…」'
                    % (pack_name, t.icon_name))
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
            self.lbl_note.setText('先在左边点一个图标')
            self._pv_key = None
            self._set_preview(Image.new('RGBA', (256, 256), (0, 0, 0, 0)))
            return
        t = sel[0]
        icon = self._live_icon_string(t)
        self._pv_key = icon
        # 快捷方式只写了「,0」（有序号没路径）时也算没图标：以前把 ',0' 当有值，
        # 于是不走兜底、直接报「读不到这张图标」，其实它用的是目标程序自带的图标
        has_path = bool(self._split_icon(icon)[0].strip())
        img, note = self._load_icon_string(icon, t)
        more = '' if len(sel) == 1 else '（选了 %d 项，先看第一项）' % len(sel)
        if img is None and not has_path:
            img = self._fallback_icon(t, note)
            if img is not None:
                self._set_preview(img)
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
        pack_name = self.current_pack()
        if not pack_name:
            QtWidgets.QMessageBox.information(
                self, '还没有图标包',
                '这套程序不带现成图标包。\n先把图拖到某一格右边的虚线框（或右键那一格「选本机图片或 ico…」），'
                '换好第一项后会自动建一套「我的图标」，再点「一键修改」就按包里现有的图标整体套用。')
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
        if plan['total'] == 0 and not plan['blocked']:
            has_dock_only = bool(plan['dock'])
            if not has_dock_only:
                msg = ['「%s」没有可写的图标：' % pack_name]
                if plan['missing']:
                    msg.append('· 包里没有对应图标 %d 项：%s'
                               % (len(plan['missing']), '、'.join(plan['missing'][:8])))
                QtWidgets.QMessageBox.information(self, '没有可写的项', '\n'.join(msg))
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
            self._refresh_statuses(pack_name)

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
            self, '选一张图当「%s」的图标' % t.label, '',
            '图片 (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.ico);;所有文件 (*.*)')
        if path:
            self._apply_image_to(t, path)

    # ---------- 单项更换图标（右键菜单） ----------
    def _grid_menu(self, pos):
        t = self._target_of_key(self.grid.key_at(pos))
        if t is None:
            return
        self.grid.setCurrentItem(self.grid.itemAt(pos))
        self._change_menu(t)

    def on_change_icon(self, key):
        t = next((x for x in self.targets if x.key == key), None)
        if t is None:
            return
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
            self, '给「%s」换图标（png / jpg / ico 都行）' % t.label, '',
            '图片 (*.png *.jpg *.jpeg *.bmp *.webp *.ico);;所有文件 (*.*)')
        if not path:
            return
        self._apply_image_to(t, path)

    def _apply_image_to(self, t, path):
        pack_name = self.current_pack()
        if not pack_name:
            # 程序不带现成图标包：第一次换图时就地建一套「我的图标」
            packs.create_pack('我的图标', 'logo')
            pack_name = '我的图标'
            self.reload_packs(pack_name)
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
            denied = int((res or {}).get('lnk_denied') or 0)
            wrote = int((res or {}).get('applied') or 0)
            if denied and not wrote:
                self.write_log('「%s」的图片已经存成图标，但这条快捷方式在公共桌面（%s），'
                               '没拿到管理员权限，桌面上还是旧图标'
                               % (t.label, t.extra.get('file', '')))
                QtWidgets.QMessageBox.warning(
                    self, '这项还没改到桌面上',
                    '「%s」的快捷方式在 C:\\Users\\Public\\Desktop，普通权限写不进去。\n\n'
                    '再换一次时，UAC 弹出来点「是」就能写进去；\n'
                    '也可以右键本程序「以管理员身份运行」后再换。' % t.label)
            else:
                self.write_log('「%s」的图标已换成 %s（已转成多尺寸 ico 并写入）'
                               % (t.label, os.path.basename(path)))
            self._refresh_statuses(pack_name)
            self.on_preview()

        self.write_log('正在把 %s 转成图标并应用 …' % os.path.basename(path))
        self._start(work, done)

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
            self._refresh_statuses(self.current_pack())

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
    packs.ensure_starter()
    win = MainWindow()
    win.show()
    app.exec()
