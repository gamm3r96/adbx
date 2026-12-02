<# install.ps1 — Windows dependency installer. Usage: .\install.ps1 [-Yes] #>
param([switch]$Yes)
$ErrorActionPreference = "Stop"

function Have($cmd) { $null -ne (Get-Command $cmd -ErrorAction SilentlyContinue) }
function Ok($n,$v)   { Write-Host "  " -NoNewline; Write-Host "✓" -ForegroundColor Green -NoNewline; " $($n.PadRight(22)) $v" | Write-Host }
function Miss($n,$v) { Write-Host "  " -NoNewline; Write-Host "✗" -ForegroundColor Red   -NoNewline; " $($n.PadRight(22)) $v" | Write-Host }
function Warn($n,$v) { Write-Host "  " -NoNewline; Write-Host "!" -ForegroundColor Yellow -NoNewline; " $($n.PadRight(22)) $v" | Write-Host }

Write-Host "── adbx dependency check ─────────────────────────────────"
$missing = @()

if (Have python) { Ok "python" ((python --version 2>&1) -replace 'Python ','') }
elseif (Have py) { Ok "py" ((py --version 2>&1) -replace 'Python ','') }
else { Miss "python" "not found"; $missing += "python" }

if (Have adb) { Ok "adb" ((adb version) | Select-Object -First 1) }
else { Miss "adb" "not found"; $missing += "adb" }

$haveAapt = $false
if (Have aapt2) { Ok "aapt2" (Get-Command aapt2).Source; $haveAapt = $true }
elseif (Have aapt) { Warn "aapt" (Get-Command aapt).Source; $haveAapt = $true }
elseif ($env:ANDROID_HOME -and (Test-Path "$env:ANDROID_HOME\build-tools")) {
    $v = Get-ChildItem "$env:ANDROID_HOME\build-tools" -Directory | Sort-Object Name -Descending | Select-Object -First 1
    if ($v -and (Test-Path "$($v.FullName)\aapt2.exe")) {
        Ok "aapt2" "$($v.FullName)\aapt2.exe"; $haveAapt = $true
    }
}
if (-not $haveAapt) { Miss "aapt2 / aapt" "not found"; $missing += "aapt" }

if (Have pytest) { Ok "pytest" ((pytest --version) -split "`n")[0] }
else { Miss "pytest" "not found (tests only)"; $missing += "pytest" }

Write-Host ""
if ($missing.Count -eq 0) { Write-Host "✓ Everything present."; exit 0 }
Write-Host "Missing: $($missing -join ', ')"

$choco = Have choco; $scoop = Have scoop
if (-not $choco -and -not $scoop) {
    Write-Host "`nNo package manager. Install winget / Chocolatey / Scoop first." -ForegroundColor Yellow
    exit 2
}

$cmds = @()
if ($choco) {
    if ($missing -contains "python") { $cmds += "choco install -y python --version=3.11.9" }
    if ($missing -contains "adb")    { $cmds += "choco install -y adb" }
    if ($missing -contains "aapt")   { $cmds += "choco install -y android-sdk-build-tools" }
    if ($missing -contains "pytest") { $cmds += "python -m pip install --user pytest" }
} elseif ($scoop) {
    if ($missing -contains "python") { $cmds += "scoop install python" }
    if ($missing -contains "adb")    { $cmds += "scoop install adb" }
    if ($missing -contains "pytest") { $cmds += "python -m pip install --user pytest" }
    if ($missing -contains "aapt")   { Write-Host "  aapt2 — install Android Studio or SDK build-tools" -ForegroundColor Yellow }
}

Write-Host "`n── planned commands ──────────────────────────────────────"
$cmds | ForEach-Object { Write-Host "  > $_" }
Write-Host ""
if (-not $Yes) { Write-Host "Dry run — re-run with -Yes to execute."; exit 0 }

foreach ($c in $cmds) { Write-Host "▶ $c"; Invoke-Expression $c }

Write-Host "`n── verification ──────────────────────────────────────────"
if (Have python) { Ok "python" (python --version) }
if (Have adb)    { Ok "adb"    ((adb version) | Select-Object -First 1) }
if (Have pytest) { Ok "pytest" ((pytest --version) -split "`n")[0] }
Write-Host "`nDone. Try: .\adbx banner"