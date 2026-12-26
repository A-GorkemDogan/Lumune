[Files]
; Kaldırma penceresi: ay küçülür, halkası söner, tozları karanlığa dağılır.
; Windows'un "Program ekle/kaldır" listesi de bunu açar: kurulum, kaldırma komutunu QUIETLY ile yazar. Inno'nun
; kendi soru kutuları böylece çıkmaz; çizim takılırsa sade kutularla sorulur. /SILENT ile kaldıranlar hiçbirini görmez.
Source: "scene.png"; DestDir: "{app}\moon"; Flags: ignoreversion
Source: "name.png"; DestDir: "{app}\moon"; Flags: ignoreversion
Source: "moon.png"; DestDir: "{app}\moon"; Flags: ignoreversion
Source: "stream.png"; DestDir: "{app}\moon"; Flags: ignoreversion
Source: "opening.png"; DestDir: "{app}\moon"; Flags: ignoreversion

[CustomMessages]
en.Remove=Uninstall
tr.Remove=Kaldır
en.Sure=Remove Lumune?
tr.Sure=Lumune silinsin mi?
en.Tidy=Delete my settings too
tr.Tidy=Ayarlarımı da sil
en.Stay=Cancel
tr.Stay=Vazgeç
en.Closing=Closing Lumune
tr.Closing=Lumune kapanıyor
en.CloseFirst=Close Lumune to continue
tr.CloseFirst=Devam için Lumune kapatılmalı
en.Removing=Removing
tr.Removing=Kaldırılıyor
en.Bye=Goodbye
tr.Bye=Hoşça kal
en.Removed=Lumune was removed
tr.Removed=Lumune kaldırıldı
en.Leftover=Some files could not be deleted
tr.Leftover=Bazı dosyalar silinemedi

[Code]
const
  QUIETLY = '/VERYSILENT /NORESTART /MOON';
  ASKING = 0; CLOSING = 1; REMOVING = 2; PARTING = 3; LEAVING = 4; ENDED = 5;  { pencerenin aşamaları }

type
  TMsg = record Wnd: HWND; Message: UINT; W: WPARAM; L: LPARAM; Time: DWORD; At: TPoint; Extra: DWORD; end;

function GetMessage(var M: TMsg; Wnd: HWND; First, Last: UINT): LongInt; external 'GetMessageW@user32.dll stdcall';
function TranslateMessage(var M: TMsg): BOOL; external 'TranslateMessage@user32.dll stdcall';
function DispatchMessage(var M: TMsg): NativeInt; external 'DispatchMessageW@user32.dll stdcall';

var
  Phase: Integer;
  Ours, Tidy, Gone, Leftover: Boolean;
  Wane, Waited, Quiet: Double;

procedure DepartWords;
begin
  Big := '';
  case KindShown of
    ASKING: begin Big := Cm('Remove'); Small := Cm('Sure'); end;
    CLOSING: if Waited < 12 then Small := Cm('Closing') else Small := Cm('CloseFirst');
    REMOVING: Small := Cm('Removing');
  else
    Big := Cm('Bye');
    if Leftover then Small := Cm('Leftover') else Small := Cm('Removed');
  end;
end;

procedure Depart(Dt: Double);
var Want: Integer; Aim: Double;
begin
  Hover(Dt);
  if Phase = LEAVING then Fade := Toward(Fade, 0, Dt, 0.5) else Fade := Toward(Fade, 1, Dt, 0.9);
  Wave := Toward(Wave, 1, Dt, 1.5);
  Want := Phase;
  if Want > PARTING then Want := PARTING;
  case Phase of
    CLOSING: begin
      Waited := Waited + Dt;
      if CheckForMutexes('{#Mutex}') then Quiet := 0 else Quiet := Quiet + Dt;
      if Quiet > 0.8 then Phase := REMOVING;  { kapandı; dosyalarını da bıraksın }
    end;
    REMOVING: begin
      Wane := Toward(Wane, 1, Dt, 2.4);
      Full := 1 - Soft(Wane);
      Goal := Sin(Pi * Wane);
      if Gone and (Wane = 1) then begin
        Phase := PARTING;
        Waited := 0;
        if Moving then begin Opening := MEET + 0.95; Wave := 0; end else Opening := 0;
      end;
    end;
    PARTING: begin
      { açılış filmi geriye sarılır, sonunda yavaşlar: son tozlar yazının çevresinde söner }
      Opening := Opening - Dt * (0.60 + 0.80 * Soft(Within(Opening, 0.7, 2.0)));
      if Opening <= 0 then begin Opening := 0; Waited := Waited + Dt; end;
      if (Waited > 1.2) and (Moving or (Waited > 3)) then Phase := LEAVING;
    end;
    LEAVING: if Fade = 0 then Phase := ENDED;
  end;
  if Phase = REMOVING then Stream := Toward(Stream, 1, Dt, 1.0) else Stream := Toward(Stream, 0, Dt, 0.7);
  Speak(Want, (Fade > 0.5) and ((Phase < PARTING) or (Opening < 1.4)), Dt);
  DepartWords;
  Aim := 0;
  if (Phase = ASKING) and (Fade > 0.7) then Aim := 1;
  Keys := Toward(Keys, Aim, Dt, 0.4);
  if Tidy then Dot := Toward(Dot, 1, Dt, 0.22) else Dot := Toward(Dot, 0, Dt, 0.22);
  if (Phase = PARTING) and (Opening > 0) then Rest := 0
  else if (Phase = REMOVING) and Moving then Rest := 0.043;
end;

procedure Agree(Sender: TObject);
var Code: Integer;
begin
  if (Phase = ASKING) and (Fade = 1) then begin
    Dial.Cursor := crDefault; LeftKey.Cursor := crDefault; RightKey.Cursor := crDefault;
    Wave := 0;
    if CheckForMutexes('{#Mutex}') then begin
      Phase := CLOSING;
      Exec(ExpandConstant('{app}\Lumune.exe'), '--quit', '', SW_HIDE, ewNoWait, Code);
    end else
      Phase := REMOVING;
  end else if (Phase = PARTING) and (Opening < 1.4) then
    Phase := LEAVING;
end;

procedure Toggle(Sender: TObject); begin if Phase = ASKING then Tidy := not Tidy; end;

procedure Refuse(Sender: TObject);
begin
  if Phase < REMOVING then Phase := ENDED else if Phase = PARTING then Phase := LEAVING;
end;

procedure CloseAsked(Sender: TObject; var CanClose: Boolean); begin CanClose := False; Refuse(nil); end;

procedure KeyPressed(Sender: TObject; var Key: Word; Shift: TShiftState);
begin
  if Key = 27 then Refuse(nil) else if (Key = 13) or (Key = 32) then Agree(nil);
end;

procedure WaitFor(Till: Integer);  { pencere o aşamaya gelene kadar yaşasın }
var M: TMsg;
begin
  while Custom and (Phase < Till) do
    if GetMessage(M, 0, 0, 0) > 0 then begin
      TranslateMessage(M);
      DispatchMessage(M);
    end else
      Phase := ENDED;
end;

function SettingsFile: String; begin Result := ExpandConstant('{userappdata}\{#SettingsFolder}\settings.json'); end;

procedure OpenGoodbye;
begin
  Window := CreateCustomForm(WIDE, TALL, True, True);
  Prepare;
  Rise := Picture('opening.png');
  Window.Position := poScreenCenter;
  Window.KeyPreview := True;
  Window.OnKeyDown := @KeyPressed;
  Window.OnCloseQuery := @CloseAsked;
  Full := 1;
  Dial.Caption := Cm('Remove'); Dial.Cursor := crHand; Dial.OnClick := @Agree;
  LeftKey.Caption := Cm('Tidy'); LeftMark := 1; LeftKey.OnClick := @Toggle;
  LeftKey.Visible := FileExists(SettingsFile);
  RightKey.Caption := Cm('Stay'); RightMark := 3; RightKey.OnClick := @Refuse;
  PlaceKeys(374);
  StartDrawing;
  if Custom then Window.Show;
end;

function InitializeUninstall: Boolean;
var Code: Integer;
begin
  Result := True;
  if not UninstallSilent then begin  { klasördeki kaldırma programına çift tıklandı: aynı pencereyle baştan }
    Result := not Exec(ExpandConstant('{uninstallexe}'), QUIETLY, ExpandConstant('{sys}'), SW_SHOWNORMAL, ewNoWait, Code);
    Exit;
  end;
  Ours := Pos('/MOON', Uppercase(GetCmdTail)) > 0;
  if not Ours then Exit;
  try
    OpenGoodbye;
    WaitFor(REMOVING);
  except
    Custom := False;
    Log('Pencere: ' + GetExceptionMessage);
  end;
  if Custom then
    Result := Phase = REMOVING
  else
    Result := MsgBox(FmtMessage(SetupMessage(msgConfirmUninstall), ['Lumune']), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if not Ours then Exit;
  if (CurUninstallStep = usPostUninstall) and Tidy then begin
    DeleteFile(SettingsFile);
    RemoveDir(ExtractFileDir(SettingsFile));  { içinde başka bir şey varsa kalır }
  end;
  if CurUninstallStep = usDone then begin
    Leftover := FileExists(ExpandConstant('{app}\Lumune.exe'));
    Gone := True;
    if Custom then WaitFor(ENDED)
    else MsgBox(FmtMessage(SetupMessage(msgUninstalledAll), ['Lumune']), mbInformation, MB_OK);
  end;
end;

procedure DeinitializeUninstall;
begin
  if Window <> nil then Window.Hide;
  StopDrawing;
end;

{ Windows'un listesindeki komut, kaldırma programını bu pencereyle açsın }
procedure CurStepChanged(CurStep: TSetupStep);
var Key, Stamp: String;
begin
  { Uygulama ilk açılışta bununla karşılar: her yeni kurulumda başka, güncellemede aynı kalır }
  Stamp := ExpandConstant('{app}\installed');
  if (CurStep = ssPostInstall) and not FileExists(Stamp) then
    SaveStringToFile(Stamp, GetDateTimeString('yyyymmddhhnnss', #0, #0), False);
  Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#AppGuid}}_is1';
  if (CurStep = ssPostInstall) and RegValueExists(HKA, Key, 'UninstallString') then
    RegWriteStringValue(HKA, Key, 'UninstallString', '"' + ExpandConstant('{uninstallexe}') + '" ' + QUIETLY);
end;
