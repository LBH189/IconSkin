# -*- coding: utf-8 -*-
"""功能页：换鼠标皮肤"""
import os

from PySide6 import QtCore, QtGui, QtWidgets

from . import cursorgen
from . import cursorpix
from . import cursors
from .uifx import ButtonGlow, use_hand_cursor

# 预览上那排按钮：几个最常看的位置
PREVIEW_STATES = [
    ('Arrow', '正常选择'),
    ('IBeam', '文本选择'),
    ('Wait', '忙'),
    ('Hand', '链接选择'),
    ('SizeAll', '移动'),
    ('SizeNS', '拉宽'),
]


def _short(name, n=42):
    """文件名太长就掐中间，留个头尾"""
    if len(name) <= n:
        return name
    head, tail = max(8, n // 2 - 2), max(6, n - max(8, n // 2 - 2) - 1)
    return name[:head] + '…' + name[-tail:]


def _pil_to_pixmap(img):
    img = img.convert('RGBA')
    qimg = QtGui.QImage(img.tobytes(), img.width, img.height,
                        img.width * 4, QtGui.QImage.Format.Format_RGBA8888)
    return QtGui.QPixmap.fromImage(qimg.copy())


class CursorPreview(QtWidgets.QWidget):
    """把光标放大画在一块深色板上；.ani 一帧一帧放着看"""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 200)
        self.frames = []          # [(QPixmap, (hx,hy))]
        self.delays = []
        self.idx = 0
        self.label = ''
        self.source = ''
        self.error = ''
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._advance)

    def show_cursor(self, path, label=''):
        self.timer.stop()
        self.frames, self.delays, self.idx = [], [], 0
        self.label = label
        self.source = path or ''
        self.error = ''
        if not path or not os.path.exists(path):
            self.update()
            return
        try:
            data = cursorpix.load(path)
        except Exception as e:       # noqa: BLE001
            self.error = '这个光标读不出来：%s' % e
            self.update()
            return
        for img, hs, ms in data:
            self.frames.append((_pil_to_pixmap(img), hs))
            self.delays.append(ms)
        self.update()
        if len(self.frames) > 1:
            self.timer.start(max(30, self.delays[0]))

    def _advance(self):
        if not self.frames:
            return
        self.idx = (self.idx + 1) % len(self.frames)
        self.update()
        self.timer.start(max(30, self.delays[self.idx]))

    def hideEvent(self, event):
        # 页签切走以后别在后台空转
        self.timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if len(self.frames) > 1 and not self.timer.isActive():
            self.timer.start(max(30, self.delays[self.idx]))

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        # 光标图放大会块状发毛，交给 Qt 做平滑插值
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        rect = self.rect().adjusted(0, 0, -1, -1)
        grad = QtGui.QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0, QtGui.QColor('#1a212b'))
        grad.setColorAt(1, QtGui.QColor('#10141b'))
        p.setBrush(grad)
        p.setPen(QtGui.QPen(QtGui.QColor('#262f3e')))
        p.drawRoundedRect(rect, 10, 10)

        # 一点网点，看着像桌面不是纯色块
        p.setPen(QtGui.QPen(QtGui.QColor('#212836')))
        for x in range(16, rect.width(), 24):
            for y in range(16, rect.height(), 24):
                p.drawPoint(x, y)

        if self.frames:
            pm, (hx, hy) = self.frames[self.idx % len(self.frames)]
            w, h = pm.width(), pm.height()
            scale = min(float(rect.width() - 40) / max(w, 1),
                        float(rect.height() - 40) / max(h, 1), 6.0)
            tw, th = int(w * scale), int(h * scale)
            target = QtCore.QRect(rect.center().x() - tw // 2, rect.center().y() - th // 2, tw, th)
            p.drawPixmap(target, pm)
            dot = QtCore.QPointF(target.left() + hx * scale, target.top() + hy * scale)
            p.setPen(QtGui.QPen(QtGui.QColor(91, 140, 255, 210), 1))
            p.setBrush(QtGui.QColor(91, 140, 255, 90))
            p.drawEllipse(dot, 4, 4)
            if len(self.frames) > 1:
                p.setPen(QtGui.QColor('#7d889e'))
                p.setFont(QtGui.QFont('Microsoft YaHei UI', 8))
                p.drawText(rect.adjusted(10, 8, -10, 0),
                           QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignTop,
                           '%d/%d' % (self.idx + 1, len(self.frames)))
        else:
            p.setPen(QtGui.QColor('#7d889e'))
            p.setFont(QtGui.QFont('Microsoft YaHei UI', 10))
            p.drawText(rect, QtCore.Qt.AlignmentFlag.AlignCenter,
                       self.error or '还没选光标文件')
        p.end()


class CursorPage(QtWidgets.QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.pending = {}          # 位置 → 已选好的光标文件
        self.folder = ''           # 导入的那一整套所在的文件夹
        self.state = 'Arrow'
        self._build()
        self.setAcceptDrops(True)      # 图片/光标文件可以直接拖进来
        self.refresh()

    # ---------- 界面 ----------
    def _build(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(12)

        head = QtWidgets.QHBoxLayout()
        box = QtWidgets.QVBoxLayout()
        t = QtWidgets.QLabel('鼠标皮肤')
        t.setObjectName('title')
        s = QtWidgets.QLabel('选一个装光标的文件夹（.cur / .ani 或 png 等图片都认），整套换掉鼠标指针；随时能还原')
        s.setObjectName('subtitle')
        box.addWidget(t)
        box.addWidget(s)
        head.addLayout(box)
        head.addStretch(1)
        self.btn_back = QtWidgets.QPushButton('回到换之前')
        self.btn_back.setObjectName('ghost')
        self.btn_back.clicked.connect(self.on_back)
        head.addWidget(self.btn_back)
        self.btn_default = QtWidgets.QPushButton('还原 Windows 默认')
        self.btn_default.setObjectName('ghost')
        self.btn_default.clicked.connect(self.on_default)
        head.addWidget(self.btn_default)
        self.btn_apply = QtWidgets.QPushButton('应用这套鼠标')
        self.btn_apply.setObjectName('primary')
        self.btn_apply.setMinimumHeight(38)
        self.btn_apply.clicked.connect(self.on_apply)
        head.addWidget(self.btn_apply)
        self.btn_glow = ButtonGlow(self.btn_apply)
        root.addLayout(head)

        bar = QtWidgets.QHBoxLayout()
        self.btn_import = QtWidgets.QPushButton('导入一整套 …')
        self.btn_import.setToolTip('选一个装着箭头的 .cur / .ani 的文件夹，按文件名自动对到 17 个位置')
        self.btn_import.clicked.connect(self.on_import)
        bar.addWidget(self.btn_import)
        self.btn_pick_files = QtWidgets.QPushButton('直接选几个光标文件 …')
        self.btn_pick_files.clicked.connect(self.on_pick_files)
        bar.addWidget(self.btn_pick_files)
        bar.addSpacing(6)
        bar.addWidget(QtWidgets.QLabel('已存的套'))
        self.cb_sets = QtWidgets.QComboBox()
        self.cb_sets.setMinimumWidth(180)
        bar.addWidget(self.cb_sets)
        self.btn_use_set = QtWidgets.QPushButton('装这一套')
        self.btn_use_set.clicked.connect(self.on_use_set)
        bar.addWidget(self.btn_use_set)
        bar.addStretch(1)
        self.lbl_state = QtWidgets.QLabel('')
        self.lbl_state.setObjectName('muted')
        bar.addWidget(self.lbl_state)
        root.addLayout(bar)

        split = QtWidgets.QHBoxLayout()
        root.addLayout(split, 1)

        left = QtWidgets.QVBoxLayout()
        left.setSpacing(8)
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['位置', '现在用的文件', '这次要换成'])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setDefaultSectionSize(32)
        hh = self.table.horizontalHeader()
        hh.setDefaultAlignment(QtCore.Qt.AlignmentFlag.AlignLeft
                               | QtCore.Qt.AlignmentFlag.AlignVCenter)
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 132)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        left.addWidget(self.table, 1)

        self.hint = QtWidgets.QLabel(
            '光标文件认 .cur / .ani；png / jpg / bmp / gif / webp / ico 这类图片也能直接喂进来，'
            '会自动缩放、转成 .cur 再用（一张图片一个位置，gif 只取第一帧；整张不透明、四边同色的图会把那层底色挖掉）。'
            '名字里带 arrow / text / busy / link 这类词的会自动落到对应位置，认不出来的可以在这一行点「选…」单个指定，'
            '也可以把图片直接拖到这个页面上。点表里任意一行，右边预览就放那个位置的指针。')
        self.hint.setObjectName('muted')
        self.hint.setWordWrap(True)
        left.addWidget(self.hint)
        split.addLayout(left, 1)

        # 右栏：预览卡
        right = QtWidgets.QWidget()
        right.setFixedWidth(352)
        rp = QtWidgets.QVBoxLayout(right)
        rp.setContentsMargins(0, 0, 0, 0)
        rp.setSpacing(8)
        card = QtWidgets.QFrame()
        card.setObjectName('card')
        v = QtWidgets.QVBoxLayout(card)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)
        cap = QtWidgets.QLabel('预览')
        cap.setStyleSheet('font-weight:600; font-size:14px; color:#dfe6f5;')
        v.addWidget(cap)

        self.preview = CursorPreview()
        v.addWidget(self.preview, 1)

        self.lbl_pv = QtWidgets.QLabel('选中一行看这一行现在用的指针')
        self.lbl_pv.setObjectName('muted')
        self.lbl_pv.setWordWrap(True)
        self.lbl_pv.setMinimumHeight(34)
        v.addWidget(self.lbl_pv)

        self.btns = QtWidgets.QHBoxLayout()
        self.btns.setSpacing(6)
        self._group = QtWidgets.QButtonGroup(self)
        self._group.setExclusive(True)
        for key, text in PREVIEW_STATES:
            b = QtWidgets.QPushButton(text)
            b.setObjectName('mini')
            b.setCheckable(True)
            b.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _c=False, k=key: self.show_state(k))
            self._group.addButton(b)
            self.btns.addWidget(b)
            setattr(self, 'btn_pv_' + key, b)
        v.addLayout(self.btns)

        tip = QtWidgets.QLabel('这里只是预览。点右上「应用这套鼠标」才真正换到系统里。')
        tip.setObjectName('muted')
        tip.setWordWrap(True)
        v.addWidget(tip)

        rp.addWidget(card, 1)
        split.addWidget(right)

        getattr(self, 'btn_pv_Arrow').setChecked(True)

    # ---------- 状态刷新 ----------
    def _slot_label(self, slot):
        for s, label, _k in cursors.SLOTS:
            if s == slot:
                return label
        return slot

    def _file_for(self, slot):
        """先用这次选好的，没有就用系统里现在用的，再没有就用 Windows 自带那个文件"""
        p = self.pending.get(slot)
        if p:
            return p
        return cursors.read_current().get(slot) or cursors.builtin_file(slot)

    def show_state(self, slot):
        self.state = slot
        btn = getattr(self, 'btn_pv_' + slot, None)
        if btn is not None:
            btn.setChecked(True)
        path = self._file_for(slot)
        label = self._slot_label(slot)
        self.preview.show_cursor(path, label)
        if path:
            try:
                n = len(cursorpix.load(path))
            except Exception:       # noqa: BLE001
                n = 0
            tail = '，动图 %d 帧' % n if n > 1 else ''
            self.lbl_pv.setText('「%s」用的是 %s%s' % (label, _short(os.path.basename(path)), tail))
            self.lbl_pv.setToolTip(path)
        else:
            self.lbl_pv.setText('「%s」现在用的是 Windows 自带指针，没有文件可预览' % label)

    def _on_row_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        slots = [s for s, _l, _k in cursors.available_slots()]
        if row < len(slots):
            self.show_state(slots[row])

    def refresh(self):
        cur = cursors.read_current()
        name = cursors.scheme_name() or 'Windows 默认'
        custom = [p for p in cur.values() if p and '\\cursors\\' not in p.lower()]
        if name.startswith('Windows') and custom:
            name = '自定义（%d 个位置换过）' % len(custom)
        self.lbl_state.setText('现在用的是：%s' % name)
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for slot, label, _keys in cursors.available_slots():
            r = self.table.rowCount()
            self.table.insertRow(r)
            it = QtWidgets.QTableWidgetItem(label)
            self.table.setItem(r, 0, it)
            now = cur.get(slot)
            if now:
                nametxt = os.path.basename(now)
                if not os.path.exists(now):
                    nametxt += '（文件不在了）'
            else:
                builtin = cursors.builtin_file(slot)
                nametxt = '系统内置 · %s' % os.path.basename(builtin) if builtin else '（系统内置）'
            it2 = QtWidgets.QTableWidgetItem(nametxt)
            it2.setToolTip(now or 'Windows 自带指针')
            self.table.setItem(r, 1, it2)
            todo = self.pending.get(slot)
            btn = QtWidgets.QPushButton('选…')
            btn.setObjectName('mini')
            btn.setFixedWidth(56)
            btn.clicked.connect(lambda _c=False, s=slot: self._pick_one(s))
            cell = QtWidgets.QWidget()
            h = QtWidgets.QHBoxLayout(cell)
            h.setContentsMargins(2, 0, 6, 0)
            lab = QtWidgets.QLabel(os.path.basename(todo) if todo else '还没选')
            lab.setToolTip(todo or '')
            if not todo:
                lab.setObjectName('muted')
            h.addWidget(lab, 1)
            h.addWidget(btn)
            self.table.setCellWidget(r, 2, cell)
        self.table.blockSignals(False)
        self.cb_sets.clear()
        for name2, path, n in cursors.list_local_sets():
            self.cb_sets.addItem('%s（%d 个）' % (name2, n), path)
        self.show_state(self.state)
        use_hand_cursor(self)       # 行里的「选…」是每次刷新新建的，光标要跟着补

    # ---------- 各种操作 ----------
    _FILTER_CUR = '光标 (*.cur *.ani)'
    _FILTER_IMG = '图片 (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico *.tif *.tiff)'
    _FILTER_BOTH = ('光标或图片 (*.cur *.ani *.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico *.tif *.tiff);;'
                    '光标 (*.cur *.ani);;图片 (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico *.tif *.tiff)')

    def _as_cursor(self, path):
        """图片就转成 .cur，别的原样返回；转换出了事返回 ''"""
        if not cursorgen.is_image(path):
            return path
        try:
            out = cursorgen.convert(path)
        except Exception as e:      # noqa: BLE001
            self.win.write_log('「%s」转不成光标：%s' % (os.path.basename(path), e))
            return ''
        self.win.write_log('「%s」已转成光标：%s' % (os.path.basename(path),
                                                os.path.basename(out)))
        return out

    def _take_paths(self, paths, fallback_first=True):
        """一批选中的文件/图片 → pending，返回认出几个"""
        got = 0
        for i, p in enumerate(paths):
            cur = self._as_cursor(p)
            if not cur:
                continue
            slot = cursors.guess_slot(p)
            if slot:
                self.pending[slot] = cur
                got += 1
            elif fallback_first and i == 0:
                self.pending['Arrow'] = cur      # 第一个认不出来就当普通箭头
                got += 1
        return got

    def _pick_one(self, slot):
        label = self._slot_label(slot)
        p, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, '给「%s」选一个光标或图片' % label, self.folder or os.path.expanduser('~'),
            self._FILTER_BOTH)
        if p:
            cur = self._as_cursor(p)
            if not cur:
                return
            self.pending[slot] = cur
            self.state = slot
            self.refresh()

    def on_pick_files(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, '选光标或图片（可多选）', self.folder or os.path.expanduser('~'),
            self._FILTER_BOTH)
        if not files:
            return
        got = self._take_paths(files)
        self.win.write_log('选了 %d 个文件，认出 %d 个' % (len(files), got))
        self.refresh()

    def on_import(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self, '选装着光标或图片的文件夹',
            self.folder or os.path.expanduser('~'))
        if not folder:
            return
        self._load_folder(folder)

    def _load_folder(self, folder):
        self.folder = folder
        self.pending, unknown, converted = cursorgen.import_folder(folder)
        msg = '「%s」里认出 %d 个位置' % (os.path.basename(folder), len(self.pending))
        if converted:
            msg += '（其中 %d 个是图片转的）' % converted
        if unknown:
            msg += '，%d 个没认出来（可以单个指定）' % len(unknown)
        self.win.write_log(msg)
        self.lbl_state.setText(msg)
        if 'Arrow' not in self.pending and self.pending:
            self.state = sorted(self.pending)[0]
        self.refresh()

    # ---------- 直接把文件拖进来 ----------
    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            for u in ev.mimeData().urls():
                if u.isLocalFile():
                    low = u.toLocalFile().lower()
                    if low.endswith(cursors.EXTS) or cursorgen.is_image(low):
                        ev.acceptProposedAction()
                        return
        ev.ignore()

    def dropEvent(self, ev):
        paths = []
        for u in ev.mimeData().urls():
            if not u.isLocalFile():
                continue
            p = u.toLocalFile()
            if os.path.isdir(p):
                self._load_folder(p)
                return
            if p.lower().endswith(cursors.EXTS) or cursorgen.is_image(p):
                paths.append(p)
        if not paths:
            return
        got = self._take_paths(paths)
        self.win.write_log('拖进来 %d 个文件，认出 %d 个' % (len(paths), got))
        self.refresh()

    def on_use_set(self):
        path = self.cb_sets.currentData()
        if not path:
            return
        self.folder = path
        self.pending, unknown = cursors.scan_folder(path)
        self.lbl_state.setText('装上「%s」：%d 个位置' % (os.path.basename(path), len(self.pending)))
        if 'Arrow' not in self.pending and self.pending:
            self.state = sorted(self.pending)[0]
        self.refresh()

    def on_apply(self):
        if not self.pending:
            QtWidgets.QMessageBox.information(
                self, '还没选光标', '先「导入一整套」，或者在每一行点「选…」挑好文件。')
            return
        name = os.path.basename(self.folder.rstrip('\\/')) if self.folder else ''
        try:
            cursors.backup_current()
            merged = cursors.stash_files(self.pending, name or '我选的')
            n = cursors.apply_mapping(merged, name or '我的光标')
        except Exception as e:       # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, '没换成', str(e))
            return
        self.win.write_log('鼠标换成「%s」：%d 个位置；原来那套记在 cursors\\换之前.json'
                           % (name or '我选的这几个', n))
        self.pending = {}
        self.refresh()

    def on_default(self):
        if cursors.is_default():
            self.pending.clear()
            self.state = 'Arrow'
            self.refresh()
            self.lbl_state.setText('现在本来就是 Windows 默认指针，没有要还原的')
            self.win.write_log('点了「还原 Windows 默认」：现在已经是默认，没改动')
            return
        try:
            cursors.backup_current()
            cleared = cursors.restore_default()
        except Exception as e:       # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, '没还原成功', str(e))
            return
        self.pending.clear()
        self.state = 'Arrow'
        self.refresh()
        self.lbl_state.setText('已经是 Windows 默认指针了')
        self.win.write_log('鼠标已回到 Windows 默认指针（清掉 %d 个位置）' % cleared)

    def on_back(self):
        data = cursors.last_backup()
        if not data:
            QtWidgets.QMessageBox.information(
                self, '没有记录', '还没换过光标，没有「换之前」那套可以回。')
            return
        try:
            n = cursors.restore_backup()
        except Exception as e:       # noqa: BLE001
            QtWidgets.QMessageBox.information(self, '回不去', str(e))
            return
        self.pending.clear()
        self.state = 'Arrow'
        self.refresh()
        if n:
            self.lbl_state.setText('已回到换之前那套（%d 个位置）' % n)
            self.win.write_log('鼠标回到换之前那套（%d 个位置）' % n)
        else:
            # 换之前本来就记的是 Windows 默认，清空就是「回去了」
            self.lbl_state.setText('换之前就是 Windows 默认，已经清回默认指针')
            self.win.write_log('换之前记的是 Windows 默认，已还原成默认指针')
