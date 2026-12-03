; Inno Setup Script for AL AKKAD – ACCOUNTING SYSTEM (Windows Desktop Installer)
; Uses the exact official Al Akkad icon without modification.

#define MyAppName "العقاد – النظام المحاسبي"
#define MyAppNameEn "Al Akkad Accounting System"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "شركة العقاد للإنتاج الإعلامي والفني"
#define MyAppExeName "al_akkad_accounting.exe"

[Setup]
AppId={{8D62A1B9-47D1-4B3B-9C4E-12F74B91A001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\AlAkkadAccounting
DefaultGroupName={#MyAppName}
OutputDir=..\dist\windows
OutputBaseFilename=AlAkkadAccounting_Setup_{#MyAppVersion}
SetupIconFile=..\assets\branding\windows_app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\apps\flutter_app\build\windows\x64\runner\Release\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
