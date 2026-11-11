# -*- coding: utf-8 -*-
"""后台任务线程：主窗口和图标库窗口共用。"""
import traceback

from PySide6 import QtCore


class Job(QtCore.QThread):
    """后台任务：fn(*args, log=callable) -> result"""
    log = QtCore.Signal(str)
    done = QtCore.Signal(object)

    def __init__(self, fn, *args):
        super().__init__()
        self.fn = fn
        self.args = args
        self.error = ''

    def run(self):
        result = None
        try:
            result = self.fn(*self.args, log=self.log.emit)
        except Exception as e:
            self.error = str(e)
            self.log.emit('出错：%s' % e)
            self.log.emit(traceback.format_exc())
        self.done.emit(result)
