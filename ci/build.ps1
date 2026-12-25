$ErrorActionPreference = 'Stop'
function Check-Exit([string]$operation) {
  if ($LASTEXITCODE -ne 0) { throw "$operation falhou: $LASTEXITCODE" }
}
$kit = $env:GITHUB_WORKSPACE
if (!$env:AIRA_REVISION -or $env:AIRA_REVISION -notmatch '^[a-f0-9]{40}$') {
  throw 'Revisão upstream inválida ou não validada.'
}
# This script may only reclaim tool caches in an ephemeral hosted runner.
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
  throw 'Execução permitida exclusivamente em VM descartável hospedada pelo GitHub.'
}
function Get-BuildVolumes {
  @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' |
    Where-Object { $_.DeviceID -match '^[A-Z]:$' } |
    Sort-Object FreeSpace -Descending)
}
function Show-BuildVolumes {
  Get-BuildVolumes | Select-Object DeviceID,@{n='FreeGiB';e={[math]::Round($_.FreeSpace/1GB,2)}},@{n='SizeGiB';e={[math]::Round($_.Size/1GB,2)}} | Format-Table -AutoSize
}
Show-BuildVolumes
# Never remove Windows, Visual Studio, security software, Python, Node, Rust,
# Git, user profiles or arbitrary directories. Only unrelated preinstalled SDKs.
$disposableCaches = @(
  'C:\Android\android-sdk',
  'C:\Program Files (x86)\Android\android-sdk',
  'C:\hostedtoolcache\windows\Ruby',
  'C:\hostedtoolcache\windows\Go',
  'C:\hostedtoolcache\windows\PyPy'
)
foreach ($cache in $disposableCaches) {
  $volumes = Get-BuildVolumes
  if ($volumes.Count -gt 0 -and $volumes[0].FreeSpace -ge 40GB) { break }
  if (Test-Path -LiteralPath $cache -PathType Container) {
    $item = Get-Item -LiteralPath $cache -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
    Write-Host "Liberando cache de SDK não utilizado: $cache"
    try { Remove-Item -LiteralPath $cache -Recurse -Force -ErrorAction Stop }
    catch { Write-Warning "Cache não removido: $_" }
    Show-BuildVolumes
  }
}
$volumes = Get-BuildVolumes
$best = $volumes | Where-Object { $_.FreeSpace -ge 40GB } | Select-Object -First 1
if (!$best) { throw 'Nenhum disco tem 40 GB livres após verificação dos caches opcionais. Build cancelado sem contratar recursos.' }
if ((Get-PSDrive C).Free -lt 4GB) { throw 'Disco C insuficiente para MozillaBuild.' }
$root = Join-Path ($best.DeviceID + '\') 'aira-ci'
$src = Join-Path $root 'gecko'
Write-Host "Volume de compilação selecionado: $root"
if (Test-Path $root) { throw 'Pasta de build inesperadamente existente.' }
New-Item -ItemType Directory -Path $root | Out-Null
$env:MOZBUILD_STATE_PATH = Join-Path $root 'mozbuild-state'
$env:TEMP = Join-Path $root 'temp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP,$env:MOZBUILD_STATE_PATH | Out-Null
$installer = Join-Path $root 'MozillaBuildSetup.exe'
Invoke-WebRequest -Uri 'https://ftp.mozilla.org/pub/mozilla/libraries/win32/MozillaBuildSetup-Latest.exe' -OutFile $installer
Get-FileHash -Algorithm SHA256 $installer | Format-List
$p = Start-Process -FilePath $installer -ArgumentList '/S','/D=C:\mozilla-build' -PassThru -Wait
if ($p.ExitCode -ne 0 -or !(Test-Path 'C:\mozilla-build\start-shell.bat')) {
  throw 'Instalação MozillaBuild não concluída.'
}
# Confirm the shell and working directory before downloading Gecko.
Push-Location $kit
try {
  & 'C:\mozilla-build\start-shell.bat' -no-start -defterm -here -c ./ci/shell-check.sh
  Check-Exit 'teste do shell MozillaBuild'
} finally { Pop-Location }
git init $src
Check-Exit 'git init'
git -C $src config core.longpaths true
Check-Exit 'core.longpaths'
git -C $src config core.autocrlf false
Check-Exit 'core.autocrlf'
git -C $src remote add origin https://github.com/mozilla-firefox/firefox.git
Check-Exit 'remote'
git -C $src fetch --depth=1 origin $env:AIRA_REVISION
Check-Exit 'fetch'
git -C $src checkout --detach FETCH_HEAD
Check-Exit 'checkout'
$actual = git -C $src rev-parse HEAD
Check-Exit 'rev-parse'
if ($actual -ne $env:AIRA_REVISION) { throw 'Revisão diferente da validada.' }
$env:AIRA_SRC = $src
$env:AIRA_KIT = $kit
# MOZ_AUTOMATION is reserved for Mozilla Taskcluster workers with TASK_ID.
# This GitHub runner must bootstrap as an external developer build.
Remove-Item Env:MOZ_AUTOMATION -ErrorAction SilentlyContinue
# Use the MozillaBuild shell (MSYS2, version 4+), not Git Bash.
Push-Location $kit
try {
  & 'C:\mozilla-build\start-shell.bat' -no-start -defterm -here -c ./ci/build-cloud.sh
  Check-Exit 'compilação nativa'
} finally { Pop-Location }
# Exercise the staged native binary before collecting or uploading a pilot.
$dist = Join-Path $src 'obj-aira\dist'
$staged = @('aira','firefox','bin') | ForEach-Object { Join-Path $dist $_ } |
  Where-Object { (Test-Path (Join-Path $_ 'aira.exe')) -and (Test-Path (Join-Path $_ 'browser\omni.ja')) } |
  Select-Object -First 1
if (!$staged) { throw 'Pacote nativo não encontrado para teste.' }
python "$kit\tests\native_smoke.py" (Join-Path $staged 'aira.exe') "$kit\native-diagnostics"
Check-Exit 'homologação nativa'
python "$kit\ci\collect.py" $src "$kit\pilot-output"
Check-Exit 'coleta e validação'
