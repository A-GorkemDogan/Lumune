# Lumune.exe derler -> dist\Lumune\Lumune.exe. Ara dosyalar build klasorunde kalir.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (Get-Process -Name Lumune -ErrorAction SilentlyContinue) { throw "Lumune acik. Once tepsideki simgeden Cik." }
New-Item -ItemType Directory -Force build\tmp | Out-Null
$env:TMP = $env:TEMP = "$PSScriptRoot\build\tmp"
$env:PYINSTALLER_CONFIG_DIR = "$PSScriptRoot\build\pyi"
$python = @(".python\python.exe", ".venv\Scripts\python.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $python) { $python = "python" }
& $python -B -m PyInstaller --noconfirm --log-level WARN --workpath build\work --distpath dist lumune.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$size = (Get-ChildItem dist\Lumune -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
"Hazir: dist\Lumune\Lumune.exe ({0:N0} MB)" -f $size

# Kurulum dosyasi: Inno Setup varsa dist\Lumune-Setup.exe de uretilir.
$iscc = @("build\inno\ISCC.exe", "$env:ProgramFiles\Inno Setup 7\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    & $iscc /Qp installer\lumune.iss
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    "Hazir: dist\Lumune-Setup.exe ({0:N0} MB)" -f ((Get-Item dist\Lumune-Setup.exe).Length / 1MB)
}
