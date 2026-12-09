#requires -Version 5.1
<#
  Build a portable Windows bundle with Nuitka (standalone, onedir).

  Output: dist\VDiskTool-win-x64.zip  containing VDiskTool.exe, the Python
  runtime, Qt libraries and the one-time setup script. qemu-img is NOT
  bundled; users run setup.bat once to download it.

  Requirements: Visual Studio Build Tools, or pass -MinGW to let Nuitka fetch
  a MinGW toolchain automatically.
#>
param(
    [switch]$Clean,
    [switch]$MinGW,
    [switch]$Zip,
    [switch]$SkipSelftest
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "create the venv first: python -m venv .venv" }

if ($Clean) { Remove-Item -Recurse -Force (Join-Path $root "dist") -ErrorAction SilentlyContinue }

$env:PYTHONPATH = Join-Path $root "src"

$nuitkaArgs = @(
    "-m", "nuitka",
    "--assume-yes-for-downloads",
    "--standalone",
    "--enable-plugin=pyside6",
    "--include-package=disktool",
    "--include-data-file=vendor/VERSIONS.yaml=vendor/VERSIONS.yaml",
    "--include-data-dir=LICENSES=LICENSES",
    "--include-data-file=LICENSE=LICENSE",
    "--include-data-file=THIRD_PARTY_NOTICES.md=THIRD_PARTY_NOTICES.md",
    "--include-data-file=README.md=README.md",
    "--nofollow-import-to=tkinter",
    "--output-dir=dist",
    "--output-filename=VDiskTool.exe",
    "--windows-console-mode=attach",
    "--company-name=VDiskTool",
    "--product-name=VDiskTool",
    "--file-version=0.1.0.0",
    "--product-version=0.1.0.0",
    "build\launcher.py"
)
if ($MinGW) { $nuitkaArgs = @("-m", "nuitka", "--mingw64") + $nuitkaArgs[2..($nuitkaArgs.Count - 1)] }

& $python @nuitkaArgs
if ($LASTEXITCODE -ne 0) { throw "nuitka failed with exit code $LASTEXITCODE" }

$dist = Join-Path $root "dist\launcher.dist"
if (-not (Test-Path (Join-Path $dist "VDiskTool.exe"))) {
    $found = Get-ChildItem -Path (Join-Path $root "dist") -Recurse -Filter "VDiskTool.exe" |
        Select-Object -First 1
    if ($found) { $dist = $found.DirectoryName } else { throw "VDiskTool.exe not produced" }
}

# Copy the one-time setup files into the bundle so end users can install QEMU.
Copy-Item (Join-Path $root "scripts\setup_qemu_win.ps1") $dist -Force
Copy-Item (Join-Path $root "scripts\setup_qemu_win.bat") $dist -Force
Copy-Item (Join-Path $root "scripts\qemu-win-dlls.txt") $dist -Force

Write-Host "`nbuilt: $dist"

if (-not $SkipSelftest) {
    # selftest needs qemu-img; run it only if one is available.
    $hasQemu = $true
    try { & (Join-Path $dist "VDiskTool.exe") doctor *> $null } catch { $hasQemu = $false }
    if ($hasQemu) {
        & (Join-Path $dist "VDiskTool.exe") selftest
    } else {
        Write-Host "warning: qemu-img not installed; skipping selftest (run setup.bat first)"
    }
}

if ($Zip) {
    $archive = Join-Path $root "dist\VDiskTool-win-x64.zip"
    Remove-Item -Force $archive -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $dist "*") -DestinationPath $archive -CompressionLevel Optimal
    Write-Host "zipped: $archive"
}
