# -*- coding: utf-8 -*-
"""目标扫描：Nexus 停靠栏项目、桌面快捷方式。"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg

DOCK_KEY = r'Software\WinSTEP2000\NeXuS\Docks'

# 自检用：这一轮一共起了多少次 PowerShell（一次进程就是一秒上下，卡不卡全看这个数）
PS_CALLS = [0]


class Target:
    """一个可替换图标的条目"""

    def __init__(self, key, label, kind, path='', icon_name=None, extra=None):
        self.key = key              # 唯一标识：dock:1:3 / lnk:D:\ps\豆包.lnk
        self.label = label          # 显示名
        self.kind = kind            # 'dock' / 'desktop'
        self.path = path            # exe 或 lnk 路径（用来取原图标）
        self.icon_name = icon_name or label
        self.extra = extra or {}    # dock 序号等
        self.status = '未处理'
        self.applied = False        # 本次运行里是否已经写进系统（用于三态显示）
        self.writable = True        # 桌面快捷方式是否可写（扫描时探测）

    def __repr__(self):
        return '<%s %s>' % (self.kind, self.label)


# ---------- PowerShell 辅助 ----------
_PS_EXE = None


def _ps_exe():
    """定位 powershell.exe：PATH 里找不到时退回 System32 固定路径。

    有的机器 / 精简系统 PATH 里没有 System32，直接 subprocess 传 'powershell'
    会抛 FileNotFoundError，这里先解析成绝对路径。
    """
    global _PS_EXE
    if _PS_EXE:
        return _PS_EXE
    cand = shutil.which('powershell') or shutil.which('powershell.exe')
    if not cand:
        for env in ('SystemRoot', 'windir'):
            root = os.environ.get(env)
            if root:
                p = os.path.join(root, r'System32\WindowsPowerShell\v1.0\powershell.exe')
                if os.path.exists(p):
                    cand = p
                    break
    _PS_EXE = cand or 'powershell'
    return _PS_EXE


def run_ps(script, timeout=30):
    """执行 PowerShell 脚本，返回 stdout（编码自适应）

    脚本要存成带 BOM 的 UTF-8：PowerShell 5.1 读无 BOM 的 .ps1 会把中文变成乱码，
    含中文路径的脚本会静默失效。
    """
    tmp = tempfile.NamedTemporaryFile('w', suffix='.ps1', delete=False, encoding='utf-8-sig')
    tmp.write(script)
    tmp.close()
    PS_CALLS[0] += 1
    out = tempfile.NamedTemporaryFile('wb', suffix='.txt', delete=False)
    out.close()
    cmd = [_ps_exe(), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', tmp.name]
    try:
        with open(out.name, 'wb') as fh:
            subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout,
                           creationflags=0x08000000)
        with open(out.name, 'rb') as fh:
            raw = fh.read()
        return _decode(raw)
    finally:
        for p in (tmp.name, out.name):
            try:
                os.unlink(p)
            except OSError:
                pass


def _decode(raw):
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return raw.decode('utf-16', 'replace')
    for enc in ('utf-8', 'gbk', 'utf-16'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', 'replace')


# ---------- 快捷方式解析 ----------
_LNK_CACHE = {}


def resolve_lnk(path):
    """把 .lnk 解析成它真正指向的程序；解析不到就原样返回"""
    if not path or not path.lower().endswith('.lnk'):
        return path
    if path in _LNK_CACHE:
        return _LNK_CACHE[path]
    data_file = os.path.join(os.environ.get('TEMP', tempfile.gettempdir()),
                             'iconskin_resolve.json')
    out_file = os.path.join(os.environ.get('TEMP', tempfile.gettempdir()),
                            'iconskin_resolve.txt')
    with open(data_file, 'w', encoding='utf-8') as fh:
        json.dump({'file': path}, fh, ensure_ascii=False)
    script = '''
$j = Get-Content -LiteralPath '{0}' -Raw -Encoding UTF8 | ConvertFrom-Json
$f = $j.file
$t = ''
if (Test-Path -LiteralPath $f) {{
  $sh = New-Object -ComObject WScript.Shell
  $s = $sh.CreateShortcut($f)
  if ($s.TargetPath) {{ $t = $s.TargetPath }}
}}
Set-Content -LiteralPath '{1}' -Value $t -Encoding UTF8
'''.format(data_file, out_file)
    target = ''
    try:
        run_ps(script)
        if os.path.exists(out_file):
            with open(out_file, 'r', encoding='utf-8-sig', errors='replace') as fh:
                target = fh.read().strip()
    except Exception:
        target = ''
    finally:
        for f in (out_file, data_file):
            try:
                os.unlink(f)
            except OSError:
                pass
    if target and os.path.exists(target):
        _LNK_CACHE[path] = target
        return target
    _LNK_CACHE[path] = path
    return path


def resolve_lnks(paths):
    """一次 PowerShell 把一批快捷方式指向的程序解析出来，结果进缓存

    一个个 resolve_lnk 是每次启动一个 PowerShell，二三十个快捷方式就是十几秒；
    这里跟 read_lnk_icons 走同一套批量办法。
    """
    todo = []
    for p in (paths or []):
        if p and p.lower().endswith('.lnk') and p not in _LNK_CACHE:
            todo.append(p)
    if not todo:
        return {}
    tag = '%s_%s' % (os.getpid(), int(time.time() * 1000))
    data_file = os.path.join(tempfile.gettempdir(), 'iconskin_targets_%s.json' % tag)
    out_file = os.path.join(tempfile.gettempdir(), 'iconskin_targets_%s_out.json' % tag)
    with open(data_file, 'w', encoding='utf-8') as fh:
        json.dump(todo, fh, ensure_ascii=False)
    script = r'''
$j = Get-Content -LiteralPath '{0}' -Raw -Encoding UTF8 | ConvertFrom-Json
$sh = New-Object -ComObject WScript.Shell
$o = @{{}}
foreach ($f in $j) {{
  try {{
    if (Test-Path -LiteralPath $f) {{
      $s = $sh.CreateShortcut($f)
      if ($s.TargetPath) {{ $o[$f] = [string]$s.TargetPath }}
    }}
  }} catch {{ }}
}}
$o | ConvertTo-Json -Depth 3 -Compress | Set-Content -LiteralPath '{1}' -Encoding UTF8
'''.format(data_file, out_file)
    got = {}
    try:
        run_ps(script)
        if os.path.exists(out_file):
            with open(out_file, 'r', encoding='utf-8-sig', errors='replace') as fh:
                raw = fh.read().strip()
            if raw:
                data = json.loads(raw)
                if isinstance(data, dict):
                    got = data
    except Exception:       # noqa: BLE001
        got = {}
    finally:
        for p in (data_file, out_file):
            try:
                os.unlink(p)
            except OSError:
                pass
    for lnk in todo:
        target = (got.get(lnk) or '').strip()
        if target and os.path.exists(target):
            _LNK_CACHE[lnk] = target
        else:
            _LNK_CACHE[lnk] = lnk
    return {k: v for k, v in _LNK_CACHE.items() if k in todo}


def icon_source(path):
    """取图标时该读哪个文件：快捷方式先解析成目标 exe"""
    return resolve_lnk(path)


def exe_key(target):
    """同一个程序在停靠栏和桌面上的入口，归一到同一个 key"""
    src = icon_source(target.path) if target.path else ''
    if not src or not os.path.exists(src):
        return ''
    return os.path.normcase(os.path.normpath(src))


def link_groups(targets):
    """{exe 归一路径: [Target, ...]}，把停靠栏项和桌面快捷方式按程序路径自动对上"""
    try:
        resolve_lnks([t.path for t in targets if t.path])
    except Exception:       # noqa: BLE001
        pass
    groups = {}
    for t in targets:
        k = exe_key(t)
        if k:
            groups.setdefault(k, []).append(t)
    return groups


# ---------- Nexus 停靠栏 ----------
def load_dock_targets():
    items = []
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, DOCK_KEY)
    except OSError:
        return items

    def gv(name, default=None):
        try:
            return winreg.QueryValueEx(key, name)[0]
        except OSError:
            return default

    docks = gv('NoDocks', 1) or 1
    for d in range(1, int(docks) + 1):
        n = gv('DockNoItems%d' % d, 0) or 0
        empty_run = 0
        for i in range(int(n) + 4):
            label = gv('%dLabel%d' % (d, i))
            if label is None:
                empty_run += 1
                if empty_run > 2:
                    break
                continue
            empty_run = 0
            path = gv('%dPath%d' % (d, i), '') or ''
            icon = gv('%dIconPath%d' % (d, i), '') or ''
            icon_name = gv('%dIconName%d' % (d, i), '') or ''
            # 系统项（开始菜单 / 回收站）也收进来，图标靠自己换的，不读 exe
            system = ''
            label_plain = label.strip()
            if label_plain in ('开始菜单', 'Start Menu'):
                system = 'start'
            elif label_plain in ('回收站', 'Recycle Bin'):
                system = 'recycle'
            extra = {'dock': d, 'index': i, 'current': icon, 'system': system}
            items.append(Target('dock:%d:%d' % (d, i), label, 'dock', path,
                                icon_name or label, extra))
    key.Close()
    return items


def write_dock_icon(target, ico_path):
    """Nexus 的 IconPath 只认纯文件路径，写成「xx.ico,0」它会当成文件名去找，
    找不到就画成白纸 + 问号。这里统一去掉尾部序号。"""
    ico_path = strip_icon_index(ico_path)
    d, i = target.extra['dock'], target.extra['index']
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, DOCK_KEY, 0, winreg.KEY_SET_VALUE)
    try:
        winreg.SetValueEx(key, '%dIconPath%d' % (d, i), 0, winreg.REG_SZ, ico_path)
    finally:
        key.Close()


def strip_icon_index(loc):
    """'D:\\a\\b.ico,0' -> 'D:\\a\\b.ico'；'...exe,2' 同理"""
    loc = (loc or '').strip()
    if not loc:
        return ''
    head, sep, tail = loc.rpartition(',')
    if sep and tail.strip().isdigit():
        return head.strip()
    return loc


def default_recycle_icon():
    """Windows 默认回收站图标，做成 ico 给停靠栏的回收站项当 IconPath。

    停靠栏的回收站是 Nexus 的内部模块：IconPath 清空后它不画主题位图，
    直接画成白纸图标。所以「还原」时给它一张 Windows 自己的垃圾桶图。
    """
    base = os.path.join(os.environ.get('LOCALAPPDATA') or os.environ.get('USERPROFILE') or '',
                        'IconSkin', '原图标')
    try:
        os.makedirs(base, exist_ok=True)
    except OSError:
        return ''
    path = os.path.join(base, '回收站-系统默认.ico')
    if os.path.exists(path):
        return path
    from . import core          # 局部导入，避免循环引用
    try:
        img, _note = core.shell_icon_image('::{645FF040-5081-101B-9F08-00AA002F954E}', size=256)
    except Exception:       # noqa: BLE001
        img = None
    if img is None:
        return ''
    try:
        img.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                              (64, 64), (128, 128), (256, 256)])
        return path
    except OSError:
        return ''


def read_dock_icon(target):
    d, i = target.extra['dock'], target.extra['index']
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, DOCK_KEY, 0, winreg.KEY_READ)
    try:
        try:
            return winreg.QueryValueEx(key, '%dIconPath%d' % (d, i))[0]
        except OSError:
            return ''
    finally:
        key.Close()


# ---------- 回收站：Nexus 停靠栏认的是主题位图，不是 IconPath ----------
# 实测：1IconPath10 写进去 Nexus 也不理，停靠栏那只桶画的是当前主题里的
# WsTrashES.png（空）/ WsTrashFS.png（满）。所以要换主题位图。
TRASH_KEY = r'Software\WinSTEP2000\NeXuS'
TRASH_BITMAPS = ('WsTrashES.png', 'WsTrashFS.png')
_TRASH_FALLBACK = r'C:\ProgramData\WinStep\Themes\Aero LowRes'


def theme_trash_dir():
    """当前 Nexus 主题里回收站位图所在目录；找不到返回 ''"""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, TRASH_KEY)
        try:
            for name in ('TrashBitmapFolder', 'BitmapsFolder'):
                try:
                    val = (winreg.QueryValueEx(key, name)[0] or '').rstrip('\\/')
                except OSError:
                    continue
                if val and os.path.exists(os.path.join(val, TRASH_BITMAPS[0])):
                    return val
        finally:
            key.Close()
    except OSError:
        pass
    if os.path.exists(os.path.join(_TRASH_FALLBACK, TRASH_BITMAPS[0])):
        return _TRASH_FALLBACK
    return ''


def _trash_keep_dir():
    """原图备份 + 「哪张 png 生效中」的标记放在 backups/_theme/<主题名>/"""
    folder = theme_trash_dir()
    if not folder:
        return ''
    from . import packs                       # 局部导入：避免和 packs 循环引用
    keep = os.path.join(packs.backups_dir(), '_theme', os.path.basename(folder))
    os.makedirs(keep, exist_ok=True)
    return keep


def theme_trash_source():
    """停靠栏回收站现在用的是哪张 png（没换过返回 ''）"""
    keep = _trash_keep_dir()
    if not keep:
        return ''
    try:
        with open(os.path.join(keep, 'applied.json'), 'r', encoding='utf-8') as fh:
            return json.load(fh).get('source', '') or ''
    except (OSError, ValueError):
        return ''


def write_theme_trash(png_path):
    """把回收站位图换成 png（原图只在第一次备份，之后不再覆盖备份）"""
    from PIL import Image
    folder = theme_trash_dir()
    keep = _trash_keep_dir()
    if not folder or not keep or not png_path or not os.path.exists(png_path):
        return False
    try:
        with Image.open(os.path.join(folder, TRASH_BITMAPS[0])) as ref:
            size = ref.size
        with Image.open(png_path) as im:
            img = im.convert('RGBA')
            if img.size != size:
                img = img.resize(size, Image.LANCZOS)
        for name in TRASH_BITMAPS:
            cur = os.path.join(folder, name)
            bak = os.path.join(keep, name)
            if os.path.exists(cur) and not os.path.exists(bak):
                shutil.copy2(cur, bak)
            img.save(cur)
        with open(os.path.join(keep, 'applied.json'), 'w', encoding='utf-8') as fh:
            json.dump({'source': png_path, 'theme': os.path.basename(folder),
                       'time': time.strftime('%Y%m%d-%H%M%S')}, fh, ensure_ascii=False)
        return True
    except (OSError, ValueError):
        return False


def restore_theme_trash():
    """把回收站位图还原成第一次备份的那张原图"""
    folder = theme_trash_dir()
    keep = _trash_keep_dir()
    if not folder or not keep:
        return False
    restored = False
    for name in TRASH_BITMAPS:
        bak = os.path.join(keep, name)
        if os.path.exists(bak):
            shutil.copy2(bak, os.path.join(folder, name))
            restored = True
    try:
        os.remove(os.path.join(keep, 'applied.json'))
    except OSError:
        pass
    return restored


# ---------- 桌面快捷方式 ----------
def load_desktop_targets(desktop_dirs=None):
    if desktop_dirs is None:
        desktop_dirs = []
        for env, sub in (('USERPROFILE', 'Desktop'), ('PUBLIC', 'Desktop')):
            base = os.environ.get(env)
            if base:
                desktop_dirs.append(os.path.join(base, sub))
        # 用户把桌面搬到了 D:\ps 的情况
        for extra in (r'D:\ps',):
            if os.path.isdir(extra):
                desktop_dirs.append(extra)

    dirs = [d for d in dict.fromkeys(desktop_dirs) if os.path.isdir(d)]
    if not dirs:
        return []
    dirs_json = json.dumps(dirs, ensure_ascii=False)
    script = '''
$dirs = @(%s)
$sh = New-Object -ComObject WScript.Shell
$out = @()
foreach ($d in $dirs) {
  Get-ChildItem -LiteralPath $d -Filter *.lnk -ErrorAction SilentlyContinue | ForEach-Object {
    try {
      $s = $sh.CreateShortcut($_.FullName)
      $out += [pscustomobject]@{
        name = $_.BaseName
        file = $_.FullName
        target = $s.TargetPath
        icon = $s.IconLocation
      }
    } catch {}
  }
}
$json = $out | ConvertTo-Json -Depth 4
$enc = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($env:TEMP + '\\iconskin_desktop.json', $json, $enc)
Write-Output 'ok'
''' % ','.join("'%s'" % d.replace("'", "''") for d in dirs)
    run_ps(script)

    path = os.path.join(os.environ.get('TEMP', tempfile.gettempdir()), 'iconskin_desktop.json')
    if not os.path.exists(path):
        return []
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            raw = json.load(fh)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if isinstance(raw, dict):
        raw = [raw]

    items = []
    for r in raw:
        target = (r.get('target') or '').strip()
        if not target.lower().endswith(('.exe', '.dll', '.msi')) and not os.path.exists(target):
            # 网址 .url / 商店应用等，取不到 exe 图标，仍然列出来（可以给包里的同名图标）
            pass
        items.append(Target('lnk:%s' % r['file'], r['name'], 'desktop', target, r['name'],
                            {'file': r['file'], 'current': r.get('icon', '')}))
    return items


def lnk_writable(path):
    """这个快捷方式能不能被当前权限改写（公共桌面的常需要管理员）"""
    try:
        with open(path, 'r+b'):
            return True
    except OSError:
        return False


def is_admin():
    """现在是不是管理员身份在跑"""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:      # noqa: BLE001
        return False


def relaunch_as_admin():
    """以管理员身份重新拉起本程序；返回 True 表示 UAC 通过了"""
    if getattr(sys, 'frozen', False):
        exe, params = sys.executable, ''
    else:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        exe = sys.executable
        params = '"%s"' % os.path.join(root, 'main.py')
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, 'runas', exe, params,
                                                 os.getcwd(), 1)
    except OSError:
        rc = 0
    return rc > 32


def read_lnk_icon(path):
    """回读快捷方式的 IconLocation（写完核对用）"""
    q = path.replace("'", "''")
    out = run_ps("$sh = New-Object -ComObject WScript.Shell\n"
                 "$s = $sh.CreateShortcut('%s')\n"
                 "Write-Output $s.IconLocation" % q)
    return out.strip().splitlines()[-1].strip() if out.strip() else ''


def read_lnk_icons(paths):
    """一次 PowerShell 把一批快捷方式的 IconLocation 读回来

    以前是一格一个快捷方式、一个快捷方式起一次 PowerShell；二十来个桌面图标
    就是二十几秒的进程启动，界面全程跟着卡。这里统一收成一次调用。"""
    paths = [p for p in (paths or []) if p]
    if not paths:
        return {}
    tag = '%s_%s' % (os.getpid(), int(time.time() * 1000))
    data_file = os.path.join(tempfile.gettempdir(), 'iconskin_lnks_%s.json' % tag)
    out_file = os.path.join(tempfile.gettempdir(), 'iconskin_lnks_%s_out.json' % tag)
    with open(data_file, 'w', encoding='utf-8') as fh:
        json.dump(paths, fh, ensure_ascii=False)
    script = r'''
$j = Get-Content -LiteralPath '{0}' -Raw -Encoding UTF8 | ConvertFrom-Json
$sh = New-Object -ComObject WScript.Shell
$o = @{{}}
foreach ($f in $j) {{
  try {{
    if (Test-Path -LiteralPath $f) {{
      $s = $sh.CreateShortcut($f)
      $o[$f] = [string]$s.IconLocation
    }}
  }} catch {{ }}
}}
$o | ConvertTo-Json -Depth 3 -Compress | Set-Content -LiteralPath '{1}' -Encoding UTF8
'''.format(data_file, out_file)
    got = {}
    try:
        run_ps(script)
        if os.path.exists(out_file):
            with open(out_file, 'r', encoding='utf-8-sig', errors='replace') as fh:
                raw = fh.read().strip()
            if raw:
                data = json.loads(raw)
                if isinstance(data, dict):
                    got = {k: (v or '') for k, v in data.items()}
    except Exception:       # noqa: BLE001
        got = {}
    finally:
        for p in (data_file, out_file):
            try:
                os.unlink(p)
            except OSError:
                pass
    return got


def _parse_lnk_results(out):
    ok, failed = [], []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith('OK|'):
            ok.append(line[3:])
        elif line.startswith('FAIL|'):
            parts = line.split('|', 2)
            if len(parts) == 3:
                failed.append((parts[1], parts[2].strip()))
            else:
                failed.append((parts[1], '写入失败'))
    return {'ok': ok, 'failed': failed}


_SHELL_SCRIPT = r'''
$ErrorActionPreference = 'Stop'
$code = @'
using System;
using System.Runtime.InteropServices;
using System.Text;

[ComImport, Guid("00021401-0000-0000-C000-000000000046")]
public class ShellLinkCoClass { }

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
public interface IShellLinkW
{
    void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile, int cch, IntPtr pfd, uint fFlags);
    void GetIDList(out IntPtr ppidl);
    void SetIDList(IntPtr pidl);
    void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cch);
    void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
    void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cch);
    void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
    void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cch);
    void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
    void GetHotkey(out short pwHotkey);
    void SetHotkey(short wHotkey);
    void GetShowCmd(out int piShowCmd);
    void SetShowCmd(int iShowCmd);
    void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cch, out int piIcon);
    void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
    void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, uint dwReserved);
    void Resolve(IntPtr hwnd, uint fFlags);
    void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("0000010b-0000-0000-C000-000000000046")]
public interface IPersistFile
{
    void GetClassID(out Guid pClassID);
    [PreserveSig] int IsDirty();
    void Load([MarshalAs(UnmanagedType.LPWStr)] string pszFileName, uint dwMode);
    void Save([MarshalAs(UnmanagedType.LPWStr)] string pszFileName, [MarshalAs(UnmanagedType.Bool)] bool fRemember);
    void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string pszFileName);
    void GetCurFile(out IntPtr ppszFileName);
}

public static class LnkIcon
{
    public static void Set(string file, string iconPath, int iconIndex)
    {
        IShellLinkW link = (IShellLinkW)new ShellLinkCoClass();
        IPersistFile pf = (IPersistFile)link;
        pf.Load(file, 0);
        if (iconPath == null || iconPath.Length == 0)
        {
            StringBuilder t = new StringBuilder(520);
            link.GetPath(t, t.Capacity, IntPtr.Zero, 0);
            iconPath = t.ToString();
            iconIndex = 0;
        }
        link.SetIconLocation(iconPath, iconIndex);
        pf.Save(file, true);
    }
}
'@
Add-Type -TypeDefinition $code -Language CSharp
$items = Get-Content -LiteralPath '__DATAFILE__' -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($it in $items) {
  if (-not (Test-Path -LiteralPath $it.file)) { Write-Output ("FAIL|" + $it.file + "|文件不存在"); continue }
  $p = [string]$it.icon
  $i = 0
  if ($p) {
    $k = $p.LastIndexOf(',')
    if ($k -gt 0) { $i = [int]$p.Substring($k + 1); $p = $p.Substring(0, $k) }
  }
  try {
    [LnkIcon]::Set($it.file, $p, $i)
    Write-Output ("OK|" + $it.file)
  } catch {
    Write-Output ("FAIL|" + $it.file + "|" + $_.Exception.GetType().Name + " " + $_.Exception.Message.Replace("`r`n", " "))
  }
}
'''

_WSCRIPT_SCRIPT = '''
$items = Get-Content -LiteralPath '__DATAFILE__' -Raw -Encoding UTF8 | ConvertFrom-Json
$sh = New-Object -ComObject WScript.Shell
foreach ($it in $items) {
  if (-not (Test-Path -LiteralPath $it.file)) { Write-Output ("FAIL|" + $it.file + "|文件不存在"); continue }
  try {
    $s = $sh.CreateShortcut($it.file)
    $s.IconLocation = $it.icon
    $s.Save()
    Write-Output ("OK|" + $it.file)
  } catch {
    Write-Output ("FAIL|" + $it.file + "|" + $_.Exception.GetType().Name + " " + $_.Exception.Message.Replace("`r`n", " "))
  }
}
'''


def _lnk_json(pairs):
    data_file = os.path.join(os.environ.get('TEMP', tempfile.gettempdir()), 'iconskin_lnk.json')
    with open(data_file, 'w', encoding='utf-8') as fh:
        json.dump([{'file': f, 'icon': i} for f, i in pairs], fh, ensure_ascii=False)
    return data_file


def write_lnk_icons(pairs):
    """pairs: [(lnk_path, icon_location), ...]，icon_location 形如 'D:\\a.ico,0'

    走 Shell 的 IShellLink + IPersistFile：先读原快捷方式、只改 IconLocation 再保存，
    这样 Arguments / WorkingDirectory / AppUserModelID 这些不会被 WScript 抹掉。
    环境里没有 C# 编译器时退回到 WScript.Shell 老路。
    返回 {'ok': [file...], 'failed': [(file, 原因)...]}。
    """
    if not pairs:
        return {'ok': [], 'failed': []}
    data_file = _lnk_json(pairs)
    res = None
    try:
        res = _parse_lnk_results(run_ps(_SHELL_SCRIPT.replace('__DATAFILE__', data_file)))
    except Exception:      # noqa: BLE001
        res = None
    if not res or (not res['ok'] and not res['failed']):
        res = _parse_lnk_results(run_ps(_WSCRIPT_SCRIPT.replace('__DATAFILE__', data_file)))
    try:
        os.unlink(data_file)
    except OSError:
        pass
    return res


def write_lnk_icons_elevated(pairs, timeout=120):
    """改公共桌面上的快捷方式：弹一次 UAC，把写图标这件小事交给管理员身份的自己做

    复用同一个写入函数（不是另写一套）：以管理员身份重新跑一次本程序，
    带上 --fix-lnk 参数，只做写入、不留窗口，写完把结果写到 --fix-result 里。
    返回 {'ok': [...], 'failed': [(file, 原因)...], 'denied': 是否被拒绝了 UAC}
    """
    if not pairs:
        return {'ok': [], 'failed': [], 'denied': False}
    data_file = _lnk_json(pairs)
    result_file = data_file[:-5] + '_result.json'
    try:
        os.unlink(result_file)
    except OSError:
        pass
    flags = '--fix-lnk="%s" --fix-result="%s"' % (data_file, result_file)
    if getattr(sys, 'frozen', False):
        params = flags
    else:
        # 源码模式：明确指 main.py，不能拿 sys.argv[0]（那可能是调用方自己的脚本）
        runner = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              'main.py')
        params = '"%s" %s' % (runner, flags)
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(None, 'runas', sys.executable, params, None, 0)
    except OSError:
        rc = 0
    if rc <= 32:                 # 1223 = 用户在 UAC 点了「否」
        return {'ok': [], 'failed': [(f, '没拿到管理员权限') for f, _i in pairs],
                'denied': True}
    got = None
    for _ in range(int(timeout * 3)):          # 最多等 timeout 秒
        if os.path.exists(result_file):
            time.sleep(0.3)
            try:
                with open(result_file, 'r', encoding='utf-8') as fh:
                    got = json.load(fh)
            except (OSError, ValueError):
                got = None
            break
        time.sleep(0.3)
    for p in (data_file, result_file):
        try:
            os.unlink(p)
        except OSError:
            pass
    if not got:
        return {'ok': [], 'failed': [(f, '管理员那次没跑完') for f, _i in pairs],
                'denied': False}
    return {'ok': list(got.get('ok') or []),
            'failed': [tuple(x) for x in (got.get('failed') or [])],
            'denied': False}


# ---------- Nexus 进程 ----------
def nexus_alive():
    """Nexus 现在在不在跑（决定写完要不要重启它刷图标）"""
    out = run_ps("(Get-Process -Name Nexus -ErrorAction SilentlyContinue | Measure-Object).Count")
    return out.strip() not in ('', '0')


def nexus_path():
    """Nexus 的 exe 在哪。进程没在跑时也必须找得着，否则关掉就回不来了"""
    out = run_ps("(Get-Process -Name Nexus -ErrorAction SilentlyContinue | "
                 "Select-Object -First 1).Path")
    p = [x.strip() for x in out.strip().splitlines() if x.strip()]
    if p and os.path.exists(p[0]):
        return p[0]
    # 开始菜单里的快捷方式指向哪，就是装在哪
    out = run_ps(
        "$s = New-Object -ComObject WScript.Shell; "
        "Get-ChildItem \"$env:ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\" "
        "-Filter 'Nexus.lnk' -Recurse -ErrorAction SilentlyContinue | "
        "ForEach-Object { $s.CreateShortcut($_.FullName).TargetPath }")
    for line in out.strip().splitlines():
        line = line.strip()
        if line.lower().endswith('.exe') and os.path.exists(line):
            return line
    cands = []
    for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)')):
        if base:
            cands.append(os.path.join(base, 'Winstep', 'Nexus.exe'))
    for letter in 'CDEFGH':
        cands.append('%s:\\Program Files\\Winstep\\Nexus.exe' % letter)
        cands.append('%s:\\Program Files (x86)\\Winstep\\Nexus.exe' % letter)
        cands.append('%s:\\Winstep\\Nexus.exe' % letter)
    for c in cands:
        if os.path.exists(c):
            return c
    return ''


def restart_nexus(exe=None):
    """重启 Nexus，返回新进程 PID；起不来返回 0

    已经杀掉进程就查不到 exe 路径了，所以调用前最好先 nexus_path() 取好传进来。
    """
    exe = exe or nexus_path()
    run_ps("Stop-Process -Name Nexus -Force -ErrorAction SilentlyContinue")
    time.sleep(1)
    if not exe:
        return 0
    for _attempt in range(2):    # 起不来就再拉一次，别把 Nexus 扔在关着的状态
        try:
            subprocess.Popen([exe], cwd=os.path.dirname(exe),
                             creationflags=0x08000000, close_fds=True)
        except OSError:
            return 0
        for _ in range(20):      # 最多等 10 秒确认真的起来了
            time.sleep(0.5)
            out = run_ps("(Get-Process -Name Nexus -ErrorAction SilentlyContinue | "
                         "Select-Object -First 1).Id").strip()
            pid = out.splitlines()[0].strip() if out.strip() else ''
            if pid.isdigit():
                return int(pid)
    return 0


def refresh_icon_cache():
    try:
        subprocess.Popen([os.path.join(os.environ.get('SystemRoot', r'C:\Windows'),
                                      'System32', 'ie4uinit.exe'), '-show'],
                         creationflags=0x08000000)
    except OSError:
        pass
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x8000000, 0, None, None)
    except Exception:
        pass


# ---------- 系统图标（此电脑 / 回收站 / 网络 / 用户文件夹 / 文件夹） ----------
# 这几项既不在 Nexus 里，也不是快捷方式，改的是资源管理器自己的默认图标：
#   HKCU\...\Explorer\CLSID\{...}\DefaultIcon   以及   Explorer\Shell Icons\3（文件夹）
# 都写在当前用户下，不需要管理员权限；停靠栏那套 1IconPath 与它们无关。
EXPLORER_CLSID = r'Software\Microsoft\Windows\CurrentVersion\Explorer\CLSID'
SHELL_ICONS_KEY = r'Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Icons'

SYSTEM_ICONS = [
    ('system:thispc',  '此电脑',    'clsid', '{20D04FE0-3AEA-1069-A2D8-08002B30309D}', ['Default']),
    ('system:recycle', '回收站',    'clsid', '{645FF040-5081-101B-9F08-00AA002F954E}', ['Empty', 'Full', 'Default']),
    ('system:network', '网络',      'clsid', '{F02C1A0D-BE21-4350-88B0-7367FC96EF3C}', ['Default']),
    ('system:user',    '用户文件夹', 'clsid', '{59031A47-3F72-44A7-89C5-5595FE6B30EE}', ['Default']),
    ('system:folder',  '文件夹',    'shellicon', '3', ['3']),
]


def _system_reg_path(t):
    if t.extra.get('regtype') == 'shellicon':
        return SHELL_ICONS_KEY
    return EXPLORER_CLSID + '\\' + t.extra.get('clsid', '') + '\\DefaultIcon'


def _system_value_names(t):
    return t.extra.get('values') or ['']


def read_system_icon(t):
    """读当前写着的图标值（取第一个非空的），没有就返回空串"""
    path = _system_reg_path(t)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ) as k:
            for name in _system_value_names(t):
                try:
                    val, _typ = winreg.QueryValueEx(k, name)
                except OSError:
                    continue
                if str(val).strip():
                    return str(val)
    except OSError:
        pass
    return ''


def write_system_icon(t, ico_path):
    """把图标写进注册表；ico_path 为空表示删掉这些值，回到系统默认"""
    path = _system_reg_path(t)
    names = _system_value_names(t)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as k:
        for name in names:
            if ico_path:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, ico_path)
            else:
                try:
                    winreg.DeleteValue(k, name)
                except OSError:
                    pass


def system_shell_path(t):
    """给 SHGetFileInfo 用的路径：CLSID 项走命名空间路径，文件夹用系统目录"""
    if t.extra.get('regtype') == 'shellicon':
        return os.environ.get('SystemRoot') or r'C:\Windows'
    clsid = t.extra.get('clsid', '')
    if clsid.startswith('{'):
        return '::' + clsid
    return '::{%s}' % clsid


def load_system_targets():
    """把系统图标也当目标扫进来，走同一套换图标流程"""
    out = []
    for key, label, regtype, ident, values in SYSTEM_ICONS:
        extra = {'regtype': regtype, 'values': values}
        if regtype == 'clsid':
            extra['clsid'] = ident
        else:
            extra['ident'] = ident
        t = Target(key, label, 'system', '', label, extra)
        try:
            t.extra['current'] = read_system_icon(t)
        except Exception:       # noqa: BLE001
            t.extra['current'] = ''
        out.append(t)
    return out


def fallback_icon(t):
    """这一项没换过图时，系统图标用程序自带的那套顶上"""
    if t.kind != 'system':
        return ''
    from . import packs
    p = packs.asset_path(os.path.join('sysicons', t.icon_name + '.ico'))
    return p if os.path.exists(p) else ''


def system_icon_path(t):
    """系统图标用哪张图：自己拖过图就用自己那张，否则用程序自带那套统一图标"""
    if t.kind != 'system':
        return ''
    from . import packs
    p = packs.custom_icon_path(t)
    if os.path.exists(p):
        return p
    return fallback_icon(t)


# ---------- 开始菜单：给「图标库」补全用 ----------
# 停靠栏 + 桌面只覆盖常用的那几个；客户机器上装了但没放出来的软件，
# 开始菜单里都有快捷方式，这些也算「他电脑上的软件」。
_SM_SKIP = ('卸载', 'uninstall', '帮助', 'help', 'readme', '说明', '官网', 'website',
            '文档', 'manual', '更新', 'update', 'license', '许可')


def start_menu_links():
    """开始菜单里的程序快捷方式，返回 [{name, file, target, icon}]

    只给「图标库」补图标用，不进主界面目标列表。取快捷方式指向的 exe 再抽图标，
    直接对 .lnk 取图会带一个快捷方式小箭头，做出来的图标很脏。
    """
    dirs = []
    appdata = os.environ.get('APPDATA')
    if appdata:
        dirs.append(os.path.join(appdata, r'Microsoft\Windows\Start Menu\Programs'))
    programdata = os.environ.get('PROGRAMDATA')
    if programdata:
        dirs.append(os.path.join(programdata, r'Microsoft\Windows\Start Menu\Programs'))
    dirs = [d for d in dirs if os.path.isdir(d)]
    if not dirs:
        return []

    skip_items = ','.join("'%s'" % k.replace("'", "''") for k in _SM_SKIP)
    dirs_items = ','.join("'%s'" % d.replace("'", "''") for d in dirs)
    script = '''
$dirs = @(%s)
$skip = @(%s)
$sh = New-Object -ComObject WScript.Shell
$out = @()
foreach ($d in $dirs) {
  Get-ChildItem -LiteralPath $d -Filter *.lnk -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
    $low = $_.BaseName.ToLower()
    foreach ($k in $skip) { if ($low.Contains($k)) { return } }
    try {
      $s = $sh.CreateShortcut($_.FullName)
      $out += [pscustomobject]@{
        name = $_.BaseName
        file = $_.FullName
        target = $s.TargetPath
        icon = $s.IconLocation
      }
    } catch {}
  }
}
$json = $out | ConvertTo-Json -Depth 4
$enc = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($env:TEMP + '\\iconskin_startmenu.json', $json, $enc)
Write-Output 'ok'
''' % (dirs_items, skip_items)
    run_ps(script)

    path = os.path.join(os.environ.get('TEMP', tempfile.gettempdir()), 'iconskin_startmenu.json')
    if not os.path.exists(path):
        return []
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            raw = json.load(fh)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if isinstance(raw, dict):
        raw = [raw]
    out, seen = [], set()
    for r in raw:
        name = (r.get('name') or '').strip()
        if not name or name.lower() in seen:
            continue
        target = (r.get('target') or '').strip()
        # 只要真能抽到程序图标的：目标得是个存在的 exe/msi。
        # 指向文件夹的（ps.lnk → D:\ps）和 UWP 商店应用的（没有 target）跳过。
        if not target.lower().endswith(('.exe', '.msi')) or not os.path.exists(target):
            continue
        seen.add(name.lower())
        out.append({'name': name, 'file': r.get('file', ''),
                    'target': target, 'icon': r.get('icon', '')})
    return out
