; Inno Setup 6 script for the Pyobest Windows installer.
;
; tools\build_windows.ps1 builds dist\Pyobest first and then compiles this script when
; Inno Setup is installed. To compile it by hand from the project root:
;     iscc /DAppVersion=0.1.0 installer\pyobest.iss
; The version must match pyobest.__version__ (the build script passes it from there).
;
; Per-user install: no admin rights, installed to %LOCALAPPDATA%\Programs\Pyobest.
; Learner progress, settings and logs live in %LOCALAPPDATA%\Pyobest (a different
; folder). Uninstalling asks before deleting them and keeps them by default.

#ifndef AppVersion
  #error AppVersion is not set. Compile with: iscc /DAppVersion=0.1.0 installer\pyobest.iss
#endif

#define AppName "Pyobest"
#define AppPublisher "Ali Soltanhosseini"
#define AppExeName "Pyobest.exe"
#define AppURL "https://github.com/DataBizex/pyobest"

[Setup]
; The AppId identifies Pyobest across versions; never change it.
AppId={{0FCA3D7B-FA89-4063-BD43-30F2AEDFA565}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
VersionInfoVersion={#AppVersion}.0
VersionInfoProductVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} installer
; Per-user install that never asks for administrator rights.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
LicenseFile=..\LICENSE
OutputDir=..\dist\installer
OutputBaseFilename=Pyobest-{#AppVersion}-setup
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName} {#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; The build is 64-bit and needs Windows 10 or later (Qt 6).
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Pyobest\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
{ Progress, settings and logs are kept in %LOCALAPPDATA%\Pyobest by the app itself. }
function LearnerDataDir(): String;
begin
  Result := ExpandConstant('{localappdata}\{#AppName}');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Dir: String;
begin
  if CurUninstallStep <> usPostUninstall then
    Exit;
  Dir := LearnerDataDir();
  if not DirExists(Dir) then
    Exit;
  if UninstallSilent() then
  begin
    { A silent uninstall never deletes learner data. }
    Log('Kept learner data in ' + Dir);
    Exit;
  end;
  if MsgBox('Pyobest has been removed.' + #13#10 + #13#10 +
            'Your progress, settings and logs are still in this folder:' + #13#10 +
            Dir + #13#10 + #13#10 +
            'Do you also want to delete them? Choose No to keep them, for example ' +
            'to reinstall Pyobest later.',
            mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
  begin
    if not DelTree(Dir, True, True, True) then
      MsgBox('Some files in ' + Dir + ' could not be deleted. You can delete the folder yourself.',
             mbInformation, MB_OK);
  end
  else
    MsgBox('Your progress and settings were kept in:' + #13#10 + Dir, mbInformation, MB_OK);
end;
