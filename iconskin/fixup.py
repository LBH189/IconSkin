# -*- coding: utf-8 -*-
"""一键修复「白纸图标」：找到图标丢失 / 序号越界 / 程序无图标资源的目标，
能修的自动修，修不了的明说；再清掉系统的图标缓存让桌面重新取图。"""
import glob
import os
import subprocess
import time

from . import core
from . import packs
from . import targets as T

ICON_CACHE_NAMES = ('iconcache_*.db', 'thumbcache_*.db', 'IconCache.db')


# ---------- 小工具 ----------
def split_icon_loc(loc):
    """'C:\\a\\b.ico,0' -> ('C:\\a\\b.ico', 0)"""
    loc = (loc or '').strip()
    if not loc:
        return '', 0
    if ',' in loc:
        path, _, idx = loc.rpartition(',')
        try:
            return path.strip(), int(idx)
        except ValueError:
            return loc, 0
    return loc, 0


def ico_count(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return len(im.ico.sizes())
    except Exception:
        return 0


# ---------- 诊断 ----------
def diagnose(t):
    """返回 (问题代码, 说明)。'ok' 表示没问题。"""
    cur = (t.extra.get('current', '') or '').strip()
    lnk_file = t.extra.get('file', '')

    if t.kind == 'desktop' and lnk_file and not os.path.exists(lnk_file):
        return 'lnk_missing', '快捷方式文件本身不见了'

    if t.kind == 'dock' and cur and T.strip_icon_index(cur) != cur:
        # Nexus 的 IconPath 是纯文件路径，带了「,0」会找不到文件 → 白纸图标
        return 'icon_suffix', '图标路径多写了「,0」，Nexus 认不出这个文件'

    if t.extra.get('system'):
        # 开始菜单 / 回收站：图标是 Nexus 自己画的，没有 exe 可读
        if cur:
            path, _idx = split_icon_loc(cur)
            if path and not os.path.exists(path):
                return 'icon_missing', '图标文件丢了：%s' % os.path.basename(path)
            return 'ok', ''
        return 'no_exe_icon', '系统项，图标由 Nexus 自己画'

    if t.kind == 'system':
        # 桌面系统图标（注册表那五项）：没写值就是系统默认，不算白图标
        if cur:
            path, _idx = split_icon_loc(cur)
            if path and not os.path.exists(path):
                return 'icon_missing', '图标文件丢了：%s' % os.path.basename(path)
        return 'ok', ''

    src = T.icon_source(t.path) if t.path else ''

    if cur:
        path, idx = split_icon_loc(cur)
        if path and not os.path.exists(path):
            return 'icon_missing', '图标文件丢了：%s' % os.path.basename(path)
        if path.lower().endswith('.ico'):
            cnt = ico_count(path)
            if cnt and idx >= cnt:
                return 'icon_index', '图标序号越界（%s 只有 %d 张）' % (os.path.basename(path), cnt)
    if not src or not os.path.exists(src):
        if t.path and t.path.lower().endswith('.lnk'):
            return 'target_missing', '快捷方式指向的程序不存在（多半是网址或商店应用）'
        return 'target_missing', '程序文件不存在（软件被移动或卸载了）'

    if not cur:
        img, _note = core.extract_best_icon(src)
        if img is None:
            return 'no_exe_icon', '程序里没有图标资源，得自己拖张图进去'

    return 'ok', ''


def scan_issues(targets, log=None):
    """列出所有会显示成白纸/默认图标的目标"""
    log = log or (lambda msg: None)
    issues = []
    for t in targets:
        code, msg = diagnose(t)
        if code != 'ok':
            issues.append({'target': t, 'code': code, 'msg': msg})
            log('[问题] %s：%s' % (t.label, msg))
    return issues


# ---------- 修复 ----------
def _custom_icon_for(t, groups):
    """这一项（或同一程序的别的入口）自己换过的那张图"""
    ico = packs.custom_icon(t)
    if ico:
        return ico
    key = T.exe_key(t)
    for other in (groups.get(key) or []):
        ico = packs.custom_icon(other)
        if ico:
            return ico
    return None


def repair(targets, log=None, restart=True, clear_cache=True):
    """修掉所有能修的图标问题，然后清缓存。返回统计 dict"""
    log = log or (lambda msg: None)
    groups = T.link_groups(targets)

    dock_pairs, lnk_pairs, sys_pairs = [], [], []
    fixed, unresolved = [], []

    for t in targets:
        code, msg = diagnose(t)
        if code == 'ok':
            continue
        if t.kind == 'system':
            ico = T.system_icon_path(t)
        else:
            ico = _custom_icon_for(t, groups)

        # 自己换过图时，无论目标有没有可读程序都能修
        # （网址快捷方式、商店应用就是这种：没有 exe 可读，只能靠自己那张图）
        if code in ('icon_missing', 'icon_index', 'no_exe_icon', 'icon_suffix') or (
                code == 'target_missing' and ico):
            if t.kind == 'dock':
                # 停靠栏只认纯文件路径，绝不能带「,0」；回收站还得塞一张真垃圾桶图
                if ico:
                    new_loc = ico
                elif t.extra.get('system') == 'recycle':
                    new_loc = T.default_recycle_icon()
                else:
                    src = T.icon_source(t.path) if t.path else ''
                    new_loc = src if (src and os.path.exists(src)) else ''
            elif t.kind == 'desktop':
                if ico:
                    new_loc = ico + ',0'
                else:
                    # 快捷方式的 IconLocation 不能写空（WScript 会保留旧值），
                    # 改回程序自己的 exe，就等于用程序自带图标
                    src = T.icon_source(t.path) if t.path else ''
                    new_loc = (src + ',0') if (src and os.path.exists(src)) else ''
            else:
                new_loc = ico or ''
            if t.kind == 'dock':
                dock_pairs.append((t, new_loc))
            elif t.kind == 'system':
                sys_pairs.append((t, ico or ''))
            else:
                f = t.extra.get('file', '')
                if f:
                    lnk_pairs.append((f, new_loc))
            t.extra['current'] = new_loc
            fixed.append(t.label)
            log('[修复] %s：%s → %s' % (
                t.label, msg, '用你换的那张图' if ico else '恢复程序自带图标'))
        else:
            # 程序本身没了（网址快捷方式 / 商店应用 / 软件被卸载）：又没有图标可用
            hint = msg
            if code == 'target_missing':
                hint += ('；右键这一格拖一张图进来'
                         '就能换成真图标')
            unresolved.append((t.label, hint))
            log('[修不了] %s：%s' % (t.label, hint))

    if dock_pairs:
        log('正在关闭 Nexus 以便改写停靠栏图标 …')
        T.run_ps('Stop-Process -Name Nexus -Force -ErrorAction SilentlyContinue')
        time.sleep(2)
    for t, loc in dock_pairs:
        T.write_dock_icon(t, loc)
        t.status = '已修复'
    if lnk_pairs:
        # 公共桌面上的快捷方式普通权限写不动，跟「一键修改」一样走一次提权
        allowed, blocked = [], []
        for f, loc in lnk_pairs:
            (allowed if T.lnk_writable(f) else blocked).append((f, loc))
        failed = list((T.write_lnk_icons(allowed) if allowed else {}).get('failed') or [])
        if blocked:
            log('[提权] %d 个快捷方式在公共桌面，正在请求管理员权限（会弹一次 UAC）'
                % len(blocked))
            er = T.write_lnk_icons_elevated(blocked)
            failed += list(er.get('failed') or [])
            if er.get('denied'):
                log('[修不了] 没拿到管理员权限，这几项没改：%s'
                    % '、'.join(os.path.splitext(os.path.basename(f))[0] for f, _l in blocked))
        for f, why in failed[:8]:
            log('[修不了] %s：%s' % (os.path.basename(f), why))
    for t, loc in sys_pairs:
        try:
            T.write_system_icon(t, loc)
        except OSError as e:
            log('[修不了] 系统图标 · %s：%s' % (t.label, e))
    if dock_pairs:
        T.restart_nexus()
        log('Nexus 已重启')

    if clear_cache:
        cleared = clear_icon_cache(log=log, restart_explorer=restart)
    else:
        cleared = 0
    T.refresh_icon_cache()
    log('图标缓存：清理 %d 个文件%s' % (
        cleared, '，资源管理器已重启' if restart else ''))
    log('修复完成：修好 %d 项，另有 %d 项需要你处理' % (len(fixed), len(unresolved)))
    return {'fixed': fixed, 'unresolved': unresolved, 'cache_cleared': cleared}


def clear_icon_cache(log=None, restart_explorer=True):
    """删掉系统图标缓存；被占用时（可选）重启资源管理器后重试"""
    log = log or (lambda msg: None)
    dirs = []
    local = os.environ.get('LOCALAPPDATA', '')
    if local:
        dirs.append(os.path.join(local, 'Microsoft', 'Windows', 'Explorer'))
    profile = os.environ.get('USERPROFILE', '')
    if profile:
        dirs.append(os.path.join(profile, 'AppData', 'Local'))

    files = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for pat in ICON_CACHE_NAMES:
            files.extend(glob.glob(os.path.join(d, pat)))
    files = sorted(set(files))

    removed = 0
    failed = []
    for f in files:
        try:
            os.remove(f)
            removed += 1
        except OSError:
            failed.append(f)

    if failed and restart_explorer:
        log('缓存被资源管理器占用，正在重启资源管理器 …')
        subprocess.run('taskkill /f /im explorer.exe', shell=True,
                       creationflags=0x08000000)
        time.sleep(1)
        for f in failed:
            try:
                os.remove(f)
                removed += 1
            except OSError:
                pass
        subprocess.Popen('explorer.exe', shell=True, creationflags=0x08000000)
        time.sleep(1)

    try:
        ie4uinit = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'),
                                'System32', 'ie4uinit.exe')
        if os.path.exists(ie4uinit):
            subprocess.Popen([ie4uinit, '-show'], creationflags=0x08000000)
    except OSError:
        pass

    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x8000000, 0, None, None)
        ctypes.windll.shell32.SHChangeNotify(0x04000000, 0, None, None)
    except Exception:
        pass
    return removed
