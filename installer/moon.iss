; Kurulum (window.iss) ile kaldırma (goodbye.iss) pencerelerinin ortak çizimi: uygulamadaki ay.
; Resimleri assets/make_setup_moon.py üretir.

[Code]
const
  WIDE = 640; TALL = 440; MIDX = 320; MIDY = 182; RADIUS = 122;  { assets/make_setup_moon.py ile aynı }
  FACE = 248; STEPS = 33; DOTS = 18;
  SWEEP = 1.70; MEET = 2.85;  { iki ışığın yola çıktığı ve altta buluştuğu an, saniye }
  OPENFPS = 32; FLOWFPS = 20; LOOP = 48;
  GROUND = $1A1514; BONE = $DDE6EA; MOONLIGHT = $E6D0C4; LAMP = $8EB8E0;  { $BBGGRR }

type
  TSize = record cx, cy: LongInt; end;
  TStart = record Version: DWORD; Callback: UINT_PTR; NoThread, NoCodecs: BOOL; end;

function SetTimer(Wnd: HWND; Id: UINT_PTR; Wait: UINT; Proc: NativeInt): UINT_PTR; external 'SetTimer@user32.dll stdcall';
function KillTimer(Wnd: HWND; Id: UINT_PTR): BOOL; external 'KillTimer@user32.dll stdcall';
function QueryPerformanceCounter(var Count: Int64): BOOL; external 'QueryPerformanceCounter@kernel32.dll stdcall';
function QueryPerformanceFrequency(var Count: Int64): BOOL; external 'QueryPerformanceFrequency@kernel32.dll stdcall';
function PostMessage(Wnd: HWND; Msg: UINT; W: WPARAM; L: LPARAM): BOOL; external 'PostMessageW@user32.dll stdcall';
function GetCursorPos(var P: TPoint): BOOL; external 'GetCursorPos@user32.dll stdcall';
function ScreenToClient(Wnd: HWND; var P: TPoint): BOOL; external 'ScreenToClient@user32.dll stdcall';
function GetForegroundWindow: HWND; external 'GetForegroundWindow@user32.dll stdcall';
function SetForegroundWindow(Wnd: HWND): BOOL; external 'SetForegroundWindow@user32.dll stdcall';
function AllowSetForegroundWindow(Process: DWORD): BOOL; external 'AllowSetForegroundWindow@user32.dll stdcall';
function SetWindowPos(Wnd: HWND; After: NativeInt; X, Y, W, H: Integer; Flags: UINT): BOOL; external 'SetWindowPos@user32.dll stdcall';
function SystemParametersInfo(Action, Param: UINT; var Value: BOOL; Flags: UINT): BOOL; external 'SystemParametersInfoW@user32.dll stdcall';
function DwmSetWindowAttribute(Wnd: HWND; Attribute: DWORD; var Value: DWORD; Size: DWORD): LongInt; external 'DwmSetWindowAttribute@dwmapi.dll stdcall';
function GetDCEx(Wnd: HWND; Clip: UINT_PTR; Flags: DWORD): HDC; external 'GetDCEx@user32.dll stdcall';
function ReleaseDC(Wnd: HWND; DC: HDC): Integer; external 'ReleaseDC@user32.dll stdcall';
function BitBlt(D: HDC; X, Y, W, H: Integer; S: HDC; SX, SY: Integer; Rop: DWORD): BOOL; external 'BitBlt@gdi32.dll stdcall';
function StretchBlt(D: HDC; X, Y, W, H: Integer; S: HDC; SX, SY, SW, SH: Integer; Rop: DWORD): BOOL; external 'StretchBlt@gdi32.dll stdcall';
function SetStretchBltMode(D: HDC; Mode: Integer): Integer; external 'SetStretchBltMode@gdi32.dll stdcall';
function AlphaBlend(D: HDC; X, Y, W, H: Integer; S: HDC; SX, SY, SW, SH: Integer; Blend: DWORD): BOOL; external 'AlphaBlend@msimg32.dll stdcall';
function CreateFont(H, W, Esc, Orient, Weight: Integer; Italic, Under, Strike, CharSet, Prec, Clip, Quality, Pitch: DWORD; Name: String): HFONT; external 'CreateFontW@gdi32.dll stdcall';
function CreateBitmap(W, H: Integer; Planes, Bits: UINT; var Data: DWORD): HBITMAP; external 'CreateBitmap@gdi32.dll stdcall';
function SelectObject(DC: HDC; Obj: UINT_PTR): UINT_PTR; external 'SelectObject@gdi32.dll stdcall';
function DeleteObject(Obj: UINT_PTR): BOOL; external 'DeleteObject@gdi32.dll stdcall';
function SetBkMode(DC: HDC; Mode: Integer): Integer; external 'SetBkMode@gdi32.dll stdcall';
function SetTextColor(DC: HDC; Color: DWORD): DWORD; external 'SetTextColor@gdi32.dll stdcall';
function BeginPath(DC: HDC): BOOL; external 'BeginPath@gdi32.dll stdcall';
function EndPath(DC: HDC): BOOL; external 'EndPath@gdi32.dll stdcall';
function MoveToEx(DC: HDC; X, Y: Integer; Old: UINT_PTR): BOOL; external 'MoveToEx@gdi32.dll stdcall';
function LineTo(DC: HDC; X, Y: Integer): BOOL; external 'LineTo@gdi32.dll stdcall';
function SelectClipPath(DC: HDC; Mode: Integer): BOOL; external 'SelectClipPath@gdi32.dll stdcall';
function SelectClipRgn(DC: HDC; Region: UINT_PTR): Integer; external 'SelectClipRgn@gdi32.dll stdcall';
function SetDIBColorTable(DC: HDC; First, Count: UINT; var Colors: DWORD): UINT; external 'SetDIBColorTable@gdi32.dll stdcall';
function GetPixel(DC: HDC; X, Y: Integer): DWORD; external 'GetPixel@gdi32.dll stdcall';
function TextOut(DC: HDC; X, Y: Integer; S: String; N: Integer): BOOL; external 'TextOutW@gdi32.dll stdcall';
function GetTextExtent(DC: HDC; S: String; N: Integer; var Size: TSize): BOOL; external 'GetTextExtentPoint32W@gdi32.dll stdcall';
function GdiplusStartup(var Token: UINT_PTR; var Input: TStart; Output: UINT_PTR): Integer; external 'GdiplusStartup@gdiplus.dll stdcall';
procedure GdiplusShutdown(Token: UINT_PTR); external 'GdiplusShutdown@gdiplus.dll stdcall';
function GdipCreateFromHDC(DC: HDC; var G: UINT_PTR): Integer; external 'GdipCreateFromHDC@gdiplus.dll stdcall';
function GdipDeleteGraphics(G: UINT_PTR): Integer; external 'GdipDeleteGraphics@gdiplus.dll stdcall';
function GdipSetSmoothingMode(G: UINT_PTR; Mode: Integer): Integer; external 'GdipSetSmoothingMode@gdiplus.dll stdcall';
function GdipCreatePen1(Color: DWORD; Width: Single; Unit_: Integer; var Pen: UINT_PTR): Integer; external 'GdipCreatePen1@gdiplus.dll stdcall';
function GdipDeletePen(Pen: UINT_PTR): Integer; external 'GdipDeletePen@gdiplus.dll stdcall';
function GdipCreateSolidFill(Color: DWORD; var Brush: UINT_PTR): Integer; external 'GdipCreateSolidFill@gdiplus.dll stdcall';
function GdipDeleteBrush(Brush: UINT_PTR): Integer; external 'GdipDeleteBrush@gdiplus.dll stdcall';
function GdipCreatePath(Mode: Integer; var Path: UINT_PTR): Integer; external 'GdipCreatePath@gdiplus.dll stdcall';
function GdipDeletePath(Path: UINT_PTR): Integer; external 'GdipDeletePath@gdiplus.dll stdcall';
function GdipAddPathBezier(Path: UINT_PTR; X1, Y1, X2, Y2, X3, Y3, X4, Y4: Single): Integer; external 'GdipAddPathBezier@gdiplus.dll stdcall';
function GdipClosePathFigure(Path: UINT_PTR): Integer; external 'GdipClosePathFigure@gdiplus.dll stdcall';
function GdipDrawPath(G, Pen, Path: UINT_PTR): Integer; external 'GdipDrawPath@gdiplus.dll stdcall';
function GdipDrawLine(G, Pen: UINT_PTR; X1, Y1, X2, Y2: Single): Integer; external 'GdipDrawLine@gdiplus.dll stdcall';
function GdipDrawArc(G, Pen: UINT_PTR; X, Y, W, H, Start, Sweep: Single): Integer; external 'GdipDrawArc@gdiplus.dll stdcall';
function GdipDrawEllipse(G, Pen: UINT_PTR; X, Y, W, H: Single): Integer; external 'GdipDrawEllipse@gdiplus.dll stdcall';
function GdipFillEllipse(G, Brush: UINT_PTR; X, Y, W, H: Single): Integer; external 'GdipFillEllipse@gdiplus.dll stdcall';

var
  Window: TSetupForm;
  Custom, Moving, Busy, Held: Boolean;
  Stage, Dial, LeftKey, RightKey: TPanel;
  Canvas, Scene, Name, Light, Veil, Lit, Night, FaceA, FaceB: TBitmap;
  Film, Flow, Rise: TPngImage;
  Timer, Gdip: UINT_PTR;
  BigFont, SmallFont: HFONT;
  AtA, AtB, KindShown, LeftMark, RightMark: Integer;  { işaret: 0 yalnız yazı, 1 aç/kapa, 2 üç nokta, 3 geri }
  Big, Small, Line: String;
  Last, Beat, Rest, Shown: Double;
  Frames: Integer; Spent: Double;
  Opening, Wave, Stream: Double;
  Time, Fade, Goal, Full, Warm, Keys, WordIn, Dot, HotDial, HotLeft, HotRight, Unit1: Double;
  CosA, SinA, C2, S2, C3, S3, C5, S5: array [0..DOTS] of Double;

procedure Arrive(Dt: Double); forward;  { kurulumun ve kaldırmanın bir karelik ilerleyişi }
procedure Depart(Dt: Double); forward;

function S(N: Integer): Integer; begin Result := Round(N * Unit1); end;

function Toward(Now, Aim, Dt, Pace: Double): Double;  { Pace saniyede baştan sona }
begin
  if Moving then begin
    if Aim > Now then Result := Now + Dt / Pace else Result := Now - Dt / Pace;
    if (Aim > Now) = (Result > Aim) then Result := Aim;
  end else
    Result := Aim;
end;

function Soft(X: Double): Double; begin Result := X * X * (3 - 2 * X); end;

function Within(X, From, Till: Double): Double;  { From'da 0, Till'de 1 }
begin
  Result := (X - From) / (Till - From);
  if Result < 0 then Result := 0 else if Result > 1 then Result := 1;
end;

function Glide(X: Double): Double;  { yavaş başlar, hızlanır, yumuşak durur }
begin
  if X < 0.5 then Result := 4 * X * X * X else begin X := 2 - 2 * X; Result := 1 - X * X * X / 2; end;
end;

function Clock: Double;
var N: Int64;
begin
  QueryPerformanceCounter(N);
  Result := N / Beat;
end;

function Mix(A, B: DWORD; K: Double): DWORD;
var I: Integer; P, Q: DWORD;
begin
  Result := 0;
  for I := 2 downto 0 do begin
    P := (A shr (8 * I)) and 255; Q := (B shr (8 * I)) and 255;
    Result := (Result shl 8) or DWORD(Round(P + (Q * 1.0 - P) * K));
  end;
end;

function Argb(Color: DWORD; Alpha: Double): DWORD;
begin
  Result := (DWORD(Round(255 * Alpha)) shl 24) or ((Color and 255) shl 16) or (Color and $FF00) or ((Color shr 16) and 255);
end;

function Blank(W, H: Integer): TBitmap;
begin
  Result := TBitmap.Create;
  Result.Width := W;
  Result.Height := H;
end;

function Picture(Name: String): TPngImage;
var Folder: String; Head: TFileStream; Text: AnsiString; I, At: Integer; Colors: array [0..255] of DWORD;
begin
  Folder := '{app}\moon\';  { kaldırma programı dosya çıkaramaz, resimleri kurulu yerinden okur }
  if not IsUninstaller then begin ExtractTemporaryFile(Name); Folder := '{tmp}\'; end;
  Name := ExpandConstant(Folder) + Name;
  Result := TPngImage.Create;
  Result.LoadFromFile(Name);
  { Okuyucu 256 renklik tabloyu çizim yüzeyine geçirmiyor: dosyanın başındaki PLTE parçasından ver }
  Head := TFileStream.Create(Name, fmOpenRead or fmShareDenyWrite);
  try
    SetLength(Text, 1200);
    Head.ReadBuffer(Text, 1200);
  finally
    Head.Free;
  end;
  At := Pos('PLTE', Text) + 4;
  for I := 0 to 255 do
    Colors[I] := (Ord(Text[At + 3 * I]) shl 16) or (Ord(Text[At + 3 * I + 1]) shl 8) or Ord(Text[At + 3 * I + 2]);
  if (At < 5) or (SetDIBColorTable(Result.Canvas.Handle, 0, 256, Colors[0]) <> 256) then RaiseException(Name);
end;

procedure Fit(Source: TPngImage; Target: TBitmap; Y, H: Integer);  { ekranın ölçeğine bir kez, özenle küçültülür }
begin
  SetStretchBltMode(Target.Canvas.Handle, 4);
  StretchBlt(Target.Canvas.Handle, 0, 0, Target.Width, Target.Height, Source.Canvas.Handle, 0, Y, Source.Width, H, $CC0020);
end;

procedure Cover(X, Y, W, H: Integer; Source: TBitmap; K: Double);
begin
  if K > 0.002 then AlphaBlend(Canvas.Canvas.Handle, X, Y, W, H, Source.Canvas.Handle, 0, 0, W, H, DWORD(Round(255 * K)) shl 16);
end;

{ Halka tepeden başlayıp iki yandan kapanır; ışığın ucu dört katta yumuşar }
procedure DrawReveal(E: Double);
var DC: HDC; I, J: Integer; A, T: Double;
begin
  DC := Canvas.Canvas.Handle;
  for I := 0 to 3 do begin
    A := (Pi + 0.36) * E - 0.09 * I;
    if A > 0.01 then begin
      if A < Pi then begin
        BeginPath(DC);
        MoveToEx(DC, S(MIDX), S(MIDY), 0);
        for J := -12 to 12 do begin
          T := A * J / 12;
          LineTo(DC, Round((MIDX + 700 * Sin(T)) * Unit1), Round((MIDY - 700 * Cos(T)) * Unit1));
        end;
        EndPath(DC);
        SelectClipPath(DC, 5);
      end;
      Cover(0, 0, Canvas.Width, Canvas.Height, Scene, 1.0 / (4 - I));
      SelectClipRgn(DC, 0);
    end;
  end;
end;

procedure Spot(G: UINT_PTR; X, Y, R: Double; Color: DWORD; Alpha: Double);
var Brush: UINT_PTR;
begin
  if Alpha < 0.004 then Exit;
  GdipCreateSolidFill(Argb(Color, Alpha), Brush);
  GdipFillEllipse(G, Brush, X - R, Y - R, 2 * R, 2 * R);
  GdipDeleteBrush(Brush);
end;

{ Filmin bir karesini sahnenin üstüne ışık olarak ekler }
procedure Shine(Source: TPngImage; Frame: Integer; K: Double);
var Step: Integer;
begin
  Step := Source.Width * TALL div WIDE;
  if (Frame < 0) or ((Frame + 1) * Step > Source.Height) or (K < 0.01) then Exit;
  if (Light.Width = Source.Width) then SetStretchBltMode(Light.Canvas.Handle, 3) else SetStretchBltMode(Light.Canvas.Handle, 4);
  StretchBlt(Light.Canvas.Handle, 0, 0, Light.Width, Light.Height, Source.Canvas.Handle, 0, Frame * Step, Source.Width, Step, $CC0020);
  BitBlt(Light.Canvas.Handle, 0, 0, Light.Width, Light.Height, Veil.Canvas.Handle, 0, 0, $EE0086);  { saydamlığı 0 olan noktayı Windows atlar: 1 yap }
  AlphaBlend(Canvas.Canvas.Handle, 0, 0, Light.Width, Light.Height, Light.Canvas.Handle, 0, 0, Light.Width, Light.Height, (DWORD(Round(255 * K)) shl 16) or $01000000);
end;

procedure Glow(G: UINT_PTR; X, Y, R, K: Double);  { iç içe çok soluk daireler: basamaksız parıltı }
var J: Integer; Q: Double;
begin
  for J := 1 to 15 do begin
    Q := J / 15.0;
    Spot(G, X, Y, (1 + R * Q * Q) * Unit1, MOONLIGHT, K * (0.016 + 0.125 * (1 - Q) * (1 - Q)) * (1 - Q * Q * 0.6));
  end;
end;

{ Halkayı yakan iki ışık ve buluştukları andaki parlama }
procedure DrawHeads(G: UINT_PTR; E: Double);
var I, J: Integer; T, X, Y, K, Q, A: Double; Pen: UINT_PTR;
begin
  if (E > 0.001) and (E < 1) then
    for I := 0 to 1 do begin
      K := Within(E, 0, 0.06);
      T := (Pi + 0.36) * E - 0.10;
      if T > Pi then T := Pi;
      X := (MIDX + (2 * I - 1) * RADIUS * Sin(T)) * Unit1; Y := (MIDY - RADIUS * Cos(T)) * Unit1;
      Glow(G, X, Y, 30, K);
      for J := 1 to 5 do begin  { sönerek uzayan kuyruk }
        Q := 0.075 * J;
        if Q > T then Q := T;
        GdipCreatePen1(Argb($FFFFFF, K * 0.30), (3.4 - 0.45 * J) * Unit1, 2, Pen);
        if I = 1 then A := T - Q else A := -T;
        GdipDrawArc(G, Pen, (MIDX - RADIUS) * Unit1, (MIDY - RADIUS) * Unit1, 2 * RADIUS * Unit1, 2 * RADIUS * Unit1, A * 180 / Pi - 90, Q * 180 / Pi);
        GdipDeletePen(Pen);
      end;
      Spot(G, X, Y, 2.2 * Unit1, $FFFFFF, K * 0.9);
    end;
  K := 1 - Within(Opening, MEET, MEET + 0.55);
  if (E = 1) and (K > 0) then Glow(G, MIDX * Unit1, (MIDY + RADIUS) * Unit1, 30 + 34 * (1 - K), 1.5 * K * K);
end;

procedure DrawWave(G: UINT_PTR);  { bir şey tamamlanınca halkadan yayılan ince ışık }
var I: Integer; Q, R: Double; Pen: UINT_PTR;
begin
  for I := 0 to 2 do begin
    Q := Within(Wave, 0.16 * I, 0.68 + 0.16 * I);
    if (Q > 0) and (Q < 1) then begin
      R := RADIUS * Unit1 * (1 + 1.25 * (1 - (1 - Q) * (1 - Q)));
      GdipCreatePen1(Argb(Mix(MOONLIGHT, LAMP, Soft(Warm)), (0.42 - 0.11 * I) * (1 - Q) * (1 - Q)), (1.8 - 0.4 * I) * Unit1, 2, Pen);
      GdipDrawEllipse(G, Pen, MIDX * Unit1 - R, MIDY * Unit1 - R, 2 * R, 2 * R);
      GdipDeletePen(Pen);
    end;
  end;
end;

procedure DrawMoon;
var I, X, Y, N: Integer; At: Double; Swap: TBitmap;
begin
  At := Full * (STEPS - 1);
  I := Trunc(At);
  if I > STEPS - 2 then I := STEPS - 2;
  if AtB = I then begin Swap := FaceA; FaceA := FaceB; FaceB := Swap; AtA := I; AtB := -1; end;
  if AtA <> I then begin Fit(Film, FaceA, I * Film.Width, Film.Width); AtA := I; end;
  if AtB <> I + 1 then begin Fit(Film, FaceB, (I + 1) * Film.Width, Film.Width); AtB := I + 1; end;
  N := FaceA.Width; X := S(MIDX - FACE div 2); Y := S(MIDY - FACE div 2);
  BitBlt(Canvas.Canvas.Handle, X, Y, N, N, FaceA.Canvas.Handle, 0, 0, $CC0020);
  Cover(X, Y, N, N, FaceB, At - I);
  Cover(0, 0, Canvas.Width, Canvas.Height, Lit, Soft(Warm));
end;

{ Halkanın çevresinde süzülen iki ince tel; uygulamadaki dalganın aynısı }
procedure DrawStrands(G: UINT_PTR; Alpha: Double);
var I, J: Integer; Pen, Path: UINT_PTR; K, Amp, P, R0, R, D, X, Y, U, V, OX, OY, OU, OV, W1, W2, W3, W4, W5, W6: Double;
begin
  Amp := 0.012 + 0.030 * Goal * (1 - Warm) + 0.034 * Soft(Warm) + 0.012 * HotDial;
  for I := 1 to 2 do begin
    K := (0.40 + 0.40 * I) * Amp * RADIUS * Unit1;
    R0 := RADIUS * Unit1 + 0.72 * K;
    P := Time * 0.55 + I * 2.1; W1 := Cos(P) * 0.28 * K; W2 := Sin(P) * 0.28 * K;
    P := I * 4.83 - Time * 0.40; W3 := Cos(P) * 0.32 * K; W4 := Sin(P) * 0.32 * K;
    P := Time * 0.70 + I * 8.61; W5 := Cos(P) * 0.22 * K; W6 := Sin(P) * 0.22 * K;
    GdipCreatePath(0, Path);
    OX := 0; OY := 0; OU := 0; OV := 0;
    for J := 0 to DOTS do begin
      R := R0 + S2[J] * W1 + C2[J] * W2 + S3[J] * W3 + C3[J] * W4 + S5[J] * W5 + C5[J] * W6;
      D := 2 * (C2[J] * W1 - S2[J] * W2) + 3 * (C3[J] * W3 - S3[J] * W4) + 5 * (C5[J] * W5 - S5[J] * W6);  { R'nin eğimi }
      X := MIDX * Unit1 + R * CosA[J]; Y := MIDY * Unit1 + R * SinA[J];
      U := (D * CosA[J] - R * SinA[J]) * 2 * Pi / DOTS / 3; V := (D * SinA[J] + R * CosA[J]) * 2 * Pi / DOTS / 3;
      if J > 0 then GdipAddPathBezier(Path, OX, OY, OX + OU, OY + OV, X - U, Y - V, X, Y);
      OX := X; OY := Y; OU := U; OV := V;
    end;
    GdipClosePathFigure(Path);
    GdipCreatePen1(Argb(Mix(MOONLIGHT, LAMP, Soft(Warm)), 0.34 * Alpha), 1.4 * Unit1, 2, Pen);
    GdipDrawPath(G, Pen, Path);
    GdipDeletePen(Pen);
    GdipDeletePath(Path);
  end;
end;

procedure Ring(G: UINT_PTR; X, Y, Hot, Alpha, Inside: Double; Mark: Integer);
var Pen, Brush: UINT_PTR; R: Double; I: Integer; Color: DWORD;
begin
  Color := Mix(MOONLIGHT, LAMP, Soft(Warm));
  if Hot > 0.01 then begin
    R := (11 + 6 * Hot) * Unit1;
    GdipCreateSolidFill(Argb(Color, 0.16 * Hot * Alpha), Brush);
    GdipFillEllipse(G, Brush, X - R, Y - R, 2 * R, 2 * R);
    GdipDeleteBrush(Brush);
  end;
  R := 10 * Unit1;
  GdipCreatePen1(Argb(Color, Alpha), 1.8 * Unit1, 2, Pen);
  GdipDrawEllipse(G, Pen, X - R, Y - R, 2 * R, 2 * R);
  GdipDeletePen(Pen);
  GdipCreateSolidFill(Argb(BONE, Alpha), Brush);
  if Mark = 2 then
    for I := -1 to 1 do GdipFillEllipse(G, Brush, X + (I * 4 - 1.1) * Unit1, Y - 1.1 * Unit1, 2.2 * Unit1, 2.2 * Unit1)
  else if Mark = 3 then begin
    GdipCreatePen1(Argb(BONE, Alpha), 1.6 * Unit1, 2, Pen);
    for I := 0 to 1 do GdipDrawLine(G, Pen, X - 2.2 * Unit1, Y, X + 1.6 * Unit1, Y + (7.6 * I - 3.8) * Unit1);
    GdipDeletePen(Pen);
  end else if Inside > 0.01 then begin
    R := 5.4 * Unit1 * Inside;
    GdipFillEllipse(G, Brush, X - R, Y - R, 2 * R, 2 * R);
  end;
  GdipDeleteBrush(Brush);
end;

function Measure(F: HFONT; T: String): TSize;
var Old: UINT_PTR;
begin
  Old := SelectObject(Canvas.Canvas.Handle, F);
  GetTextExtent(Canvas.Canvas.Handle, T, Length(T), Result);
  SelectObject(Canvas.Canvas.Handle, Old);
end;

procedure Say(F: HFONT; T: String; X, Y: Integer; Middle: Boolean; Alpha: Double);  { Y yazının ortası }
var DC: HDC; Old: UINT_PTR; Z: TSize;
begin
  if (Alpha < 0.01) or (T = '') then Exit;
  Z := Measure(F, T);
  DC := Canvas.Canvas.Handle;
  if Middle then X := X - Z.cx div 2;
  Y := Y - Z.cy div 2;
  Old := SelectObject(DC, F);
  SetBkMode(DC, 1);
  SetTextColor(DC, Mix(GetPixel(DC, X - 1, Y + Z.cy div 2), BONE, Alpha));
  TextOut(DC, X, Y, T, Length(T));
  SelectObject(DC, Old);
end;

function Cm(Name: String): String; begin Result := CustomMessage(Name); end;

procedure DrawWords;
var A: Double;
begin
  A := Soft(WordIn);
  if Big = '' then
    Say(SmallFont, Small, S(MIDX), S(MIDY), True, A * 0.78)
  else begin
    Say(BigFont, Big, S(MIDX), S(MIDY - 12), True, A);
    Say(SmallFont, Small, S(MIDX), S(MIDY + 23), True, A * 0.78);
  end;
end;

procedure DrawKey(G: UINT_PTR; Key: TPanel; Mark: Integer; Hot: Double);
var Inside: Double;
begin
  if not Key.Visible or (Mark = 0) or (Keys < 0.01) then Exit;
  if Mark = 1 then Inside := Soft(Dot) else Inside := 0;
  Ring(G, Key.Left + S(20), Key.Top + Key.Height div 2, Hot, Soft(Keys), Inside, Mark);
end;

procedure SayKey(Key: TPanel; Mark: Integer; Hot: Double);
var Y: Integer;
begin
  Y := Key.Top + Key.Height div 2;
  if Key.Visible then
    if Mark > 0 then
      Say(SmallFont, Key.Caption, Key.Left + S(40), Y, False, Soft(Keys) * (0.78 + 0.22 * Hot))
    else
      Say(SmallFont, Key.Caption, Key.Left + Key.Width div 2, Y, True, Soft(Keys) * (0.62 + 0.38 * Hot));
end;

procedure Show;
var DC: HDC; G: UINT_PTR; E: Double; From: TBitmap; I: Integer;
begin
  E := Soft(Within(Opening, SWEEP, MEET));
  if E < 1 then From := Night else From := Scene;
  BitBlt(Canvas.Canvas.Handle, 0, 0, Canvas.Width, Canvas.Height, From.Canvas.Handle, 0, 0, $CC0020);
  if E < 1 then begin
    if Rise <> nil then Shine(Rise, Trunc(Opening * OPENFPS), 1);
    DrawReveal(E);  { yanan ay tozların üstüne açılır }
  end;
  Cover(S(20), S(18), Name.Width, Name.Height, Name, Soft(Within(Opening, MEET + 0.1, MEET + 0.9)));
  if E = 1 then DrawMoon;
  if Stream > 0 then begin
    I := Trunc(Time * FLOWFPS) mod LOOP;
    if IsUninstaller then I := LOOP - 1 - I;  { kurarken aya akan toz, kaldırırken aydan uzaklaşır }
    Shine(Flow, I, Soft(Stream));
  end;
  GdipCreateFromHDC(Canvas.Canvas.Handle, G);
  GdipSetSmoothingMode(G, 4);
  if Opening < MEET + 1 then DrawHeads(G, E);
  DrawStrands(G, Within(Opening, MEET, MEET + 0.8));
  DrawWave(G);
  DrawKey(G, LeftKey, LeftMark, HotLeft);
  DrawKey(G, RightKey, RightMark, HotRight);
  GdipDeleteGraphics(G);
  DrawWords;
  SayKey(LeftKey, LeftMark, HotLeft);
  SayKey(RightKey, RightMark, HotRight);
  Say(SmallFont, Line, S(MIDX), S(352), True, Soft(Keys) * 0.5);
  Cover(0, 0, Canvas.Width, Canvas.Height, Night, 1 - Soft(Fade));
  DC := GetDCEx(Stage.Handle, 0, 2);
  BitBlt(DC, 0, 0, Canvas.Width, Canvas.Height, Canvas.Canvas.Handle, 0, 0, $CC0020);
  ReleaseDC(Stage.Handle, DC);
end;

function Over(Key: TPanel; P: TPoint): Double;
begin
  Result := 0;
  if Key.Visible and (P.X >= Key.Left) and (P.X < Key.Left + Key.Width) and (P.Y >= Key.Top) and (P.Y < Key.Top + Key.Height) then Result := 1;
end;

procedure Curtain(Closed: DWORD);  { ilk kare hazır olana kadar pencere görünmesin: beyaz parlamasın }
begin
  DwmSetWindowAttribute(Window.Handle, 13, Closed, 4);
end;

{ Yönetici izninden sonra Windows pencereyi dosya gezgininin arkasında açabiliyor ve açılış kaçıyordu:
  ilk karede en öne gel, bir an orada kal, sonra herkes gibi davran }
procedure Lift(On_: Boolean);
begin
  Held := On_;
  if On_ then SetWindowPos(Window.Handle, -1, 0, 0, 0, 0, $13) else SetWindowPos(Window.Handle, -2, 0, 0, 0, 0, $13);
  if On_ then SetForegroundWindow(Window.Handle);
end;

procedure Hover(Dt: Double);
var P: TPoint;
begin
  P.X := -1; P.Y := -1;
  if GetForegroundWindow = Window.Handle then
    if GetCursorPos(P) then ScreenToClient(Stage.Handle, P);
  HotDial := Toward(HotDial, Over(Dial, P), Dt, 0.2);
  HotLeft := Toward(HotLeft, Over(LeftKey, P), Dt, 0.16);
  HotRight := Toward(HotRight, Over(RightKey, P), Dt, 0.16);
end;

procedure Speak(Want: Integer; Ready: Boolean; Dt: Double);  { eski yazı söner, yenisi belirir }
begin
  if KindShown <> Want then begin
    WordIn := Toward(WordIn, 0, Dt, 0.14);
    if WordIn = 0 then KindShown := Want;
  end else if Ready then
    WordIn := Toward(WordIn, 1, Dt, 0.7);
end;

procedure Tick(Wnd: HWND; Msg: UINT; Id: UINT_PTR; Now: DWORD);
var Dt, Began: Double;
begin
  if not Custom or Busy or not Window.Showing then Exit;
  Busy := True;
  try
    Began := Clock;
    Dt := Began - Last;
    if Dt >= Rest then begin
      Last := Began;
      if Dt > 0.1 then Dt := 0.1;
      if Moving then Time := Time + Dt * (1 + 0.8 * Goal);
      { Açılış ve veda ekran hızında; sonra saniyede otuz, dururken on sekiz kare yeter }
      Rest := 0.028;
      if (Keys = 1) and (HotDial = Int(HotDial)) and (HotLeft + HotRight = Int(HotLeft + HotRight)) and (Dot = Int(Dot)) then Rest := 0.052;
      if IsUninstaller then Depart(Dt) else Arrive(Dt);
      Show;
      if Frames = 0 then begin
        Curtain(0);
        Lift(True);
        Shown := Began;
      end else if Held and (Began - Shown > 1.5) then
        Lift(False);
      Frames := Frames + 1; Spent := Spent + Clock - Began;
      if Frames = 150 then Log(Format('Kare: %d mikrosaniye', [Round(1000000 * Spent / Frames)]));
    end;
  except
    Custom := False;
    if Held then Lift(False);
    Stage.Hide;
    if IsUninstaller then Window.Hide;
    Curtain(0);
    Log('Pencere: ' + GetExceptionMessage);
  end;
  Busy := False;
end;

function Area(Owner: TWinControl; X, Y, W, H: Integer): TPanel;
begin
  Result := TPanel.Create(Window);
  Result.Parent := Owner;
  Result.StyleElements := [];
  Result.ParentBackground := False;
  Result.BevelOuter := bvNone;
  Result.Color := GROUND;
  Result.Font.Color := GROUND;
  Result.SetBounds(X, Y, W, H);
end;

function Span(Key: TPanel; Mark: Integer): Integer;
begin
  Result := 0;
  if Key.Visible then Result := S(40) + Measure(SmallFont, Key.Caption).cx;
  if Key.Visible and (Mark > 0) then Result := Result + S(10);
end;

procedure PlaceKeys(Y: Integer);  { görünen düğmeleri yan yana ortalar }
var A, B, Gap: Integer;
begin
  A := Span(LeftKey, LeftMark); B := Span(RightKey, RightMark);
  if (A > 0) and (B > 0) then Gap := S(18) else Gap := 0;
  LeftKey.SetBounds((Canvas.Width - A - B - Gap) div 2, S(Y), A, S(34));
  RightKey.SetBounds(LeftKey.Left + A + Gap, S(Y), B, S(34));
end;

function Font(H: Integer; Name, Older: String): HFONT;
begin
  if not FontExists(Name) then Name := Older;
  Result := CreateFont(-H, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 4, 0, Name);
end;

function Sheet(Name: String; W, H: Integer): TBitmap;
var Raw: TPngImage;
begin
  Result := Blank(S(W), S(H));
  Raw := Picture(Name);
  Fit(Raw, Result, 0, Raw.Height);
  Raw.Free;
end;

procedure Prepare;  { Window belli olduktan sonra bir kez }
var I: Integer; Raw: TBitmap; Start: TStart; Value: DWORD; Enabled: BOOL; Box: TRect; A: Double; Count: Int64;
begin
  Unit1 := ScaleX(1000) / 1000.0;
  Enabled := True;
  SystemParametersInfo($1042, 0, Enabled, 0);  { Windows'ta animasyonlar kapalıysa ay da durur }
  Moving := Enabled;
  Window.ClientWidth := S(WIDE);
  Window.ClientHeight := S(TALL);
  Window.Caption := 'Lumune';
  Value := 1;
  DwmSetWindowAttribute(Window.Handle, 20, Value, 4);  { koyu başlık çubuğu }
  Value := GROUND;
  for I := 35 to 36 do DwmSetWindowAttribute(Window.Handle, I, Value, 4);

  Canvas := Blank(S(WIDE), S(TALL));
  Night := Blank(S(WIDE), S(TALL));
  Night.Canvas.Brush.Color := GROUND;
  Box.Left := 0; Box.Top := 0; Box.Right := Night.Width; Box.Bottom := Night.Height;
  Night.Canvas.FillRect(Box);
  Scene := Sheet('scene.png', WIDE, TALL);
  Name := Sheet('name.png', 120, 40);
  Film := Picture('moon.png');
  Flow := Picture('stream.png');
  Light := Blank(S(WIDE), S(TALL));
  Veil := Blank(S(WIDE), S(TALL));
  Value := $01000000;
  Raw := TBitmap.Create;
  Raw.Handle := CreateBitmap(1, 1, 1, 32, Value);
  SetStretchBltMode(Veil.Canvas.Handle, 3);
  StretchBlt(Veil.Canvas.Handle, 0, 0, Veil.Width, Veil.Height, Raw.Canvas.Handle, 0, 0, 1, 1, $CC0020);
  Raw.Free;
  FaceA := Blank(S(FACE), S(FACE));
  FaceB := Blank(S(FACE), S(FACE));
  AtA := -1; AtB := -1;
  for I := 0 to DOTS do begin
    A := 2 * Pi * I / DOTS;
    CosA[I] := Cos(A); SinA[I] := Sin(A); C2[I] := Cos(2 * A); S2[I] := Sin(2 * A);
    C3[I] := Cos(3 * A); S3[I] := Sin(3 * A); C5[I] := Cos(5 * A); S5[I] := Sin(5 * A);
  end;
  BigFont := Font(S(42), 'Segoe UI Variable Display Light', 'Segoe UI Light');
  SmallFont := Font(S(14), 'Segoe UI Variable Text', 'Segoe UI');
  Start.Version := 1;
  if GdiplusStartup(Gdip, Start, 0) <> 0 then RaiseException('GDI+');

  Stage := Area(Window, 0, 0, S(WIDE), S(TALL));
  Dial := Area(Stage, S(MIDX - RADIUS), S(MIDY - RADIUS), S(2 * RADIUS), S(2 * RADIUS));
  LeftKey := Area(Stage, 0, S(381), 1, 1);
  RightKey := Area(Stage, 0, S(381), 1, 1);
  LeftKey.Cursor := crHand;
  RightKey.Cursor := crHand;
  Wave := 1;
  Opening := MEET + 9;
  if not Moving then Fade := 1;
  QueryPerformanceFrequency(Count);
  Beat := Count;
  Last := Clock;
end;

procedure StartDrawing;  { zamanlayıcı kurulursa çizim başlar }
begin
  Timer := SetTimer(0, 0, 15, CreateCallback(@Tick));
  Custom := Timer <> 0;
  Stage.Visible := Custom;
  if Custom then Curtain(1);
end;

procedure StopDrawing;
begin
  Custom := False;
  if Timer <> 0 then KillTimer(0, Timer);
  if BigFont <> 0 then DeleteObject(BigFont);
  if SmallFont <> 0 then DeleteObject(SmallFont);
  if Gdip <> 0 then GdiplusShutdown(Gdip);
end;
