$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$outputDir = Join-Path $PSScriptRoot "bin"
$sourceFile = Join-Path $PSScriptRoot "ds_capture_example.cpp"
$libDir = Join-Path $projectRoot "lib\ds\build\Release"
$dllPath = Join-Path $libDir "ds.dll"
$outputExe = Join-Path $outputDir "ds_capture_example.exe"
$vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"

if (-not (Test-Path $vswhere)) {
    throw "vswhere.exe not found: $vswhere"
}

$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) {
    throw "Visual Studio with C++ toolchain not found"
}

$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
    throw "vcvars64.bat not found: $vcvars"
}

New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

$cmd = "`"$vcvars`" && cl /std:c++20 /EHsc /I `"$projectRoot\lib\ds`" `"$sourceFile`" /link /LIBPATH:`"$libDir`" ds.lib /OUT:`"$outputExe`""
cmd.exe /c $cmd

if (-not (Test-Path $dllPath)) {
    throw "ds.dll not found: $dllPath"
}

Copy-Item $dllPath (Join-Path $outputDir "ds.dll") -Force
