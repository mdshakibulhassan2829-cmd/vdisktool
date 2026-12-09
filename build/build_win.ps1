#requires -Version 5.1
<#
  Build a portable Windows bundle with Nuitka (standalone, onedir).

  Output: dist\VDiskTool.dist\  containing VDiskTool.exe, the Python runtime,
  Qt libraries and vendor\qemu\win-x64 (qemu-img + DLLs).

  Requirements: Visual Studio Build Tools, or pass -MinGW to let Nuitka fetch
  a MinGW toolchain automatically.
#>
param(
    [switch]$Clean,
    [switch]$MinGW,
    [switch]$Zip
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "create the venv first: python -m venv .venv" }

$qemuImg = Join-Path $root "vendor\qemu\win-x64\bin\qemu-img.exe"
if (-not (Test-Path $qemuImg)) { throw "run scripts\fetch_qemu_win.ps1 first" }

if ($Clean) { Remove-Item -Recurse -Force (Join-Path $root "dist") -ErrorAction SilentlyContinue }

$env:PYTHONPATH = Join-Path $root "src"

$nuitkaArgs = @(
    "-m", "nuitka",
    "--assume-yes-for-downloads",
    "--standalone",
    "--enable-plugin=pyside6",
    "--include-package=disktool",
    # qemu-img.exe and its DLLs are ignored by --include-data-dir (they look
    # like code to Nuitka); --include-raw-dir copies them verbatim.
    "--include-raw-dir=vendor/qemu/win-x64=vendor/qemu/win-x64",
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

Write-Host "`nbuilt: $dist"
& (Join-Path $dist "VDiskTool.exe") selftest

if ($Zip) {
    $archive = Join-Path $root "dist\VDiskTool-win-x64.zip"
    Remove-Item -Force $archive -ErrorAction SilentlyContinue
    Compress-Archive -Path (Join-Path $dist "*") -DestinationPath $archive -CompressionLevel Optimal
    Write-Host "zipped: $archive"
}
