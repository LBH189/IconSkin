# -*- coding: utf-8 -*-
"""换鼠标指针的往返测试：识别 → 写注册表 → 读回 → 还原"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from iconskin import cursors                                  # noqa: E402

folder = os.path.join(os.environ['TEMP'], 'curtest', '鼠标', 'Hollow Knight & Game Arrow Cursor')
before = cursors.read_current()
print('换之前：', cursors.scheme_name() or '(没有方案名)', len(before), '个位置')

mapping, unknown = cursors.scan_folder(folder)
print('认出：', {k: os.path.basename(v) for k, v in mapping.items()})
print('没认出：', [os.path.basename(p) for p in unknown])

cursors.backup_current()
stored = cursors.stash_files(mapping, 'HollowKnight')
print('存进程序目录：', {k: os.path.basename(v) for k, v in stored.items()},
      '| 文件都在：', all(os.path.exists(v) for v in stored.values()))
n = cursors.apply_mapping(stored, 'Hollow Knight')
after = cursors.read_current()
print('写了 %d 个位置；读回 Arrow =' % n, after.get('Arrow'))
print('方案名：', cursors.scheme_name())

cursors.restore_backup()
back = cursors.read_current()
same = {k: v for k, v in back.items()}
print('回到换之前，Arrow =', same.get('Arrow'), '| 和原来一致：',
      sorted(back.items(), key=lambda kv: kv[0]) == sorted(before.items(), key=lambda kv: kv[0]))
