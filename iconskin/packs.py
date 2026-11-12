# -*- coding: utf-8 -*-
r"""图标包（皮肤包）管理 + 备份/还原。

目录结构：
    <数据目录>\packs\<包名>\pack.json + <图标名>.ico / .png
    <数据目录>\backups\图标备份-<时间>.json
"""
import json
import os
import shutil
import sys
import time
import zipfile

APP_NAME = 'IconSkin'


def data_root():
    """数据目录：优先程序所在目录，不可写时退到 %LOCALAPPDATA%"""
    env = os.environ.get('ICONSKIN_HOME')
    if env:
        return env
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    probe = os.path.join(base, 'packs')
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


def packs_dir():
    p = os.path.join(data_root(), 'packs')
    os.makedirs(p, exist_ok=True)
    return p


def backups_dir():
    p = os.path.join(data_root(), 'backups')
    os.makedirs(p, exist_ok=True)
    return p


def custom_dir():
    """单个目标自己换上的图标放这里——图标库是只读的，不往里写"""
    p = os.path.join(data_root(), 'custom')
    os.makedirs(p, exist_ok=True)
    return p


def _safe_name(name):
    bad = '<>:"/\\|?*'
    out = ''.join('_' if (ch in bad or ord(ch) < 32) else ch for ch in (name or '')).strip(' .')
    return out or 'icon'


def custom_icon_stem(target):
    return _safe_name(target.icon_name)


def custom_icon_path(target):
    return os.path.join(custom_dir(), custom_icon_stem(target) + '.ico')


def custom_icon(target):
    p = custom_icon_path(target)
    return p if os.path.exists(p) else None


def bundled_dir():
    """随程序一起携带的初始图标包"""
    if getattr(sys, 'frozen', False):
        return os.path.join(_meipass(), 'starterpacks')
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'starterpacks')


def _meipass():
    return getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))


def asset_path(name):
    """程序自带资源（图标等）"""
    if getattr(sys, 'frozen', False):
        return os.path.join(_meipass(), 'assets', name)
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'assets', name)


def ensure_starter():
    """把自带的初始图标包铺到数据目录；缺哪套补哪套，不覆盖已有的"""
    pdir = packs_dir()
    src = bundled_dir()
    if not os.path.isdir(src):
        if not os.listdir(pdir):
            create_pack('我的图标包', 'logo')
        return
    for name in os.listdir(src):
        s = os.path.join(src, name)
        d = os.path.join(pdir, name)
        if not os.path.isdir(s) or os.path.exists(d):
            continue
        try:
            shutil.copytree(s, d)
        except OSError:
            pass
    if not os.listdir(pdir):
        create_pack('我的图标包', 'logo')


# ==================== 图标包 ====================
def pack_path(name):
    return os.path.join(packs_dir(), name)


def list_packs():
    out = []
    for d in sorted(os.listdir(packs_dir())):
        full = os.path.join(packs_dir(), d)
        if not os.path.isdir(full) or d.startswith('.'):
            continue
        meta = read_meta(d)
        count = len([f for f in os.listdir(full) if f.lower().endswith('.ico')])
        out.append({'name': d, 'count': count, 'variant': meta.get('variant', 'logo'),
                    'dir': full})
    return out


def read_meta(name):
    p = os.path.join(pack_path(name), 'pack.json')
    if os.path.exists(p):
        try:
            with open(p, 'r', encoding='utf-8') as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}
    return {}


STYLE_LABELS = {'glass': '玻璃底板', 'neon': '霓虹发光', 'tech': '科技底板',
                'sticker': '白卡贴纸', 'rim': '描边卡',
                'logo': '纯 logo 透明底', 'standard': '标准版底板'}


def pack_kind(name):
    """这一套大致长什么样，给界面上写一句人话"""
    meta = read_meta(name)
    if meta.get('variant') == 'standard' or name == '标准版':
        return '标准版底板'
    for it in meta.get('items', []) or []:
        if isinstance(it, dict) and it.get('style'):
            return STYLE_LABELS.get(it['style'], it['style'])
    return '标准版底板' if meta.get('variant') == 'standard' else '纯 logo 透明底'


def write_meta(name, meta):
    os.makedirs(pack_path(name), exist_ok=True)
    with open(os.path.join(pack_path(name), 'pack.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)


def pack_icons(name):
    """返回 {图标名: ico 绝对路径}"""
    d = pack_path(name)
    if not os.path.isdir(d):
        return {}
    return {os.path.splitext(f)[0]: os.path.join(d, f)
            for f in os.listdir(d) if f.lower().endswith('.ico')}


# ==================== 图片直接当图标 ====================
IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.bmp', '.webp', '.gif', '.tif', '.tiff')


def is_image(path):
    return os.path.splitext(path)[1].lower() in IMAGE_EXTS


def image_icon_name(path):
    """图片文件名（去扩展名）就是图标名"""
    return os.path.splitext(os.path.basename(path))[0].strip()


def import_images(paths, pack_name=None, params=None, log=None):
    """把 png / jpg / bmp / webp 等图片转成图标写进包，图标名取文件名。

    返回 (包名, 成功的图标名列表, 失败的 [(文件名, 原因)])
    """
    from PIL import Image

    from . import core

    log = log or (lambda msg: None)
    pack_name = (pack_name or '').strip() or '我的图标包'
    if not os.path.isdir(pack_path(pack_name)):
        create_pack(pack_name, 'logo')
        log('已新建图标包：%s' % pack_name)
    params = params or core.Params('logo', None, 22)

    ok, fail = [], []
    for path in paths:
        name = image_icon_name(path)
        if not name:
            fail.append((os.path.basename(path), '文件名是空的'))
            continue
        if os.path.exists(os.path.join(pack_path(pack_name), _safe_name(name) + '.ico')):
            # 图标库只读：同名图标已存在就不动它
            fail.append((os.path.basename(path), '库里已有「%s」，没有覆盖' % name))
            log('[跳过] %s：库里已有同名图标「%s」，原样保留' % (os.path.basename(path), name))
            continue
        try:
            img = Image.open(path)
            img.load()
            out, note = core.cut_image(img.convert('RGBA'), params)
            core.save_icon(out, pack_path(pack_name), name)
            add_item_to_meta(pack_name, {
                'name': name, 'label': name, 'source': path, 'note': note})
            ok.append(name)
            log('[图片] %s.ico ｜ %s' % (name, note))
        except Exception as exc:
            fail.append((os.path.basename(path), str(exc)))
            log('[失败] %s：%s' % (os.path.basename(path), exc))
    return pack_name, ok, fail


def convert_pack_images(pack_name, params=None, log=None, force=False):
    """把包里已有的图片文件补成同名 ico（图片原样保留，只有非 png 才补预览图）"""
    from PIL import Image

    from . import core

    log = log or (lambda msg: None)
    d = pack_path(pack_name)
    if not os.path.isdir(d):
        return []
    params = params or core.Params('logo', None, 22)

    done = []
    for f in sorted(os.listdir(d)):
        if not is_image(f):
            continue
        name = os.path.splitext(f)[0]
        ico = os.path.join(d, name + '.ico')
        if os.path.exists(ico) and not force:
            continue
        try:
            img = Image.open(os.path.join(d, f))
            img.load()
            out, note = core.cut_image(img.convert('RGBA'), params)
            out.save(ico, 'ICO', sizes=core.ICO_SIZES)
            if os.path.splitext(f)[1].lower() != '.png':
                out.save(os.path.join(d, name + '.png'), 'PNG')
            add_item_to_meta(pack_name, {'name': name, 'label': name, 'source': f, 'note': note})
            done.append(name)
            log('[图片→图标] %s.ico ｜ %s' % (name, note))
        except Exception as exc:
            log('[图片失败] %s：%s' % (f, exc))
    return done


# 同一个软件的不同叫法（停靠栏标签 / 快捷方式名 / 图标文件名）
ALIAS_GROUPS = [
    ('微信',), ('WorkBuddy',), ('豆包',), ('汽水音乐',),
    ('DeepSeek Harness', 'DeepSeek'),
    ('图吧工具箱',), ('夸克',),
    ('JianyingPro', '剪映'),
    ('steam', 'Steam'),
    ('Microsoft Edge', 'Edge'),
    ('WPS Office', 'WPS'),
    ('WeGame',), ('UU远程',),
    ('Visual Studio Code', 'VS Code'),
    ('QQ',), ('DownKyi',), ('Nexus',),
]


def _norm(s):
    return ''.join(ch for ch in (s or '').lower() if ch.isalnum())


def find_icon(icons, name):
    """在图标包里找与目标名匹配的 ico（支持别名）"""
    if not icons:
        return None
    if name in icons:
        return icons[name]
    n = _norm(name)
    for k, v in icons.items():
        if _norm(k) == n:
            return v
    for group in ALIAS_GROUPS:
        if n in [_norm(g) for g in group]:
            for g in group:
                if g in icons:
                    return icons[g]
            for k, v in icons.items():
                if _norm(k) in [_norm(g) for g in group]:
                    return v
    return None


def create_pack(name, variant='logo'):
    d = pack_path(name)
    os.makedirs(d, exist_ok=True)
    write_meta(name, {'name': name, 'variant': variant, 'created': time.strftime('%Y-%m-%d %H:%M:%S'),
                      'items': []})
    return d


def delete_pack(name):
    d = pack_path(name)
    if os.path.isdir(d):
        shutil.rmtree(d)


def add_item_to_meta(name, item):
    meta = read_meta(name)
    items = meta.setdefault('items', [])
    for old in items:
        if old.get('name') == item.get('name'):
            old.update(item)
            break
    else:
        items.append(item)
    write_meta(name, meta)


def export_pack(name, zip_path):
    d = pack_path(name)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(d):
            for f in files:
                full = os.path.join(root, f)
                z.write(full, os.path.relpath(full, os.path.dirname(d)))
    return zip_path


def _zip_rel(name):
    """zip 条目 → 安全的相对路径；可疑条目返回 None"""
    parts = [p for p in name.replace('\\', '/').split('/') if p]
    if not parts:
        return None
    for p in parts:
        if p in ('..', '.') or p.startswith('__MACOSX'):
            return None
        if p.startswith('.'):
            return None
    return parts


def _is_junk(name):
    base = name.replace('\\', '/').rstrip('/').split('/')[-1]
    return base in ('.DS_Store', 'Thumbs.db', 'desktop.ini')


def verify_pack(name):
    """检查一套包能不能用：返回 {'icons', 'broken', 'empty'}"""
    icons = pack_icons(name)
    broken = []
    for icon_name, path in icons.items():
        try:
            from PIL import Image
            with Image.open(path) as im:
                im.load()
                if not getattr(im, 'n_frames', 1):
                    raise OSError('没有图像帧')
        except Exception as e:      # noqa: BLE001 —— 任何读不出来都算坏图标
            broken.append('%s.ico（%s）' % (icon_name, e))
    return {'icons': len(icons), 'broken': broken,
            'empty': not icons, 'meta': bool(read_meta(name))}


def import_pack(zip_path, rename=None, params=None, log=None):
    """导入一套图标包（zip）。

    先解到临时目录并逐项校验，全部通过才替换正式目录——中途失败不会毁掉同名旧包。
    校验项：是不是 zip、是否只有一个顶层文件夹、图标能不能打开、有没有 ico/图片。
    """
    log = log or (lambda msg: None)
    if not zipfile.is_zipfile(zip_path):
        raise ValueError('这不是有效的 zip 压缩包（可能是 rar / 7z，或者文件损坏）')

    with zipfile.ZipFile(zip_path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        kept = []
        skipped = 0
        for info in infos:
            rel = _zip_rel(info.filename)
            if rel is None or _is_junk(info.filename):
                skipped += 1
                continue
            if len(rel) < 2:       # 顶层散着的文件，没有包目录
                skipped += 1
                continue
            kept.append((rel, info))
        if not kept:
            raise ValueError('压缩包里没有可用的图标：应当有一个顶层文件夹，'
                             '里面放 ico 或 png / jpg 图片')

        tops = {rel[0] for rel, _i in kept}
        if len(tops) > 1:
            raise ValueError('压缩包里有 %d 个顶层文件夹（%s），只能有一个，'
                             '文件夹名就是包名' % (len(tops), '、'.join(sorted(tops)[:3])))
        pack_name = (rename or tops.pop()).strip()
        if not pack_name:
            raise ValueError('包名是空的，请把顶层文件夹改成有意义的名字')
        if any(c in pack_name for c in '\\/:*?"<>|'):
            raise ValueError('包名「%s」含有不能用作文件夹名的字符' % pack_name)

        staging = pack_path('.importing-%d' % os.getpid())
        if os.path.isdir(staging):
            shutil.rmtree(staging)
        os.makedirs(staging, exist_ok=True)
        icons = images = others = 0
        try:
            for rel, info in kept:
                dest = os.path.join(staging, *rel[1:])
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(info) as src, open(dest, 'wb') as dst:
                    dst.write(src.read())
                ext = os.path.splitext(dest)[1].lower()
                if ext == '.ico':
                    icons += 1
                elif ext in IMAGE_EXTS:
                    images += 1
                elif os.path.basename(dest) != 'pack.json':
                    others += 1
            if skipped:
                log('已忽略 %d 个无关文件（系统缓存、隐藏文件等）' % skipped)
            if others:
                log('包里另有 %d 个非图标文件，不影响使用' % others)
            if not icons and not images:
                raise ValueError('包里没有 ico，也没有 png / jpg 等图片，等于空包')

            # 图标能不能打开，先验一遍；坏的跳过，不拖累整包
            if icons:
                broken = []
                for f in os.listdir(staging):
                    if not f.lower().endswith('.ico'):
                        continue
                    try:
                        from PIL import Image
                        with Image.open(os.path.join(staging, f)) as im:
                            im.load()
                    except Exception:   # noqa: BLE001
                        broken.append(f)
                if broken:
                    log('有 %d 个 ico 打不开，已去掉：%s'
                        % (len(broken), '、'.join(broken[:5])))
                    for f in broken:
                        try:
                            os.unlink(os.path.join(staging, f))
                        except OSError:
                            pass

            # 图标库只读：同名包不覆盖，另起一个「名字 (2)」
            if os.path.isdir(pack_path(pack_name)):
                base = pack_name
                n = 2
                while os.path.isdir(pack_path('%s (%d)' % (base, n))):
                    n += 1
                pack_name = '%s (%d)' % (base, n)
                log('库里已经有「%s」，这次导入成「%s」，原来那套没动' % (base, pack_name))

            if not os.path.exists(os.path.join(staging, 'pack.json')):
                with open(os.path.join(staging, 'pack.json'), 'w', encoding='utf-8') as fh:
                    json.dump({'name': pack_name, 'variant': 'logo', 'items': []},
                              fh, ensure_ascii=False, indent=2)
            shutil.move(staging, pack_path(pack_name))
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    # 包里如果放的是 png / jpg，自动转成同名 ico
    done = convert_pack_images(pack_name, params=params, log=log)
    if done:
        log('包里的 %d 张图片已转成图标' % len(done))
    info = verify_pack(pack_name)
    log('导入完成：%s，%d 个图标%s' % (pack_name, info['icons'],
                                  '（有 %d 个读不出来）' % len(info['broken'])
                                  if info['broken'] else ''))
    return pack_name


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


def latest_backup():
    d = backups_dir()
    files = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith('.json')),
                   key=os.path.getmtime, reverse=True)
    return files[0] if files else ''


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
