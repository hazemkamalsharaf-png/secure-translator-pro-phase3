; =============================================================================
; Secure Translator Pro - Inno Setup Script
; =============================================================================
; Build with: iscc /DMyAppVersion=3.0.0 installer.iss
; Output: output\SecureTranslatorPro_<version>_Setup.exe
; =============================================================================

#ifndef MyAppVersion
  #define MyAppVersion "3.0.0"
#endif
#ifndef MyOutputBaseFilename
  #define MyOutputBaseFilename "SecureTranslatorPro_3.0.0_Setup"
#endif

#define MyAppName "Secure Translator Pro"
#define MyAppPublisher "Hazem Kamal Sharaf"
#define MyAppURL "https://github.com/hazemkamalsharaf-png/secure-translator-pro-phase3"
#define MyAppExeName "SecureTranslatorPro.exe"

[Setup]
AppId={{A3F8B2C1-D4E5-6789-ABCD-EF0123456789}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

; --- Output ---
DefaultDirName={autopf}\SecureTranslatorPro
DefaultGroupName={#MyAppName}
OutputDir=output
OutputBaseFilename={#MyOutputBaseFilename}
SetupIconFile=data\assets\app.ico
LicenseFile=LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no

; --- Platform ---
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\SecureTranslatorPro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; User data lives in %LOCALAPPDATA%\SecureTranslatorPro and is intentionally kept
; so a reinstall does not lose glossaries or translated documents.
Type: filesandordirs; Name: "{app}\data\logs"
