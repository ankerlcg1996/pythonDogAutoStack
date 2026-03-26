$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$buildDir = Join-Path $PSScriptRoot "build"
$vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"

if (-not (Test-Path $vswhere)) {
    throw "vswhere.exe not found: $vswhere"
}

$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) {
    throw "Visual Studio with C++ toolchain not found"
}

$cmakeDir = Join-Path $vsPath "Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin"
$cmakeExe = Join-Path $cmakeDir "cmake.exe"
$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"

if (-not (Test-Path $cmakeExe)) {
    throw "cmake.exe not found: $cmakeExe"
}
if (-not (Test-Path $vcvars)) {
    throw "vcvars64.bat not found: $vcvars"
}

$env:Path = "$cmakeDir;$env:Path"
$cmd = "`"$vcvars`" && `"$cmakeExe`" -S `"$PSScriptRoot`" -B `"$buildDir`" -G `"Visual Studio 18 2026`" -A x64 && `"$cmakeExe`" --build `"$buildDir`" --config Release"

Write-Host "Using cmake: $cmakeExe"
Write-Host "Using vcvars: $vcvars"
cmd.exe /c $cmd
