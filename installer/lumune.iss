; Lumune-Setup.exe tarifi (Inno Setup 7). Derlemek için: build_exe.ps1
#ifndef Source
  #define Source "..\dist\Lumune"
#endif
#define Version GetStringFileInfo(Source + "\Lumune.exe", "ProductVersion")

#define AppGuid "7C0B5F0E-3B0B-4E0C-9D57-5B7E3C1A9A41"
#define Mutex "LumuneRunning"
#define SettingsFolder "Lumune"

[Setup]
AppId={{{#AppGuid}}
AppName=Lumune
AppVersion={#Version}
AppVerName=Lumune {#Version}
AppPublisher=A-GorkemDogan
VersionInfoVersion={#Version}
DefaultDirName={autopf}\Lumune
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableDirPage=no
ShowLanguageDialog=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
; Yönetici izni yalnız güvenlik duvarı kuralı ve Program Files için
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
UsedUserAreasWarning=no
AppMutex={#Mutex}
OutputDir=..\dist
OutputBaseFilename=Lumune-Setup
Compression=lzma2/max
SolidCompression=yes
SetupIconFile=..\assets\lumune.ico
UninstallDisplayIcon={app}\Lumune.exe
WizardStyle=modern dark
WizardBackColor=#14151A
WizardImageFile=side.png
WizardSmallImageFile=small.png

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
en.Allowing=Letting your bulb connect to this computer...
tr.Allowing=Ampulün bu bilgisayara bağlanmasına izin veriliyor...

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

#include "moon.iss"
#include "window.iss"
#include "goodbye.iss"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Lumune"; Filename: "{app}\Lumune.exe"; AppUserModelID: "Lumune.App"
Name: "{autodesktop}\Lumune"; Filename: "{app}\Lumune.exe"; AppUserModelID: "Lumune.App"; Tasks: desktopicon

[Registry]
; "Windows ile birlikte başlasın" açıksa kaldırırken onu da sil
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Lumune"; ValueType: none; Flags: uninsdeletevalue dontcreatekey

[Run]
; Ampul bilgisayara geri bağlanır. Yalnız ev ağından gelen bağlantıya izin verilir.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=all program=""{app}\Lumune.exe"""; Flags: runhidden; StatusMsg: "{cm:Allowing}"; Check: IsAdminInstallMode
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Lumune"" dir=in action=allow program=""{app}\Lumune.exe"" protocol=TCP remoteip=localsubnet profile=any"; Flags: runhidden; StatusMsg: "{cm:Allowing}"; Check: IsAdminInstallMode
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Lumune"" dir=in action=allow program=""{app}\Lumune.exe"" protocol=UDP remoteip=localsubnet profile=any"; Flags: runhidden; StatusMsg: "{cm:Allowing}"; Check: IsAdminInstallMode
Filename: "{app}\Lumune.exe"; Description: "{cm:LaunchProgram,Lumune}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Qt'nin arayüzü hızlı açmak için sakladığı kopya; içinde kişisel bir şey yok ama iz kalmasın
Type: filesandordirs; Name: "{localappdata}\{#SettingsFolder}\cache"
Type: dirifempty; Name: "{localappdata}\{#SettingsFolder}"
Type: files; Name: "{app}\installed"

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=all program=""{app}\Lumune.exe"""; Flags: runhidden; RunOnceId: "Firewall"; Check: IsAdminInstallMode
