# -*- coding: utf-8 -*-
"""把本机自换的图标写到 Nexus 停靠栏和桌面快捷方式上。

同一个程序在停靠栏和桌面上叫法常常不同（停靠栏叫「微信」，快捷方式叫「Weixin」），
这里按 exe 路径自动对接：组里任意一个入口换过图，整组共用同一张。
"""
import os
import time

from . import packs
from . import targets as T


def icon_for(target, groups):
    """这一项该用哪张图：自己换过 → 同程序别的入口换过的 → 程序自带的"""
    custom = packs.custom_icon(target)
    if custom:
        return custom
    if target.kind == 'system':
        return T.system_icon_path(target)
    key = T.exe_key(target)
    for other in (groups.get(key) or []):
        if other is target:
            continue
        custom = packs.custom_icon(other)
        if custom:
            return custom
    return ''


def apply_custom(items, only_keys=None, log=None, restart=True, backup_first=True):
    """只写「自己换过图」的那些项，没换过的原样不动。

    items: Target 列表；only_keys: 只处理这些 key（None=全部）
    """
    log = log or (lambda msg: None)
    picked = [t for t in items if only_keys is None or t.key in only_keys]
    groups = T.link_groups(items)
    dock_pairs, lnk_pairs, sys_pairs, missing = [], [], [], []

    for t in picked:
        ico = icon_for(t, groups)
        if not ico:
            missing.append(t.label)
            continue
        if t.kind == 'dock':
            dock_pairs.append((t, ico))
        elif t.kind == 'system':
            sys_pairs.append((t, ico))
        else:
            f = t.extra.get('file', '')
            if f:
                lnk_pairs.append((f, ico + ',0'))

    if not (dock_pairs or lnk_pairs or sys_pairs):
        return {'applied': 0, 'missing': missing, 'backup': '', 'dock': 0, 'lnk': 0,
                'sys': 0, 'linked': 0, 'unverified': [], 'lnk_failed': [],
                'lnk_denied': 0, 'lnk_denied_labels': []}

    backup_path = ''
    if backup_first:
        written = [t for t, _i in dock_pairs] + [t for t, _i in sys_pairs]
        files = {f for f, _i in lnk_pairs}
        written += [t for t in picked if t.extra.get('file') in files]
        backup_path = packs.backup(written)
        log('已备份原图标：%s' % os.path.basename(backup_path))

    # 先把 Nexus 的 exe 位置记下来：进程一关，再问「在哪」就没人答了
    nexus_exe = T.nexus_path() if (dock_pairs and restart) else ''
    if dock_pairs and restart:
        if nexus_exe:
            log('正在关闭 Nexus …')
            T.run_ps('Stop-Process -Name Nexus -Force -ErrorAction SilentlyContinue')
            time.sleep(2)
        else:
            log('[警告] 没找到 Nexus.exe，这次不关它：图标要等 Nexus 下次自己启动才刷新')

    for t, ico in dock_pairs:
        T.write_dock_icon(t, ico)
        t.extra['current'] = ico      # 状态列当场跟着变，不用等重新扫描
        t.status = '已应用'
        t.applied = True
        log('停靠栏 · %s → %s' % (t.label, os.path.basename(ico)))
        # 回收站例外：Nexus 不看 IconPath，画的是主题里的 WsTrashES/FS.png
        if t.extra.get('system') == 'recycle':
            png = os.path.splitext(ico)[0] + '.png'
            if os.path.exists(png) and T.write_theme_trash(png):
                log('停靠栏 · 回收站 → 主题位图 %s（%s）'
                    % (os.path.basename(png), os.path.basename(T.theme_trash_dir())))
            else:
                log('[警告] 回收站的主题位图没写进去，停靠栏仍会显示旧桶')

    # 写完回读一遍：注册表里没落住就当场报出来，别让 UI 装作成功
    unverified = []
    for t, ico in dock_pairs:
        back = T.read_dock_icon(t)
        if os.path.normcase(back or '') != os.path.normcase(ico):
            unverified.append(t.label)
            log('[警告] %s 没写进注册表（回读为「%s」）' % (t.label, back))

    lnk_failed = []
    lnk_ok = 0
    denied_labels = []

    # 系统图标（此电脑 / 回收站 / 网络 / 用户文件夹 / 文件夹）走 HKCU 注册表
    sys_ok = 0
    for t, ico in sys_pairs:
        try:
            T.write_system_icon(t, ico)
        except OSError as e:
            log('[失败] 系统图标 · %s：%s' % (t.label, e))
            continue
        back = T.read_system_icon(t)
        if os.path.normcase(back or '') != os.path.normcase(ico):
            unverified.append(t.label)
            log('[警告] 系统图标 · %s 没写进注册表（回读为「%s」）' % (t.label, back))
            continue
        sys_ok += 1
        t.status = '已应用'
        t.applied = True
        log('系统图标 · %s → %s' % (t.label, os.path.basename(ico)))
    if sys_pairs:
        log('系统图标共写 %d 项；桌面要按 F5 或等几秒才刷新（文件夹图标在部分 Windows 11 上会被系统忽略）'
            % sys_ok)
    if lnk_pairs:
        # 先分流：公共桌面上那些快捷方式普通权限写不了，普通权限那轮先跳过
        allowed, blocked = [], []
        for f, loc in lnk_pairs:
            (allowed if T.lnk_writable(f) else blocked).append((f, loc))
        wr = T.write_lnk_icons(allowed) if allowed else {'ok': [], 'failed': []}
        ok_files = list(wr.get('ok') or [])
        lnk_failed = list(wr.get('failed') or [])
        if blocked:
            # 公共桌面：弹一次 UAC，以管理员身份重跑一次写入
            log('[提权] %d 个快捷方式在公共桌面，普通权限改不动，正在请求管理员权限（会弹一次 UAC）：%s'
                % (len(blocked),
                   '、'.join(os.path.splitext(os.path.basename(f))[0] for f, _l in blocked[:8])))
            er = T.write_lnk_icons_elevated(blocked)
            ok_files += list(er.get('ok') or [])
            lnk_failed += list(er.get('failed') or [])
            if er.get('denied'):
                log('[跳过] 没拿到管理员权限，这几项没改：%s'
                    % '、'.join(os.path.splitext(os.path.basename(f))[0] for f, _l in blocked[:8]))
                denied_labels = [os.path.splitext(os.path.basename(f))[0] for f, _l in blocked]
            else:
                ok_blocked = {os.path.normcase(f) for f in (er.get('ok') or [])}
                denied_labels = [os.path.splitext(os.path.basename(f))[0]
                                 for f, _l in blocked
                                 if os.path.normcase(f) not in ok_blocked]
                if ok_blocked:
                    log('已用管理员权限写入 %d 个公共桌面快捷方式' % len(ok_blocked))
        lnk_ok = len(ok_files)
        log('桌面快捷方式 %d 个' % lnk_ok)
        for f, why in lnk_failed[:8]:
            log('[失败] %s：%s' % (os.path.basename(f), why))
        if len(lnk_failed) > 8:
            log('…另有 %d 个没写成' % (len(lnk_failed) - 8))
        ok_set = {os.path.normcase(f) for f in ok_files}
        loc_by_file = {os.path.normcase(f): loc for f, loc in lnk_pairs}
        for t in picked:
            if (t.kind == 'desktop'
                    and os.path.normcase(t.extra.get('file', '')) in ok_set):
                t.extra['current'] = loc_by_file.get(os.path.normcase(t.extra.get('file', '')), '')
                t.status = '已应用'
                t.applied = True

    if dock_pairs and restart and nexus_exe:
        log('正在重启 Nexus …')
        pid = T.restart_nexus(nexus_exe)
        if pid:
            log('Nexus 已重启（PID %s）' % pid)
        else:
            log('[警告] Nexus 没能自动重启，请手动开一下，图标才会刷新')

    T.refresh_icon_cache()
    log('已刷新图标缓存')
    if dock_pairs and not restart:
        log('停靠栏已写入，但按你的选择没重启 Nexus：图标要等 Nexus 下次启动才刷新')

    return {'applied': len(dock_pairs) + lnk_ok + sys_ok, 'missing': missing,
            'backup': backup_path, 'dock': len(dock_pairs), 'lnk': lnk_ok,
            'sys': sys_ok, 'linked': 0, 'unverified': unverified,
            'lnk_failed': lnk_failed,
            'lnk_denied': len(denied_labels), 'lnk_denied_labels': denied_labels}


def plan_apply(items, only_keys=None):
    """不写任何东西，先算出「这次会改哪些、哪些改不了」"""
    groups = T.link_groups(items)
    picked = [t for t in items if only_keys is None or t.key in only_keys]
    dock, lnk, missing, blocked, sys = [], [], [], [], []
    for t in picked:
        ico = icon_for(t, groups)
        if not ico:
            missing.append(t.label)
            continue
        base = os.path.basename(ico)
        if t.kind == 'dock':
            dock.append('%s  ←  %s' % (t.label, base))
            continue
        if t.kind == 'system':
            sys.append('%s  ←  %s' % (t.label, base))
            continue
        f = t.extra.get('file', '')
        if not f:
            continue
        if not T.lnk_writable(f):
            blocked.append(t.label)
            continue
        lnk.append('%s  ←  %s' % (t.label, base))
    return {'dock': dock, 'lnk': lnk, 'sys': sys, 'blocked': blocked, 'missing': missing,
            'total': len(dock) + len(lnk) + len(sys)}

def revert_one(target, log=None, restart=False):
    """把这一项换回程序自带的图标

    不是把备份里记着的旧值写回去：停靠栏和快捷方式清掉自定义图标，退回目标程序
    自己的图标；系统图标删掉 HKCU 里那几条覆盖值，退回 Windows 默认的样子。
    """
    log = log or (lambda msg: None)
    exe = T.nexus_path() if (restart and target.kind == 'dock') else ''
    if target.kind == 'dock':
        loc = ''
        if target.extra.get('system') == 'recycle':
            # 回收站是 Nexus 的内部模块：IconPath 清空后它不画主题位图，
            # 直接出白纸图标，所以这里给它一张 Windows 自己的垃圾桶图
            loc = T.default_recycle_icon()
        T.write_dock_icon(target, loc)
        back = T.read_dock_icon(target)
        if (back or '').strip() != (loc or '').strip():
            raise RuntimeError('注册表回读不一致（回读为「%s」）' % back)
        if target.extra.get('system') == 'recycle':
            if T.restore_theme_trash():
                log('[还原] 回收站的主题位图已换回原图')
            else:
                log('[还原] 没找到回收站原图备份，主题位图没动')
        target.applied = False
        if restart and target.status != '未处理':
            T.restart_nexus(exe)
        log('[还原] 停靠栏 · %s → 程序自带图标' % target.label)
        return ''
    if target.kind == 'system':
        T.write_system_icon(target, '')
        back = T.read_system_icon(target)
        if (back or '').strip():
            raise RuntimeError('注册表回读不一致（回读为「%s」）' % back)
        target.applied = False
        T.refresh_icon_cache()
        log('[还原] 系统图标 · %s → Windows 默认图标' % target.label)
        return ''
    f = target.extra.get('file', '')
    if not f:
        raise RuntimeError('这条快捷方式没有记录文件路径')
    wr = T.write_lnk_icons([(f, '')])
    if wr.get('failed'):
        raise RuntimeError(wr['failed'][0][1])
    target.applied = False
    log('[还原] %s → 程序自带图标' % target.label)
    return ''


def revert(items, log=None):
    """把停靠栏、桌面和系统图标全换回程序自带的样子"""
    log = log or (lambda msg: None)
    exe = T.nexus_path()
    log('正在关闭 Nexus …')
    T.run_ps('Stop-Process -Name Nexus -Force -ErrorAction SilentlyContinue')
    time.sleep(2)
    failed = []
    for t in items:
        try:
            revert_one(t, log=log)
        except Exception as e:          # noqa: BLE001
            failed.append(t.label)
            log('[失败] %s：%s' % (t.label, e))
    T.restart_nexus(exe)
    log('已还原成程序自带图标')
    return failed

