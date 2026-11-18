# -*- coding: utf-8 -*-
"""按 iconskin/__init__.py 里的版本号出安装包。

用法（先打好 IconSkin.exe，再跑这个）：
    python tools/make_installer.py

产物：发布\\IconSkin-Setup-<版本>.exe
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from iconskin import __version__ as V   # noqa: E402

ISS = r"""[Setup]
AppId={{{{C4823AFC-5125-47F9-A392-8F26CBE1FE83}}
AppName=图标皮肤
AppVersion={ver}
AppVerName=图标皮肤 {ver}
AppPublisher=LBH189
AppPublisherURL=https://github.com/LBH189/IconSkin
DefaultDirName={{localappdata}}\Programs\IconSkin
DefaultGroupName=图标皮肤
DisableProgramGroupPage=yes
LicenseFile="{work}\license.txt"
OutputDir="{out}"
OutputBaseFilename=IconSkin-Setup-{ver}
SetupIconFile="{root}\assets\app.ico"
UninstallDisplayIcon={{app}}\IconSkin.exe
Compression=lzma2/max
SolidCompression=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0
VersionInfoVersion={ver}
VersionInfoCompany=LBH189
VersionInfoDescription=图标皮肤 安装程序

[Files]
Source: "{work}\app.exe"; DestDir: "{{app}}"; DestName: "IconSkin.exe"; Flags: ignoreversion
Source: "{work}\license.txt"; DestDir: "{{app}}"; DestName: "用户协议.txt"; Flags: ignoreversion
Source: "{work}\readme.md"; DestDir: "{{app}}"; DestName: "使用说明.md"; Flags: ignoreversion

[Tasks]
Name: "desktopicon"; Description: "在桌面上创建快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Icons]
Name: "{{group}}\图标皮肤"; Filename: "{{app}}\IconSkin.exe"; WorkingDir: "{{app}}"
Name: "{{userdesktop}}\图标皮肤"; Filename: "{{app}}\IconSkin.exe"; WorkingDir: "{{app}}"; Tasks: desktopicon
Name: "{{group}}\卸载 图标皮肤"; Filename: "{{uninstallexe}}"

[Run]
Filename: "{{app}}\IconSkin.exe"; Description: "立刻运行图标皮肤"; WorkingDir: "{{app}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{{app}}\packs"
Type: filesandordirs; Name: "{{app}}\backups"
"""


def find_iscc():
    for p in (os.path.join(tempfile.gettempdir(), 'innosetup', 'ISCC.exe'),
              r'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
              r'C:\Program Files\Inno Setup 6\ISCC.exe',
              r'C:\Program Files (x86)\Inno Setup 5\ISCC.exe'):
        if os.path.exists(p):
            return p
    return ''


def main():
    exe = os.path.join(ROOT, 'IconSkin.exe')
    if not os.path.exists(exe):
        print('先打包：dist\\IconSkin.exe 拷到根目录再跑这个')
        return 1
    iscc = find_iscc()
    if not iscc:
        print('没找到 ISCC.exe（Inno Setup 编译器），装一个或放到 %TEMP%\\innosetup\\ISCC.exe')
        return 1

    work = os.path.join(tempfile.gettempdir(), 'isbuild')
    os.makedirs(work, exist_ok=True)
    shutil.copy2(exe, os.path.join(work, 'app.exe'))
    shutil.copy2(os.path.join(ROOT, 'README.md'), os.path.join(work, 'readme.md'))
    shutil.copy2(os.path.join(ROOT, '用户协议.txt'), os.path.join(work, 'license.txt'))

    iss_path = os.path.join(work, 'build.iss')
    out_dir = os.path.join(ROOT, '发布')
    os.makedirs(out_dir, exist_ok=True)
    text = ISS.format(ver=V, work=work, out=out_dir, root=ROOT)
    with open(iss_path, 'w', encoding='gbk', newline='\r\n') as f:   # Inno Setup 5 只认 GBK 无 BOM
        f.write(text)

    print('编译 %s（版本 %s）…' % (iscc, V))
    subprocess.run([iscc, iss_path], check=True)
    setup = os.path.join(out_dir, 'IconSkin-Setup-%s.exe' % V)
    if os.path.exists(setup):
        print('好了：%s（%d 字节）' % (setup, os.path.getsize(setup)))
        return 0
    print('编译没出文件，看上面的日志')
    return 1


if __name__ == '__main__':
    sys.exit(main())
