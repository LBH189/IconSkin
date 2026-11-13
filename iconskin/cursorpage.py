# -*- coding: utf-8 -*-
"""功能页：换鼠标皮肤"""
import os

from PySide6 import QtCore, QtGui, QtWidgets

from . import cursors


class CursorPage(QtWidgets.QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.pending = {}          # 位置 → 已选好的光标文件
        self.folder = ''           # 导入的那一整套所在的文件夹
        self._build()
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
        s = QtWidgets.QLabel('选一个以 .cur / .ani 光标为主的文件夹，整套换掉鼠标指针；随时能还原')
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
        self.btn_apply.clicked.connect(self.on_apply)
        head.addWidget(self.btn_apply)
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

        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['位置', '现在用的文件', '这次要换成'])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setDefaultSectionSize(32)
        hh = self.table.horizontalHeader()
        hh.setDefaultAlignment(QtCore.Qt.AlignmentFlag.AlignLeft
                               | QtCore.Qt.AlignmentFlag.AlignVCenter)
        hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 132)
        root.addWidget(self.table, 1)

        self.hint = QtWidgets.QLabel(
            '光标文件只能是 .cur 或 .ani（一张 png 想当光标，先在别的工具里转成 .cur）。'
            '名字里带 arrow / text / busy / link 这类词的会自动落到对应位置，认不出来的可以在这一行点「选…」单个指定。')
        self.hint.setObjectName('muted')
        self.hint.setWordWrap(True)
        root.addWidget(self.hint)

    # ---------- 状态刷新 ----------
    def refresh(self):
        cur = cursors.read_current()
        name = cursors.scheme_name() or 'Windows 默认'
        custom = [p for p in cur.values() if p and '\\cursors\\' not in p.lower()]
        if name.startswith('Windows') and custom:
            name = '自定义（%d 个位置换过）' % len(custom)
        self.lbl_state.setText('现在用的是：%s' % name)
        self.table.setRowCount(0)
        for slot, label, _keys in cursors.available_slots():
            r = self.table.rowCount()
            self.table.insertRow(r)
            it = QtWidgets.QTableWidgetItem(label)
            self.table.setItem(r, 0, it)
            now = cur.get(slot) or '（系统内置）'
            it2 = QtWidgets.QTableWidgetItem(os.path.basename(now) if cur.get(slot) else now)
            it2.setToolTip(now)
            self.table.setItem(r, 1, it2)
            todo = self.pending.get(slot)
            btn = QtWidgets.QPushButton('选…')
            btn.setObjectName('mini')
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
        self.cb_sets.clear()
        for name, path, n in cursors.list_local_sets():
            self.cb_sets.addItem('%s（%d 个）' % (name, n), path)

    # ---------- 各种操作 ----------
    def _pick_one(self, slot):
        label = dict((s, l) for s, l, _k in cursors.SLOTS).get(slot, slot)
        p, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, '给「%s」选一个光标' % label, self.folder or os.path.expanduser('~'),
            '光标文件 (*.cur *.ani)')
        if p:
            self.pending[slot] = p
            self.refresh()

    def on_pick_files(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, '选光标文件（可多选）', self.folder or os.path.expanduser('~'),
            '光标文件 (*.cur *.ani)')
        if not files:
            return
        got = 0
        for p in files:
            slot = cursors.guess_slot(p)
            if slot:
                self.pending[slot] = p
                got += 1
            elif files.index(p) == 0:
                self.pending['Arrow'] = p      # 第一个认不出来就当普通箭头
                got += 1
        self.win.write_log('选了 %d 个光标，认出 %d 个' % (len(files), got))
        self.refresh()

    def on_import(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(
            self, '选装着光标文件（.cur / .ani）的文件夹',
            self.folder or os.path.expanduser('~'))
        if not folder:
            return
        self.folder = folder
        self.pending, unknown = cursors.scan_folder(folder)
        msg = '「%s」里认出 %d 个位置' % (os.path.basename(folder), len(self.pending))
        if unknown:
            msg += '，%d 个没认出来（可以单个指定）' % len(unknown)
        self.win.write_log(msg)
        self.lbl_state.setText(msg)
        self.refresh()

    def on_use_set(self):
        path = self.cb_sets.currentData()
        if not path:
            return
        self.folder = path
        self.pending, unknown = cursors.scan_folder(path)
        self.lbl_state.setText('装上「%s」：%d 个位置' % (os.path.basename(path), len(self.pending)))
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
        try:
            cursors.backup_current()
            cursors.restore_default()
        except Exception as e:       # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, '没还原成功', str(e))
            return
        self.win.write_log('鼠标已回到 Windows 默认指针')
        self.refresh()

    def on_back(self):
        try:
            n = cursors.restore_backup()
        except Exception as e:       # noqa: BLE001
            QtWidgets.QMessageBox.information(self, '回不去', str(e))
            return
        self.win.write_log('鼠标回到换之前那套（%d 个位置）' % n)
        self.refresh()
