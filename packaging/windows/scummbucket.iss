; Inno Setup 6 script for the ScummBucket Windows installer (docs/RELEASING.md).
; Built by build_release.ps1, which passes:
;   /DAppVersion=0.1.0  /DFileVersion=0.1.0.0  /DSourceDir=<frozen folder>  /DOutputDir=<folder>
;   /DSourceCommit=<git commit>
; Per-user install by default (no administrator rights), into %LOCALAPPDATA%\Programs\ScummBucket.
; Settings and caches in %LOCALAPPDATA%\ScummBucket belong to the user and are never removed.

#ifndef AppVersion
  #error Pass /DAppVersion=<version> (build_release.ps1 does this)
#endif
#ifndef FileVersion
  #error Pass /DFileVersion=<a.b.c.d>
#endif
#ifndef SourceDir
  #error Pass /DSourceDir=<PyInstaller output folder>
#endif
#ifndef OutputDir
  #error Pass /DOutputDir=<folder for the setup program>
#endif
#ifndef SourceCommit
  #define SourceCommit "unknown"
#endif

[Setup]
; The AppId identifies ScummBucket to Windows across versions: never change it, or upgrades
; install beside the old version instead of replacing it.
AppId={{2C9E5525-A625-4256-B4B3-705A2B9E586A}
AppName=ScummBucket
AppVersion={#AppVersion}
AppVerName=ScummBucket {#AppVersion}
AppPublisher=ScummBucket
AppComments=Source commit {#SourceCommit}
VersionInfoVersion={#FileVersion}
VersionInfoProductVersion={#FileVersion}
VersionInfoProductTextVersion={#AppVersion}
VersionInfoDescription=ScummBucket {#AppVersion} setup
DefaultDirName={autopf}\ScummBucket
DefaultGroupName=ScummBucket
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename=ScummBucket-{#AppVersion}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=ScummBucket {#AppVersion}
UninstallDisplayIcon={app}\ScummBucket.exe
CloseApplications=yes
SetupLogging=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; An upgrade replaces the bundled libraries completely, so no file of an older version lingers.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ScummBucket"; Filename: "{app}\ScummBucket.exe"; Comment: "ScummBucket Workbench {#AppVersion}"
Name: "{autodesktop}\ScummBucket"; Filename: "{app}\ScummBucket.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ScummBucket.exe"; Description: "{cm:LaunchProgram,ScummBucket}"; Flags: nowait postinstall skipifsilent
