; 图标皮肤 IconSkin 安装程序脚本
; 用 Inno Setup 6 编译：ISCC.exe tools\installer.iss
; 产物：发布\IconSkin-Setup-1.0.0.exe

#define MyAppName "图标皮肤"
#define MyAppExeName "IconSkin.exe"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "LBH189"
#define MyAppURL "https://github.com/LBH189/IconSkin"

[Setup]
AppId={{C4823AFC-5125-47F9-A392-8F26CBE1FE83}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={localappdata}\Programs\IconSkin
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=..\用户协议.txt
OutputDir=..\发布
OutputBaseFilename=IconSkin-Setup-{#MyAppVersion}
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} 安装程序
VersionInfoCopyright=Copyright (C) 2026 {#MyAppPublisher}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "在桌面上创建快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "..\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\用户协议.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; DestName: "使用说明.md"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Comment: "把软件图标抠成透明底，换到停靠栏、桌面和系统图标上"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{autoprograms}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立刻运行{#MyAppName}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 运行数据跟着安装目录走，卸载就一起清掉；想留图标包请先拷出去
Type: filesandordirs; Name: "{app}\packs"
Type: filesandordirs; Name: "{app}\backups"
