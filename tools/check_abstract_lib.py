# -*- coding: utf-8 -*-
"""检查 libs.build_library('abstract') 这条界面路径也能生成整套抽象图标"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iconskin import libs, packs      # noqa: E402

name, ok = libs.build_library('abstract', source_pack='纯logo版', overwrite=True,
                              log=lambda m: print('  ', m))
print('包：%s，%d 个' % (name, ok))
print('verify:', packs.verify_pack(name))
