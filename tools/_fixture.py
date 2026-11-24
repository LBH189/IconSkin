# -*- coding: utf-8 -*-
"""自检用：程序已经不带现成图标包了，测试跑之前先让某一项「自己换过图」。

custom 里已经有 ico 就直接用；没有就从程序自带的系统图标抄一张过去。
"""
import os
import shutil
import time

from iconskin import packs

from PySide6 import QtWidgets


def wait_for(cond, timeout=3000):
    """等一个界面上的变化落地

    图标墙刷新已经挪到后台线程了，调用之后要一边转事件循环一边等，不能再
    假设「函数返回时界面就更新完了」。
    """
    deadline = time.time() + timeout / 1000.0
    while time.time() < deadline:
        QtWidgets.QApplication.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    QtWidgets.QApplication.processEvents()
    return bool(cond())


def _sample_ico():
    """随便找一张能用的 ico 当样本"""
    d = packs.custom_dir()
    for f in sorted(os.listdir(d)):
        if f.lower().endswith('.ico'):
            return os.path.join(d, f)
    for f in sorted(os.listdir(packs.asset_path('sysicons'))):
        if f.lower().endswith('.ico'):
            return packs.asset_path(os.path.join('sysicons', f))
    return ''


def ensure_custom(targets, name=None):
    """保证有一项目己换过图标，返回那一项的名字（图标名）"""
    name = name or '微信'
    for t in targets:
        if t.kind == 'system':
            continue
        path = packs.custom_icon_path(t)
        if path and os.path.exists(path):
            return t.icon_name
    src = _sample_ico()
    if not src:
        raise RuntimeError('找不到可当样本的 ico')
    for t in targets:
        if t.kind == 'system' or t.icon_name != name:
            continue
        shutil.copy2(src, packs.custom_icon_path(t))
        return t.icon_name
    for t in targets:
        if t.kind == 'system':
            continue
        shutil.copy2(src, packs.custom_icon_path(t))
        return t.icon_name
    raise RuntimeError('没有可换图的目标')
