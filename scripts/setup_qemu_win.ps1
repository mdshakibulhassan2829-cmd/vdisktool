#requires -Version 5.1
<#
.SYNOPSIS
  One-time setup: download and stage qemu-img.exe + the DLLs it needs for
  VDiskTool on Windows.

.DESCRIPTION
  VDiskTool does not ship qemu-img. Run this once after extracting the zip;
  it downloads the QEMU version pinned in vendor\VERSIONS.yaml from
  qemu.weilnetz.de, verifies the SHA-256, and copies qemu-img.exe and only
  the DLLs it imports into vendor\qemu\win-x64\bin. VDiskTool then finds it
  automatically.

  Re-run to refresh to the pinned version (it skips if already staged).
  Requires an internet connection the first time only.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File setup.ps1
#>
[CmdletBinding()]
param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$here = Split-Path -Parent $PSCommandPath
$parent = Split-Path -Parent $here
if (Test-Path (Join-Path $here "VDiskTool.exe")) {
    # installed layout: <extracted>/setup.ps1  (also run via setup.bat)
    $root = $here
} elseif ((Test-Path (Join-Path $parent "src")) -and (Test-Path (Join-Path $parent "vendor\VERSIONS.yaml"))) {
    # developer/CI layout: scripts/setup_qemu_win.ps1 -> repo root
    $root = $parent
} else {
    throw "run this from the VDiskTool folder (next to VDiskTool.exe)"
}
$dest = Join-Path $root "vendor\qemu\win-x64"
$bin = Join-Path $dest "bin"

# ------------------------------------------------------------------ pinned version
$versionsFile = Join-Path $root "vendor\VERSIONS.yaml"
if (-not (Test-Path $versionsFile)) { throw "vendor\VERSIONS.yaml not found - corrupt download?" }

$text = Get-Content $versionsFile -Raw
$block = [regex]::Match($text, '(?ms)^  win-x64:.*?(?=^  \w|\z)').Value
if (-not $block) { throw "no win-x64 entry in vendor\VERSIONS.yaml" }

$build = ([regex]::Match($block, 'build:\s*["'']?(\d+)')).Groups[1].Value
$sha = ([regex]::Match($block, 'sha256:\s*["'']?([0-9a-fA-F]{64})')).Groups[1].Value.ToLowerInvariant()
if (-not $build) { throw "missing 'build' pin in vendor\VERSIONS.yaml" }
$url = "https://qemu.weilnetz.de/w64/2026/qemu-w64-setup-$build.exe"
$cache = Join-Path $env:TEMP "qemu-w64-setup-$build.exe"
$extract = Join-Path $env:TEMP "qemu-extract-$build"

Write-Host "VDiskTool QEMU setup"
Write-Host "  build : $build"
if ($sha) { Write-Host "  sha256: $sha" }
Write-Host "  url   : $url"

# ------------------------------------------------------------------ already staged?
function Test-Qemu([string]$path) {
    if (-not (Test-Path $path)) { return $false }
    try { & $path --version | Out-Null; return $LASTEXITCODE -eq 0 } catch { return $false }
}
if ((Test-Qemu (Join-Path $bin "qemu-img.exe")) -and -not $Force) {
    Write-Host "qemu-img already staged and working at $bin"
    & (Join-Path $bin "qemu-img.exe") --version | Select-Object -First 1
    exit 0
}

# ------------------------------------------------------------------ download + verify
if (-not (Test-Path $cache)) {
    Write-Host "downloading $url ..."
    & curl.exe -sS -L --retry 3 --retry-delay 2 --retry-all-errors -o $cache $url
    if ($LASTEXITCODE -ne 0) { throw "download failed with exit code $LASTEXITCODE" }
}
if ($sha) {
    $actual = (Get-FileHash -Algorithm SHA256 -Path $cache).Hash.ToLowerInvariant()
    if ($actual -ne $sha) {
        Remove-Item $cache -Force
        throw "installer sha256 mismatch`n  got      $actual`n  expected $sha`n(corrupt download; it has been removed - run setup again)"
    }
    Write-Host "checksum OK"
}

# ------------------------------------------------------------------ extract
if (Test-Path $extract) { Remove-Item -Recurse -Force $extract }
New-Item -ItemType Directory -Force -Path $extract | Out-Null

$sevenZip = Get-Command 7z.exe, 7za.exe -ErrorAction SilentlyContinue |
    Where-Object { $_.Source -notmatch 'System32' } |
    Select-Object -First 1
if ($sevenZip) {
    Write-Host "extracting with $($sevenZip.Source) ..."
    & $sevenZip.Source x -y "-o$extract" $cache | Out-Null
} else {
    Write-Host "extracting with the silent installer ..."
    $proc = Start-Process -FilePath $cache -ArgumentList "/S", "/D=$extract" -Wait -PassThru
    if ($proc.ExitCode -ne 0) { throw "installer exited with $($proc.ExitCode)" }
}

$qemuImg = Get-ChildItem -Path $extract -Recurse -Filter "qemu-img.exe" -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $qemuImg) { throw "qemu-img.exe not found under $extract" }

# ------------------------------------------------------------------ stage trimmed DLL set
New-Item -ItemType Directory -Force -Path $bin | Out-Null
Copy-Item $qemuImg.FullName $bin -Force

$keepFile = Join-Path $root "scripts\qemu-win-dlls.txt"
if (-not (Test-Path $keepFile)) {
    # installed layout: setup.ps1 copies qemu-win-dlls.txt next to itself
    $keepFile = Join-Path $here "qemu-win-dlls.txt"
}
if (Test-Path $keepFile) {
    $keep = Get-Content $keepFile |
        ForEach-Object { $_.Trim() } |
        Where-Object { $_ -and -not $_.StartsWith("#") }
    foreach ($dll in Get-ChildItem -Path $qemuImg.Directory -Filter *.dll) {
        if ($keep -contains $dll.Name) { Copy-Item $dll.FullName $bin -Force }
    }
} else {
    # no keep-list: copy everything next to qemu-img
    Get-ChildItem -Path $qemuImg.Directory -Filter *.dll | Copy-Item -Destination $bin -Force
}

$version = (& (Join-Path $bin "qemu-img.exe") --version | Select-Object -First 1)
if ($LASTEXITCODE -ne 0) { throw "staged qemu-img.exe does not start (exit $LASTEXITCODE)" }
Set-Content -Path (Join-Path $dest "VERSION.txt") -Value "$version`nbuild=$build`nurl=$url"

Write-Host "staged: $version"
Write-Host "location: $bin"
Write-Host
Write-Host "You can now run VDiskTool.exe"
