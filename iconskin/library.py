# -*- coding: utf-8 -*-
"""「图标库」独立窗口：自己导入的包和程序生成的库都在这里，先看图标再决定用哪套。"""
import io
import os

from PIL import Image
from PySide6 import QtCore, QtGui, QtWidgets

from . import core, libs, packs
from .jobs import Job

TILE = 84
COLS = 6

# 这几套是基础素材和早期做过的风格，库里默认不列，勾「显示基础包和旧风格」才出来
BASE_PACKS = ('标准版', '纯logo版', '图标库·白卡', '图标库·描边')


def _pixmap(ico_path):
    """把 ico 画在棋盘格上，透明底一眼看得出来"""
    try:
        with Image.open(ico_path) as im:
            im.load()
            icon = im.convert('RGBA').resize((TILE, TILE), Image.LANCZOS)
    except Exception:
        return None
    base = core.checkerboard(TILE, 7)
    base.alpha_composite(icon)
    buf = io.BytesIO()
    base.convert('RGB').save(buf, 'PNG')
    pm = QtGui.QPixmap()
    pm.loadFromData(buf.getvalue())
    return pm


class TileButton(QtWidgets.QFrame):
    """挑图标模式下可点的格子：图 + 名字，整块都能点"""
    clicked = QtCore.Signal()

    def __init__(self, pm, caption, tip):
        super().__init__()
        self.setObjectName('tilebtn')
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(TILE + 16, TILE + 38)
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(2)
        lab = QtWidgets.QLabel()
        lab.setFixedSize(TILE, TILE)
        lab.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        if pm is not None:
            lab.setPixmap(pm)
        else:
            lab.setText('?')
        v.addWidget(lab, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        cap = QtWidgets.QLabel(caption)
        cap.setObjectName('tilecap')
        cap.setFixedWidth(TILE + 8)
        cap.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        v.addWidget(cap, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.setToolTip(tip)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self.rect().contains(
                event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class LibraryDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, current_pack='', pick=False):
        super().__init__(parent)
        self.setWindowTitle('挑一张图标' if pick else '图标库')
        self.resize(940, 660)
        self.setMinimumSize(820, 560)
        self.current_pack = current_pack
        self.pick = pick
        self.picked = ''
        self.picked_icon = ()
        self.packs = []
        self.jobs = []
        self._cache = {}
        self._build()
        self.refresh(select=current_pack)

    # ---------- 界面 ----------
    def _build(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        head = QtWidgets.QVBoxLayout()
        t = QtWidgets.QLabel('挑一张图标' if self.pick else '图标库')
        t.setObjectName('title')
        s = QtWidgets.QLabel('点一个图标，直接用到这一项上'
                             if self.pick else
                             '自己导入的、程序自动生成的全在这儿；看中哪套点「使用这一套」')
        s.setObjectName('subtitle')
        head.addWidget(t)
        head.addWidget(s)
        root.addLayout(head)

        bar = QtWidgets.QHBoxLayout()
        bar.setSpacing(8)
        self.buttons = {}
        for text, slot in (('新建空包', self.on_new),
                           ('导入图片', self.on_import_images),
                           ('导入包（zip）', self.on_import_pack),
                           ('导出这一套', self.on_export),
                           ('删除这一套', self.on_delete)):
            b = QtWidgets.QPushButton(text)
            b.clicked.connect(slot)
            bar.addWidget(b)
            self.buttons[text] = b
        bar.addStretch(1)
        self.chk_all = QtWidgets.QCheckBox('显示基础包和旧风格')
        self.chk_all.setToolTip('标准版、纯 logo 版、白卡、描边这几套默认不列出来')
        self.chk_all.toggled.connect(lambda _on: self.refresh(select=self.current_pack))
        bar.addWidget(self.chk_all)
        self.btn_gen = QtWidgets.QPushButton('生成图标库')
        self.btn_gen.clicked.connect(self.on_generate)
        bar.addWidget(self.btn_gen)
        root.addLayout(bar)

        split = QtWidgets.QHBoxLayout()
        split.setSpacing(12)
        root.addLayout(split, 1)

        self.list = QtWidgets.QListWidget()
        self.list.setFixedWidth(236)
        self.list.setSpacing(2)
        self.list.currentRowChanged.connect(self._on_pick)
        split.addWidget(self.list)

        card = QtWidgets.QFrame()
        card.setObjectName('card')
        cv = QtWidgets.QVBoxLayout(card)
        cv.setContentsMargins(14, 12, 14, 12)
        cv.setSpacing(8)
        self.lbl_pack = QtWidgets.QLabel('')
        self.lbl_pack.setStyleSheet('font-weight:600; font-size:14px;')
        cv.addWidget(self.lbl_pack)
        self.lbl_desc = QtWidgets.QLabel('')
        self.lbl_desc.setObjectName('muted')
        cv.addWidget(self.lbl_desc)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid_host = QtWidgets.QWidget()
        self.grid = QtWidgets.QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        self.grid.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop
                               | QtCore.Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(self.grid_host)
        cv.addWidget(scroll, 1)
        split.addWidget(card, 1)

        bottom = QtWidgets.QHBoxLayout()
        self.pb = QtWidgets.QProgressBar()
        self.pb.setRange(0, 0)
        self.pb.setFixedHeight(3)
        self.pb.setVisible(False)
        self.pb.setFixedWidth(120)
        self.lbl_info = QtWidgets.QLabel('')
        self.lbl_info.setObjectName('muted')
        bottom.addWidget(self.lbl_info)
        bottom.addWidget(self.pb)
        bottom.addStretch(1)
        b_close = QtWidgets.QPushButton('取消' if self.pick else '关闭')
        if self.pick:
            b_close.setObjectName('ghost')
        b_close.clicked.connect(self.reject)
        bottom.addWidget(b_close)
        b_use = QtWidgets.QPushButton('使用这一套')
        b_use.setObjectName('primary')
        b_use.clicked.connect(self.on_use)
        b_use.setVisible(not self.pick)
        bottom.addWidget(b_use)
        self.btn_use = b_use
        root.addLayout(bottom)

    # ---------- 列表 / 预览 ----------
    def refresh(self, select=''):
        every = packs.list_packs()
        show_all = getattr(self, 'chk_all', None) is not None and self.chk_all.isChecked()
        self.packs = [p for p in every
                      if show_all or p['name'] not in BASE_PACKS]
        self.list.blockSignals(True)
        self.list.clear()
        for p in self.packs:
            item = QtWidgets.QListWidgetItem('%s   ·  %d' % (p['name'], p['count']))
            item.setData(QtCore.Qt.ItemDataRole.UserRole, p['name'])
            self.list.addItem(item)
        self.list.blockSignals(False)
        if not self.packs:
            if every:
                self.lbl_pack.setText('库里只有基础包')
                self.lbl_desc.setText('勾上「显示基础包和旧风格」就能看到它们')
            else:
                self.lbl_pack.setText('还没有图标包')
                self.lbl_desc.setText('点「导入图片」或「生成图标库」建一套')
            self.lbl_info.setText('')
            return
        want = select or self.current_pack or self.packs[0]['name']
        idx = next((i for i, p in enumerate(self.packs) if p['name'] == want), 0)
        self.list.setCurrentRow(idx)
        self._on_pick(idx)
        total = sum(p['count'] for p in self.packs)
        self.lbl_info.setText('共 %d 套 · %d 个图标 ｜ 当前使用：%s'
                              % (len(self.packs), total, self.current_pack or '未选'))

    def _clear_grid(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _on_pick(self, row):
        self._clear_grid()
        if row < 0 or row >= len(self.packs):
            return
        name = self.packs[row]['name']
        icons = packs.pack_icons(name)
        variant = self.packs[row].get('variant', 'logo')
        self.lbl_pack.setText(name)
        self.lbl_desc.setText('%d 个图标 ｜ %s ｜ 选好回主界面点「应用」即可'
                              % (len(icons), '纯 logo 透明底' if variant == 'logo' else '标准版底板')
                              if not self.pick else
                              '%d 个图标 ｜ 点一个就用在这一项上' % len(icons))
        if not icons:
            empty = QtWidgets.QLabel('这一套还是空的：用「导入图片」加图标，或点「生成图标库」')
            empty.setObjectName('muted')
            self.grid.addWidget(empty, 0, 0)
            return
        for i, (icon_name, ico) in enumerate(sorted(icons.items())):
            pm = self._cache.get(ico)
            if pm is None:
                pm = _pixmap(ico)
                if pm is not None:
                    self._cache[ico] = pm
            self.grid.addWidget(self._tile(name, icon_name, ico, pm), i // COLS, i % COLS)

    def _tile(self, pack_name, icon_name, ico, pm):
        if self.pick:
            cap = icon_name if len(icon_name) <= 11 else icon_name[:10] + '…'
            btn = TileButton(pm, cap, '%s ｜ %s\n点一下就用在这一项上' % (pack_name, icon_name))
            btn.clicked.connect(
                lambda _c=False, p=pack_name, n=icon_name, f=ico: self.on_pick_icon(p, n, f))
            return btn

        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        slot = QtWidgets.QFrame()
        slot.setObjectName('tileslot')
        slot.setFixedSize(TILE + 10, TILE + 10)
        sv = QtWidgets.QVBoxLayout(slot)
        sv.setContentsMargins(0, 0, 0, 0)
        lab = QtWidgets.QLabel()
        lab.setFixedSize(TILE, TILE)
        lab.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        if pm is not None:
            lab.setPixmap(pm)
        else:
            lab.setText('?')
        sv.addWidget(lab, 0, QtCore.Qt.AlignmentFlag.AlignCenter)
        v.addWidget(slot, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        cap = QtWidgets.QLabel(icon_name if len(icon_name) <= 11 else icon_name[:10] + '…')
        cap.setObjectName('tilecap')
        cap.setToolTip(icon_name)
        cap.setAlignment(QtCore.Qt.AlignmentFlag.AlignHCenter)
        cap.setFixedWidth(TILE + 12)
        v.addWidget(cap, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)
        w.setFixedWidth(TILE + 12)
        return w

    def on_pick_icon(self, pack_name, icon_name, ico):
        self.picked_icon = (pack_name, icon_name, ico)
        self.accept()

    # ---------- 后台任务 ----------
    def _start(self, fn, on_done):
        job = Job(fn)
        job.log.connect(lambda m: self.lbl_info.setText(m))
        job.done.connect(on_done)
        job.done.connect(lambda _r, j=job: self.jobs.remove(j) if j in self.jobs else None)
        job.finished.connect(job.deleteLater)
        self.jobs.append(job)
        self._job = job            # 出错时把具体原因取回去显示
        self.pb.setVisible(True)
        for b in self.buttons.values():
            b.setEnabled(False)
        self.btn_gen.setEnabled(False)
        job.start()
        return job

    def _end(self):
        self.pb.setVisible(False)
        for b in self.buttons.values():
            b.setEnabled(True)
        self.btn_gen.setEnabled(True)

    # ---------- 各按钮 ----------
    def on_new(self):
        name, ok = QtWidgets.QInputDialog.getText(self, '新建空包', '给新图标包起个名字：')
        if not ok or not name.strip():
            return
        name = name.strip()
        if name in [p['name'] for p in self.packs]:
            QtWidgets.QMessageBox.warning(self, '重名', '已经有同名图标包')
            return
        packs.create_pack(name, 'logo')
        self.refresh(select=name)

    def on_import_images(self):
        paths, _f = QtWidgets.QFileDialog.getOpenFileNames(
            self, '选择图片（png / jpg / bmp / webp 都行，文件名就是图标名）', '',
            '图片 (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.tif *.tiff)')
        if not paths:
            return
        default = self._picked_name() or '我的图标包'
        name, ok = QtWidgets.QInputDialog.getText(
            self, '导入图片', '放进哪一套？（不存在会自动新建）', text=default)
        if not ok or not name.strip():
            return
        name = name.strip()

        def work(log=None):
            return packs.import_images(paths, name, log=log)

        def done(res):
            self._end()
            if not res:
                return
            pack_name, ok_names, fails = res
            self.refresh(select=pack_name)
            if fails:
                QtWidgets.QMessageBox.warning(
                    self, '部分图片没导入成功',
                    '成功 %d 张，失败 %d 张\n\n%s' % (
                        len(ok_names), len(fails),
                        '\n'.join('%s：%s' % (f, why) for f, why in fails[:8])))

        self.lbl_info.setText('正在导入 %d 张图片 …' % len(paths))
        self._start(work, done)

    def on_import_pack(self):
        path, _f = QtWidgets.QFileDialog.getOpenFileName(self, '选图标包压缩文件', '', '图标包 (*.zip)')
        if not path:
            return

        def work(log=None):
            return packs.import_pack(path, log=log)

        def done(name):
            self._end()
            if not name:
                err = getattr(getattr(self, '_job', None), 'error', '') or ''
                QtWidgets.QMessageBox.critical(
                    self, '导入失败',
                    err or '压缩包结构不对：应当有一个顶层文件夹，文件夹名就是包名')
                return
            self._cache.clear()
            self.refresh(select=name)

        self.lbl_info.setText('正在导入压缩包 …')
        self._start(work, done)

    def on_export(self):
        name = self._picked_name()
        if not name:
            return
        path, _f = QtWidgets.QFileDialog.getSaveFileName(
            self, '导出图标包', '%s.zip' % name, '压缩包 (*.zip)')
        if not path:
            return
        try:
            packs.export_pack(name, path)
        except OSError as exc:
            QtWidgets.QMessageBox.critical(self, '导出失败', str(exc))
            return
        QtWidgets.QMessageBox.information(self, '导出完成', '已保存到：\n%s' % path)

    def on_delete(self):
        name = self._picked_name()
        if not name:
            return
        ok = QtWidgets.QMessageBox.question(
            self, '删除图标包',
            '删除「%s」？里面的图标文件会一起删掉，删了找不回来。' % name)
        if ok != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        packs.delete_pack(name)
        self._cache.clear()
        self.refresh()

    def on_generate(self):
        menu = QtWidgets.QMenu(self)
        acts = {}
        for key, label, desc in libs.STYLES:
            a = menu.addAction('%s —— %s' % (label, desc))
            acts[a] = [key]
        menu.addSeparator()
        a_all = menu.addAction('四套一起生成')
        acts[a_all] = [k for k, _n, _d in libs.STYLES]
        chosen = menu.exec(self.btn_gen.mapToGlobal(QtCore.QPoint(0, self.btn_gen.height())))
        if chosen is None:
            return
        keys = acts.get(chosen, [])

        def work(log=None):
            last = ''
            for k in keys:
                last, count = libs.build_library(k, log=log, overwrite=True)
                log('「%s」已生成 %d 个图标' % (last, count))
            return last

        def done(name):
            self._end()
            self._cache.clear()
            if name:
                self.refresh(select=name)

        self.lbl_info.setText('正在生成图标库 …')
        self._start(work, done)

    def _picked_name(self):
        item = self.list.currentItem()
        return item.data(QtCore.Qt.ItemDataRole.UserRole) if item else ''

    def on_use(self):
        name = self._picked_name()
        if not name:
            QtWidgets.QMessageBox.information(self, '提示', '先选中一套图标库')
            return
        self.picked = name
        self.accept()
