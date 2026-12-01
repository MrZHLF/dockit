; ============================================================
; 文档百宝箱 DocKit —— Inno Setup 安装包脚本
; 使用方法：
;   1. 先用 PyInstaller 打包：pyinstaller build/app.spec --noconfirm --clean
;   2. 安装 Inno Setup 6（https://jrsoftware.org/isinfo.php）
;   3. 用 Inno Setup 打开本文件，点击 Build → Compile
;   4. 生成 build/Output/DocKit-Setup-1.71.3.exe
; ============================================================

#define MyAppName "文档百宝箱"
#define MyAppNameEn "DocKit"
#define MyAppVersion "1.71.3"
#define MyAppPublisher "DocKit Team"
#define MyAppExeName "DocKit.exe"

[Setup]
AppId={{8C2F1E9A-6B3D-4A7E-9F51-DOC-KIT-1000}
AppName={#MyAppName} {#MyAppNameEn}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppNameEn}
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=Output
OutputBaseFilename=DocKit-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
; 中文界面（需要 ChineseSimplified.isl，可注释掉下面两行回退英文）
ShowLanguageDialog=no

[Languages]
Name: "chinese"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："

[Files]
Source: "..\dist\DocKit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即运行 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时清理用户数据（可选，注释掉则保留用户设置）
; Type: filesandordirs; Name: "{userappdata}\DocKit"
