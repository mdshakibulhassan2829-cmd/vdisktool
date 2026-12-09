#requires -Version 5.1
<#
.SYNOPSIS
  Fetch the pinned QEMU for Windows and stage a portable qemu-img.exe + DLLs.

.DESCRIPTION
  Downloads the weilnetz QEMU installer, extracts it (7-Zip if available, else a
  silent install into %TEMP%), then copies qemu-img.exe and the DLLs it actually
  imports into vendor/qemu/win-x64/bin. No system-wide install is required.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts/fetch_qemu_win.ps1
#>
param(
    [string]$Build = "20260811",
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$dest = Join-Path $root "vendor\qemu\win-x64"
$bin = Join-Path $dest "bin"
$cache = Join-Path $env:TEMP "qemu-w64-setup-$Build.exe"
$extract = Join-Path $env:TEMP "qemu-extract-$Build"
$url = "https://qemu.weilnetz.de/w64/2026/qemu-w64-setup-$Build.exe"

# Expected SHA-256 of the installer, from the pin file (may be empty).
$expectedSha = ""
$versionsFile = Join-Path $root "vendor\VERSIONS.yaml"
if (Test-Path $versionsFile) {
    $text = Get-Content $versionsFile -Raw
    $match = [regex]::Match($text, '(?ms)^  win-x64:.*?^\s+sha256:\s*"([0-9a-fA-F]+)"')
    if ($match.Success) { $expectedSha = $match.Groups[1].Value.ToLowerInvariant() }
}

function Get-Sha256([string]$path) {
    return (Get-FileHash -Algorithm SHA256 -Path $path).Hash.ToLowerInvariant()
}

function Test-Qemu([string]$path) {
    if (-not (Test-Path $path)) { return $false }
    try { & $path --version | Out-Null; return $true } catch { return $false }
}

if ((Test-Qemu (Join-Path $bin "qemu-img.exe")) -and -not $Force) {
    Write-Host "qemu-img already staged at $bin (use -Force to refresh)"
    & (Join-Path $bin "qemu-img.exe") --version
    exit 0
}

if ((Test-Path $cache) -and $expectedSha) {
    $actualSha = Get-Sha256 $cache
    if ($actualSha -ne $expectedSha) {
        Write-Host "cached installer does not match the pinned sha256; removing it"
        Remove-Item -Force $cache
    }
}

if (-not (Test-Path $cache)) {
    Write-Host "downloading $url"
    & curl.exe -L --retry 3 --retry-delay 2 -o $cache $url
    if ($LASTEXITCODE -ne 0) { throw "download failed with exit code $LASTEXITCODE" }
    if ($expectedSha) {
        $actualSha = Get-Sha256 $cache
        if ($actualSha -ne $expectedSha) {
            Remove-Item -Force $cache
            throw "installer sha256 mismatch: got $actualSha, expected $expectedSha"
        }
    }
}

if (Test-Path $extract) { Remove-Item -Recurse -Force $extract }
New-Item -ItemType Directory -Force -Path $extract | Out-Null

$sevenZip = Get-Command 7z.exe, 7za.exe -ErrorAction SilentlyContinue |
    Where-Object { $_.Source -notmatch 'System32' } |
    Select-Object -First 1

if ($sevenZip) {
    Write-Host "extracting with $($sevenZip.Source)"
    & $sevenZip.Source x -y "-o$extract" $cache | Out-Null
} else {
    Write-Host "7-Zip not found; running the installer silently into $extract"
    $proc = Start-Process -FilePath $cache -ArgumentList "/S", "/D=$extract" -Wait -PassThru
    if ($proc.ExitCode -ne 0) { throw "installer exited with $($proc.ExitCode)" }
}

$qemuImg = Get-ChildItem -Path $extract -Recurse -Filter "qemu-img.exe" -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $qemuImg) { throw "qemu-img.exe not found under $extract" }

New-Item -ItemType Directory -Force -Path $bin | Out-Null
Copy-Item $qemuImg.FullName $bin -Force
Get-ChildItem -Path $qemuImg.Directory -Filter *.dll | Copy-Item -Destination $bin -Force

# The installer bundles DLLs for the whole QEMU suite. Keep only what
# qemu-img actually imports so the portable archive stays ~25 MB, not ~150 MB.
$keepFile = Join-Path $root "scripts\qemu-win-dlls.txt"
if (Test-Path $keepFile) {
    $keep = Get-Content $keepFile |
        ForEach-Object { $_.Trim() } |
        Where-Object { $_ -and -not $_.StartsWith("#") }
    $keepSet = [System.Collections.Generic.HashSet[string]]::new(
        [StringComparer]::OrdinalIgnoreCase)
    foreach ($name in $keep) { [void]$keepSet.Add($name) }
    foreach ($dll in Get-ChildItem -Path $bin -Filter *.dll) {
        if (-not $keepSet.Contains($dll.Name)) {
            Remove-Item $dll.FullName -Force
        }
    }
    foreach ($name in $keep) {
        if (-not (Test-Path (Join-Path $bin $name))) {
            throw "required qemu-img DLL is missing after staging: $name"
        }
    }
    Write-Host "kept $($keep.Count) qemu-img DLLs"
}

$version = (& (Join-Path $bin "qemu-img.exe") --version | Select-Object -First 1)
if ($LASTEXITCODE -ne 0) { throw "staged qemu-img.exe does not start (exit $LASTEXITCODE)" }
Set-Content -Path (Join-Path $dest "VERSION.txt") -Value "$version`nbuild=$Build`nurl=$url"

Write-Host "staged: $version"
Write-Host "location: $bin"
