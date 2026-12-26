[Files]
; Kurulum penceresi: uygulamadaki ay. Ortasına basınca kurar, kurulum ilerledikçe hilalden dolunaya dolar.
; Asıl sihirbaz altta olduğu gibi durur (Enter, Esc ve sessiz kurulum onunla çalışır); çizim bir yerde
; takılırsa üstünden çekilir ve kurulum bildiğimiz pencereyle sürer.
Source: "scene.png"; Flags: dontcopy
Source: "name.png"; Flags: dontcopy
Source: "lit.png"; Flags: dontcopy
Source: "moon.png"; Flags: dontcopy
Source: "stream.png"; Flags: dontcopy
Source: "opening.png"; Flags: dontcopy

[CustomMessages]
en.Install=Install
tr.Install=Kur
en.Update=Update
tr.Update=Güncelle
en.Open=Open
tr.Open=Aç
en.Motto=Your screen's light, in your room
tr.Motto=Ekranının ışığı, odanda
en.Installing=Installing
tr.Installing=Kuruluyor
en.Ready=Lumune is ready
tr.Ready=Lumune hazır
en.DesktopIcon=Add a desktop icon
tr.DesktopIcon=Masaüstüne simge koy
en.Folder=Change folder
tr.Folder=Klasörü değiştir
en.Where=Where should Lumune be installed?
tr.Where=Lumune nereye kurulsun?
en.Later=Not now
tr.Later=Şimdi değil

[Code]
var
  Desktop: Boolean;
  PageNow: Integer;

function Shorten(T: String): String;
begin
  Result := T;
  if Length(T) > 64 then Result := Copy(T, 1, 26) + '...' + Copy(T, Length(T) - 33, 34);
end;

procedure Words;
begin
  case KindShown of
    0: begin
      if WizardForm.PrevAppDir <> '' then Big := Cm('Update') else Big := Cm('Install');
      Small := Cm('Motto');
    end;
    1: begin
      Big := IntToStr(Round(100 * Full));
      if ActiveLanguage = 'tr' then Big := '%' + Big else Big := Big + '%';
      Small := Cm('Installing');
    end;
  else
    Big := Cm('Open'); Small := Cm('Ready');
  end;
  Line := '';
  if PageNow = wpSelectDir then Line := Shorten(WizardForm.DirEdit.Text);
end;

procedure Arrive(Dt: Double);
var Want: Integer; Aim: Double;
begin
  Fade := Toward(Fade, 1, Dt, 0.9);
  if (Opening < MEET) and (Opening + Dt >= MEET) then Wave := 0;
  if PageNow <> wpSelectDir then Opening := Opening + 6 * Dt else Opening := Opening + Dt;
  Wave := Toward(Wave, 1, Dt, 1.5);
  if PageNow = wpInstalling then Stream := Toward(Stream, 1, Dt, 1.2) else Stream := Toward(Stream, 0, Dt, 0.7);
  Hover(Dt);

  if Moving then Full := Full + (Goal - Full) * Dt / (Dt + 0.30) else Full := Goal;
  Want := 0;
  if PageNow <> wpSelectDir then Want := 1;
  if (PageNow = wpFinished) and (Full > 0.985) then begin
    Want := 2;
    if (Warm = 0) and Moving then Wave := 0;
    Warm := Toward(Warm, 1, Dt, 1.6);
  end;
  Speak(Want, Opening > MEET - 0.15, Dt);
  Words;

  Aim := 0;
  if ((PageNow = wpSelectDir) and (Opening > MEET + 0.35)) or (Warm > 0.6) then Aim := 1;
  Keys := Toward(Keys, Aim, Dt, 0.4);
  if Desktop then Dot := Toward(Dot, 1, Dt, 0.22) else Dot := Toward(Dot, 0, Dt, 0.22);

  if Opening < MEET + 1 then Rest := 0
  else if (PageNow = wpInstalling) and Moving then Rest := 0.043
  else if PageNow <> wpSelectDir then Rest := 0.028;
end;

procedure Press; begin PostMessage(WizardForm.NextButton.Handle, $F5, 0, 0); end;

procedure DialClick(Sender: TObject);
begin
  if (PageNow = wpSelectDir) or (PageNow = wpFinished) then Press;
end;

function NextButtonClick(CurPageID: Integer): Boolean;  { açılış sürerken basılırsa önce açılış atlanır }
begin
  Result := not Custom or (CurPageID <> wpSelectDir) or (Opening > MEET);
  if not Result then begin Opening := MEET; Wave := 0; end;
  if CurPageID = wpFinished then AllowSetForegroundWindow($FFFFFFFF);  { "Aç": uygulama önde açılabilsin }
end;

procedure LeftClick(Sender: TObject);
begin
  if PageNow = wpSelectDir then
    Desktop := not Desktop
  else if PageNow = wpFinished then begin
    if WizardForm.RunList.Items.Count > 0 then WizardForm.RunList.Checked[0] := False;
    Press;
  end;
end;

procedure RightClick(Sender: TObject);
var Dir: String;
begin
  Dir := WizardForm.DirEdit.Text;
  if (PageNow = wpSelectDir) and BrowseForFolder(Cm('Where'), Dir, False) then begin
    if CompareText(ExtractFileName(RemoveBackslash(Dir)), 'Lumune') <> 0 then Dir := AddBackslash(Dir) + 'Lumune';
    WizardForm.DirEdit.Text := Dir;
  end;
end;

procedure OpenWindow;
begin
  Window := WizardForm;
  Prepare;
  Lit := Sheet('lit.png', WIDE, TALL);
  Dial.OnClick := @DialClick;
  LeftKey.OnClick := @LeftClick;
  RightKey.OnClick := @RightClick;
  WizardForm.DirEdit.TabStop := False;
  WizardForm.DirBrowseButton.TabStop := False;
  WizardForm.CancelButton.TabStop := False;
  WizardForm.RunList.TabStop := False;
  Desktop := WizardIsTaskSelected('desktopicon') or (WizardForm.PrevAppDir = '');
  if Moving and (WizardForm.PrevAppDir = '') then begin  { güncellerken uzun açılış yok }
    Opening := 0;
    Rise := Picture('opening.png');
    Fade := 1;
  end;
  StartDrawing;
end;

procedure InitializeWizard;
begin
  if WizardSilent then Exit;
  try
    OpenWindow;
  except
    Log('Pencere: ' + GetExceptionMessage);
    if Stage <> nil then Stage.Hide;
    Curtain(0);
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := Custom and (PageID = wpSelectTasks);
  if Result then
    if Desktop then WizardSelectTasks('desktopicon') else WizardSelectTasks('!desktopicon');
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if not Custom then Exit;
  PageNow := CurPageID;
  { Beklenmeyen bir şey sorulacaksa (açık dosya, yeniden başlatma) bildiğimiz pencere görünsün }
  Stage.Visible := (CurPageID = wpSelectDir) or (CurPageID = wpInstalling) or ((CurPageID = wpFinished) and not WizardForm.YesRadio.Visible);
  if CurPageID = wpFinished then Goal := 1;
  if not Stage.Visible then Curtain(0);
  LeftKey.Visible := (PageNow = wpSelectDir) or (PageNow = wpFinished);
  RightKey.Visible := PageNow = wpSelectDir;
  RightKey.Caption := Cm('Folder'); RightMark := 2;
  if PageNow = wpSelectDir then begin
    LeftKey.Caption := Cm('DesktopIcon'); LeftMark := 1;
    PlaceKeys(381);
  end else begin
    LeftKey.Caption := Cm('Later'); LeftMark := 0;
    PlaceKeys(366);
  end;
  if LeftKey.Visible then Dial.Cursor := crHand else Dial.Cursor := crDefault;
  if Stage.Visible then begin
    Stage.BringToFront;
    if WizardForm.NextButton.CanFocus then WizardForm.ActiveControl := WizardForm.NextButton;
  end;
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
begin
  if MaxProgress > 0 then Goal := CurProgress * 1.0 / MaxProgress;
end;

procedure DeinitializeSetup; begin StopDrawing; end;
