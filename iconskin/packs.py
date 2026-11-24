# -*- coding: utf-8 -*-
r"""本机自定义图标存放 + 备份/还原。

目录结构：
    <数据目录>\custom\<图标名>.ico      这一项自己换上的那张图
    <数据目录>\backups\图标备份-<时间>.json   写之前记下的原值
"""
import json
import os
import sys
import time

APP_NAME = 'IconSkin'

IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.bmp', '.webp', '.gif', '.tiff')


def is_image(path):
    return os.path.splitext(path)[1].lower() in IMAGE_EXTS


def data_root():
    """数据目录：优先程序所在目录，不可写时退到 %LOCALAPPDATA%"""
    env = os.environ.get('ICONSKIN_HOME')
    if env:
        return env
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    probe = os.path.join(base, 'custom')
    try:
        os.makedirs(probe, exist_ok=True)
        testfile = os.path.join(probe, '.write_test')
        with open(testfile, 'w') as fh:
            fh.write('ok')
        os.unlink(testfile)
        return base
    except OSError:
        fallback = os.path.join(os.environ.get('LOCALAPPDATA', base), APP_NAME)
        os.makedirs(fallback, exist_ok=True)
        return fallback


def backups_dir():
    p = os.path.join(data_root(), 'backups')
    os.makedirs(p, exist_ok=True)
    return p


def custom_dir():
    """每一项自己换上的图标放这里"""
    p = os.path.join(data_root(), 'custom')
    os.makedirs(p, exist_ok=True)
    return p


def _safe_name(name):
    bad = '<>:"/\\|?*'
    out = ''.join('_' if (ch in bad or ord(ch) < 32) else ch for ch in (name or '')).strip(' .')
    return out or 'icon'


def _strip_tail(name):
    """「剪映专业版.exe - 快捷方式」这种名字去掉尾巴，存成「剪映专业版.ico」"""
    s = name or ''
    for tail in (' - 快捷方式', '- 快捷方式', ' 快捷方式', '.lnk', '.exe'):
        if s.lower().endswith(tail.lower()):
            s = s[:len(s) - len(tail)]
    return s.strip() or s


def custom_icon_stem(target):
    return _safe_name(_strip_tail(target.icon_name))


def custom_icon_path(target):
    return os.path.join(custom_dir(), custom_icon_stem(target) + '.ico')


def custom_icon(target):
    p = custom_icon_path(target)
    return p if os.path.exists(p) else None


def custom_icons():
    """custom 目录里现有的图标：{图标名: 绝对路径}"""
    d = custom_dir()
    return {os.path.splitext(f)[0]: os.path.join(d, f)
            for f in os.listdir(d) if f.lower().endswith('.ico')}


def _meipass():
    return getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))


def asset_path(name):
    """程序自带资源（图标等）"""
    if getattr(sys, 'frozen', False):
        return os.path.join(_meipass(), 'assets', name)
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'assets', name)


# ==================== 备份 / 还原 ====================
def _earliest_values():
    """把历史备份按时间从早到晚读一遍，同一个目标只留最早记下的那个值。

    否则连点两次「应用」，第二份备份记的就是已经改过的图标，
    「还原原图标」只会回到上一次应用的样子，回不到最初。
    """
    earliest = {'dock': {}, 'desktop': {}, 'system': {}}
    d = backups_dir()
    files = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith('.json')),
                   key=os.path.getmtime)
    for p in files:
        try:
            with open(p, encoding='utf-8') as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        for kind in ('dock', 'desktop', 'system'):
            for k, v in (data.get(kind) or {}).items():
                earliest[kind].setdefault(k, v)
    return earliest


def backup(targets):
    """记录每个目标的原始图标设置，返回备份文件路径"""
    stamp = time.strftime('%Y%m%d-%H%M%S')
    path = os.path.join(backups_dir(), '图标备份-%s.json' % stamp)
    early = _earliest_values()
    data = {
        'time': time.strftime('%Y-%m-%d %H:%M:%S'),
        'dock': {},      # 'dock:1:3' -> 原图标路径
        'desktop': {},   # 'D:\ps\豆包.lnk' -> 原 IconLocation
        'system': {},    # 'system:thispc' -> 原 DefaultIcon 值
    }
    for t in targets:
        if t.kind == 'dock':
            data['dock'][t.key] = early['dock'].get(t.key, t.extra.get('current', ''))
        elif t.kind == 'system':
            data['system'][t.key] = early['system'].get(t.key, t.extra.get('current', ''))
        else:
            f = t.extra.get('file', '')
            data['desktop'][f] = early['desktop'].get(f, t.extra.get('current', ''))
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return path


def restore(backup_file, targets, dock_writer, lnk_writer):
    """把备份里的图标写回去；dock_writer(target, icon) / lnk_writer([(file, icon)])"""
    from . import targets as tmod
    with open(backup_file, 'r', encoding='utf-8') as fh:
        data = json.load(fh)
    dock_items = data.get('dock', {})
    desk_items = data.get('desktop', {})
    sys_items = data.get('system', {})

    idx = {t.key: t for t in targets}
    for key, icon in dock_items.items():
        t = idx.get(key)
        if t is not None:
            dock_writer(t, icon or '')

    for key, icon in sys_items.items():
        t = idx.get(key)
        if t is not None:
            tmod.write_system_icon(t, icon or '')

    pairs = []
    by_file = {t.extra.get('file', ''): t for t in targets if t.kind == 'desktop'}
    for f, icon in desk_items.items():
        if not os.path.exists(f):
            continue
        if icon:
            pairs.append((f, icon))
            continue
        # IconLocation 原本是空的（原样写空值 WScript 清不掉），改写成「程序路径,0」
        t = by_file.get(f)
        exe = (t.path if t else '') or ''
        if not exe.lower().endswith(('.exe', '.dll')):
            exe = ''
        pairs.append((f, (exe + ',0') if exe else ',0'))
    if pairs:
        lnk_writer(pairs)
    tmod.refresh_icon_cache()
