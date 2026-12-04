; Al Akkad Accounting System — Official Windows x64 Inno Setup Installer Script
; Designed & Developed by: المهندس / حذيفة الحميري , +967776604099 , @h_iaa94
; Built automatically in GitHub Actions CI alongside the portable Windows Release

#define MyAppName "Al Akkad Accounting System"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "Al Akkad Media & Artistic Production - Eng. Hudhaifa Al-Hemyari (+967776604099 | @h_iaa94)"
#define MyAppExeName "al_akkad_accounting.exe"

[Setup]
AppId={{8E9A5C3B-4A74-4D20-9F5B-2A8A76E0B1A4}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppComments=Designed by: المهندس / حذيفة الحميري , +967776604099 , @h_iaa94
VersionInfoCompany=Al Akkad Media - Eng. Hudhaifa Al-Hemyari (+967776604099 | @h_iaa94)
VersionInfoVersion=1.1.0.0
DefaultDirName={autopf}\AlAkkadAccounting
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\..\dist\windows-installer
OutputBaseFilename=setup
SetupIconFile=..\..\assets\branding\windows_app_icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\apps\flutter_app\build\windows\x64\runner\Release\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
