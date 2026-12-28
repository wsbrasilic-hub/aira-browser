$ErrorActionPreference = 'Stop'
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Visual Studio C++ não encontrado' }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
$out = Join-Path $env:RUNNER_TEMP 'aira-access-test'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$batch = Join-Path $out 'build.cmd'
@"
@echo off
call "$vcvars"
if errorlevel 1 exit /b 1
cd /d "$out"
cl /nologo /utf-8 /std:c++17 /EHsc /W4 "$env:GITHUB_WORKSPACE\tests\access_win.cpp" /Fe:access-test.exe bcrypt.lib credui.lib advapi32.lib shell32.lib ole32.lib uuid.lib user32.lib
if errorlevel 1 exit /b 1
access-test.exe
exit /b %errorlevel%
"@ | Set-Content -LiteralPath $batch -Encoding ASCII
& cmd.exe /d /c $batch
if ($LASTEXITCODE -ne 0) { throw "Teste nativo de acesso falhou ($LASTEXITCODE)" }
