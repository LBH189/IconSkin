# -*- coding: utf-8 -*-
"""换鼠标指针（Windows 光标皮肤）

Windows 的光标方案存在 HKCU\\Control Panel\\Cursors：每个"位置"一个值，
存的是 .cur / .ani 的路径。改完值再喊一声 SPI_SETCURSORS，系统立刻换过来，
不用注销。这里只碰当前用户，不动系统级设置。
"""
import json
import os
import re
import time

from . import packs

CURSOR_KEY = r'Control Panel\Cursors'
SPI_SETCURSORS = 0x0057
SPIF_UPDATEINIFILE = 0x0001
SPIF_SENDCHANGE = 0x0002

# (注册表值名, 中文说明, 认文件时用的关键词)
SLOTS = [
    ('Arrow', '正常选择', ('arrow', 'normal', 'pointer', 'default', '正常', '箭头')),
    ('Help', '帮助选择', ('help', 'helpsel', '帮助')),
    ('AppStarting', '后台运行', ('working', 'appstarting', 'background', '后台')),
    ('Wait', '忙', ('busy', 'wait', 'thinking', '等待', '忙')),
    ('Crosshair', '精确选择', ('cross', 'crosshair', 'precision', 'precise', '精准', '十字')),
    ('IBeam', '文本选择', ('ibeam', 'text', 'beam', '文本', '输入')),
    ('NWPen', '手写', ('pen', 'nwpen', 'handwrite', '手写', '笔')),
    ('No', '不可用', ('unavail', 'no', 'forbidden', '禁止', '不可用')),
    ('SizeNS', '垂直调整', ('ns', 'vert', 'vertical', 'verres', 'vertres', 'size_ns', '上下')),
    ('SizeWE', '水平调整', ('ew', 'horz', 'horires', 'horzres', 'horizontal', 'size_we', '左右')),
    ('SizeNWSE', '对角线调整 1', ('nwse', 'diag1', 'diares1', 'diagres1', 'diagonal1', '对角1')),
    ('SizeNESW', '对角线调整 2', ('nesw', 'diag2', 'diares2', 'diagres2', 'diagonal2', '对角2')),
    ('SizeAll', '移动', ('move', 'sizeall', 'all', '移动')),
    ('UpArrow', '备用选择', ('up', 'alternate', 'uparrow', '备用')),
    ('Hand', '链接选择', ('link', 'hand', '链接', '手')),
    ('Pin', '位置选择', ('pin', 'location', '位置')),
    ('Person', '人员选择', ('person', 'people', '人员')),
]

EXTS = ('.cur', '.ani')

# Windows 自带的这套指针，就躺在 C:\Windows\Cursors 里。
# 注册表里没有值（也就是"Windows 默认"方案）时，按这些文件名去找，
# 找到就能在预览里画出来，不至于只写一句"系统内置"。
BUILTIN = {
    'Arrow': ('aero_arrow.cur', 'arrow_r.cur', 'arrow.cur'),
    'Help': ('aero_helpsel.cur', 'help_r.cur'),
    'AppStarting': ('aero_working.ani', 'lappstrt.cur'),
    'Wait': ('aero_busy.ani', 'wait_r.cur'),
    'Crosshair': ('aero_cross.cur', 'cross_r.cur'),
    'IBeam': ('aero_ibeam.cur', 'beam_r.cur'),
    'NWPen': ('aero_pen.cur', 'pen_r.cur'),
    'No': ('aero_unavail.cur', 'no_r.cur'),
    'SizeNS': ('aero_ns.cur',),
    'SizeWE': ('aero_ew.cur',),
    'SizeNWSE': ('aero_nwse.cur',),
    'SizeNESW': ('aero_nesw.cur',),
    'SizeAll': ('aero_move.cur',),
    'UpArrow': ('aero_up.cur', 'up_r.cur'),
    'Hand': ('aero_link.cur', 'link_i.cur'),
    'Pin': ('aero_pin.cur', 'pin_r.cur'),
    'Person': ('aero_person.cur', 'person_r.cur'),
}


def system_dir():
    return os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'Cursors')


def builtin_file(slot):
    """这个位置在"Windows 默认"方案下用的是哪个文件；找不到就返回空"""
    folder = system_dir()
    for name in BUILTIN.get(slot, ()):
        p = os.path.join(folder, name)
        if os.path.exists(p):
            return p
    return ''


def available_slots():
    """要处理的位置

    以前是「注册表里没这个值就不列出来」，结果一按"还原 Windows 默认"（值被删干净），
    关联选择 / 位置选择 / 人员选择三行就整排消失，表格从 17 行变 15 行。
    现在固定按 SLOTS 全列；这台机器上本来没有的值，写进去也只是多一条，
    系统不认的会自动忽略，不影响别的。
    """
    return list(SLOTS)


def read_current():
    """现在每个位置用的是哪个文件"""
    import winreg
    cur = {}
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSOR_KEY)
    try:
        for name, _label, _keys in SLOTS:
            try:
                v, _t = winreg.QueryValueEx(key, name)
            except OSError:
                continue
            cur[name] = os.path.expandvars(v or '')
    finally:
        key.Close()
    return cur


def scheme_name():
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSOR_KEY)
    except OSError:
        return ''
    try:
        try:
            return winreg.QueryValueEx(key, 'Scheme')[0]
        except OSError:
            return ''
    finally:
        key.Close()


def _refresh():
    """让 Windows 立刻重画光标

    只发 SPI_SETCURSORS 有时只改了注册表、屏幕上的指针还赖着旧的（看着就像"没还原"），
    所以再广播一次系统设置变更，让各窗口自己去重新取指针。
    """
    import ctypes
    u = ctypes.windll.user32
    u.SystemParametersInfoW(
        SPI_SETCURSORS, 0, None, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE)
    try:
        u.SendMessageTimeoutW(0xFFFF, 0x001A, 0, ctypes.c_wchar_p('Control Panel\\Cursors'),
                              0x0002, 500, None)
    except Exception:       # noqa: BLE001
        pass


def is_default():
    """当前方案是不是就是 Windows 默认（一个自定义位置都没有）"""
    cur = read_current()
    return not any(p and '\\cursors\\' not in p.lower() for p in cur.values())


def guess_slot(filename):
    """按文件名猜这是哪个位置用的光标"""
    stem = os.path.splitext(os.path.basename(filename))[0].lower()
    stem = re.sub(r'[^a-z0-9\u4e00-\u9fff]+', '', stem)
    best = None
    for name, _label, keys in SLOTS:
        for k in keys:
            if k in stem:
                if best is None or len(k) > best[0]:
                    best = (len(k), name)
                break
    if best:
        return best[1]
    # 一堆商店光标叫 xxx--cursor--xxx、xxx--pointer--xxx，没有别的词，就是普通箭头
    if 'cursor' in stem or 'pointer' in stem:
        return 'Arrow'
    return None


def scan_folder(folder):
    """一个文件夹里的光标，按文件名对到位置上

    返回 (mapping, 没认出来的)。同一个位置有多个文件（比如一套里带了好几种尺寸、
    或者 "Bonus" 子里还有变体）时只留第一个，多的直接忽略，不算"没认出来"。
    """
    mapping, unknown = {}, []
    names = available_slots()
    valid = {n for n, _l, _k in names}
    files = []
    for root, _dirs, fns in os.walk(folder):
        for fn in fns:
            if fn.lower().endswith(EXTS):
                files.append(os.path.join(root, fn))
    for p in sorted(files):
        slot = guess_slot(p)
        if not slot:
            unknown.append(p)
            continue
        if slot in valid and slot not in mapping:
            mapping[slot] = p
    return mapping, unknown


def cursors_dir():
    p = os.path.join(packs.data_root(), 'cursors')
    os.makedirs(p, exist_ok=True)
    return p


def stash(folder):
    """把一整套光标复制进程序自己的 cursors 目录，原文件夹删了也不影响使用"""
    sub = os.path.join(cursors_dir(), re.sub(r'[^\w\u4e00-\u9fff]+', '_', os.path.basename(
        folder.rstrip('\\/'))) or '光标')
    os.makedirs(sub, exist_ok=True)
    mapping, unknown = scan_folder(folder)
    out = {}
    for slot, src in mapping.items():
        dst = os.path.join(sub, os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dst):
            with open(src, 'rb') as fi, open(dst, 'wb') as fo:
                fo.write(fi.read())
        out[slot] = dst
    return out, unknown


def stash_files(mapping, name='我选的'):
    """把选中的光标复制一份进程序自己的 cursors 目录，原文件夹挪走也不影响"""
    sub = os.path.join(cursors_dir(), re.sub(r'[^\w\u4e00-\u9fff]+', '_', name) or '光标')
    os.makedirs(sub, exist_ok=True)
    out = {}
    for slot, src in mapping.items():
        dst = os.path.join(sub, os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dst):
            with open(src, 'rb') as fi, open(dst, 'wb') as fo:
                fo.write(fi.read())
        out[slot] = dst
    return out


def backup_current():
    """换之前先记下现在用的是哪套，好一键回去；文件也复制一份，免得原文件夹被挪走"""
    cur = read_current()
    kept = {}
    if cur:
        sub = os.path.join(cursors_dir(), '_换之前')
        os.makedirs(sub, exist_ok=True)
        for slot, p in cur.items():
            if p and os.path.exists(p):
                dst = os.path.join(sub, os.path.basename(p))
                try:
                    if os.path.abspath(p) != os.path.abspath(dst):
                        with open(p, 'rb') as fi, open(dst, 'wb') as fo:
                            fo.write(fi.read())
                    kept[slot] = dst
                except OSError:
                    kept[slot] = p
            elif p:
                kept[slot] = p
    data = {'time': time.strftime('%Y-%m-%d %H:%M:%S'),
            'scheme': scheme_name(), 'icons': kept, 'raw': cur}
    p = os.path.join(cursors_dir(), '换之前.json')
    with open(p, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    return p


def last_backup():
    p = os.path.join(cursors_dir(), '换之前.json')
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def apply_mapping(mapping, name='我的光标'):
    """把 mapping（位置 → .cur/.ani 路径）写进注册表并立刻生效，返回写了几个"""
    import winreg
    for slot, path in mapping.items():
        if not os.path.exists(path):
            raise FileNotFoundError('找不到光标文件：%s' % path)
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSOR_KEY, 0, winreg.KEY_SET_VALUE)
    written = 0
    try:
        for slot, path in mapping.items():
            winreg.SetValueEx(key, slot, 0, winreg.REG_EXPAND_SZ, path)
            written += 1
        winreg.SetValueEx(key, 'Scheme', 0, winreg.REG_SZ, name or '我的光标')
        winreg.SetValueEx(key, 'Scheme Source', 0, winreg.REG_DWORD, 2)
    finally:
        key.Close()
    _refresh()
    return written


def restore_default():
    """回到 Windows 自带方案：清掉这些值，Scheme 归为系统默认；返回清掉几个位置"""
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSOR_KEY, 0, winreg.KEY_ALL_ACCESS)
    cleared = 0
    try:
        for name, _label, _keys in SLOTS:
            try:
                winreg.DeleteValue(key, name)
                cleared += 1
            except OSError:
                pass
        winreg.SetValueEx(key, 'Scheme', 0, winreg.REG_SZ, 'Windows 默认')
        winreg.SetValueEx(key, 'Scheme Source', 0, winreg.REG_DWORD, 1)
    finally:
        key.Close()
    _refresh()
    return cleared


def restore_backup():
    """回到换之前那套（读 换之前.json）"""
    data = last_backup()
    if not data:
        raise RuntimeError('没有找到上一次的记录')
    mapping = {k: v for k, v in (data.get('icons') or {}).items() if v and os.path.exists(v)}
    if not mapping:
        restore_default()
        return 0
    return apply_mapping(mapping, data.get('scheme') or '上次那套')


def list_local_sets():
    """程序里已经存下来的光标套（cursors 目录下的子目录）"""
    base = cursors_dir()
    out = []
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isdir(p):
            files = [f for f in os.listdir(p) if f.lower().endswith(EXTS)]
            if files:
                out.append((name, p, len(files)))
    return out
