<#
.SYNOPSIS
    Build the Pyobest Windows release: clean, PyInstaller one-folder build, self-test,
    smoke test and (when Inno Setup is installed) the installer.

.DESCRIPTION
    The build only counts as successful when the frozen Pyobest.exe passes
    --self-test (every level's solutions and wrong attempts through the real worker
    process) and the two-launch --smoke-test. Nothing is downloaded or installed.

    One-time setup in a fresh checkout:
        python -m venv .venv
        .venv\Scripts\python -m pip install -e .[dev,build]

.PARAMETER Python
    Python interpreter that has the build extra installed (default: .venv in the repo).

.PARAMETER SkipSmokeTest
    Skip the two-launch window smoke test (the self-test always runs).

.PARAMETER SkipInstaller
    Do not compile the installer even if Inno Setup is installed.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\build_windows.ps1
#>
[CmdletBinding()]
param(
    [string]$Python = "",
    [switch]$SkipSmokeTest,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not $Python) { $Python = Join-Path $Root ".venv\Scripts\python.exe" }

function Step([string]$Text) { Write-Host ""; Write-Host "==> $Text" -ForegroundColor Cyan }
function Fail([string]$Text) { Write-Host ""; Write-Host "BUILD FAILED: $Text" -ForegroundColor Red; exit 1 }

# ----- checks -------------------------------------------------------------------------
if (-not (Test-Path $Python)) {
    Fail "Python not found at $Python. Create the venv first: python -m venv .venv; .venv\Scripts\python -m pip install -e .[dev,build]"
}
& $Python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    Fail "PyInstaller is not installed for $Python. Run: $Python -m pip install -e .[build]"
}
$Version = (& $Python -c "import sys; sys.path.insert(0, 'src'); import pyobest; print(pyobest.__version__)").Trim()
if (-not $Version) { Fail "Could not read pyobest.__version__." }
Write-Host "Pyobest $Version" -ForegroundColor Green

# ----- 1. clean ---------------------------------------------------------------------------
Step "Cleaning build\ and dist\"
foreach ($dir in @("build", "dist")) {
    if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
}

# ----- 2. PyInstaller -----------------------------------------------------------------------
Step "Building with PyInstaller (one folder)"
& $Python -m PyInstaller packaging\pyobest.spec --noconfirm --clean --distpath dist --workpath build\pyinstaller --log-level WARN
if ($LASTEXITCODE -ne 0) { Fail "PyInstaller exited with code $LASTEXITCODE." }
$Exe = Join-Path $Root "dist\Pyobest\Pyobest.exe"
if (-not (Test-Path $Exe)) { Fail "$Exe was not created." }
$SizeMB = [math]::Round(((Get-ChildItem -Recurse "dist\Pyobest" | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "Built $Exe ($SizeMB MB in dist\Pyobest)"

$Reports = Join-Path $Root "build\reports"
New-Item -ItemType Directory -Force $Reports | Out-Null

# Pyobest.exe is a window app (no console), so results come back as exit code + report file.
function Invoke-Pyobest([string[]]$AppArgs) {
    $quoted = $AppArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
    $proc = Start-Process -FilePath $Exe -ArgumentList $quoted -Wait -PassThru
    return $proc.ExitCode
}

# ----- 3. self-test (required) ----------------------------------------------------------------
Step "Self-test of the frozen build (all levels through the real worker)"
$SelfReport = Join-Path $Reports "self-test.txt"
$SelfData = Join-Path $Reports "self-test-data"
$env:PYOBEST_DATA_DIR = $SelfData  # never the real user data folder
try {
    $code = Invoke-Pyobest @("--self-test", "--report", $SelfReport)
} finally {
    Remove-Item Env:PYOBEST_DATA_DIR -ErrorAction SilentlyContinue
}
if (Test-Path $SelfReport) { Get-Content $SelfReport | ForEach-Object { Write-Host "    $_" } }
if ($code -ne 0) { Fail "Pyobest.exe --self-test exited with code $code." }

# ----- 4. smoke test of the window (two launches) ---------------------------------------------
if (-not $SkipSmokeTest) {
    Step "Smoke test of the frozen window (setup launch, then verify launch)"
    $SmokeData = Join-Path $Reports "smoke-data"
    foreach ($phase in @("setup", "verify")) {
        $report = Join-Path $Reports "smoke-$phase.json"
        $code = Invoke-Pyobest @("--smoke-test", $phase, "--report", $report, "--data-dir", $SmokeData)
        if (-not (Test-Path $report)) { Fail "Smoke test '$phase' wrote no report (exit code $code)." }
        $result = Get-Content $report -Raw | ConvertFrom-Json
        foreach ($check in $result.checks.PSObject.Properties) {
            $mark = if ($check.Value) { "OK  " } else { "FAIL" }
            Write-Host "    $mark $phase / $($check.Name)"
        }
        if ($code -ne 0) { Fail "Smoke test '$phase' failed (exit code $code). See $report." }
    }
}

# ----- 5. installer -----------------------------------------------------------------------
$IssFile = Join-Path $Root "installer\pyobest.iss"
$Iscc = $null
if (-not $SkipInstaller) {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $Iscc = $cmd.Source }
    else {
        foreach ($candidate in @(
            "$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
        )) {
            if (Test-Path $candidate) { $Iscc = $candidate; break }
        }
    }
}
if ($Iscc) {
    Step "Compiling the installer with Inno Setup"
    & $Iscc "/DAppVersion=$Version" $IssFile
    if ($LASTEXITCODE -ne 0) { Fail "Inno Setup exited with code $LASTEXITCODE." }
    Write-Host "Installer: dist\installer\Pyobest-$Version-setup.exe"
} elseif (-not $SkipInstaller) {
    Write-Host ""
    Write-Warning "Inno Setup (iscc) was not found, so the installer was not built."
    Write-Host "After installing Inno Setup 6, run this from the project root:"
    Write-Host "    iscc /DAppVersion=$Version installer\pyobest.iss"
}

Write-Host ""
Write-Host "BUILD SUCCEEDED: Pyobest $Version (self-test passed)" -ForegroundColor Green
exit 0
