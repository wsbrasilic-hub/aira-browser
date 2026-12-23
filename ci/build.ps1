$ErrorActionPreference = 'Stop'
function Check-Exit([string]$operation) {
  if ($LASTEXITCODE -ne 0) { throw "$operation falhou: $LASTEXITCODE" }
}
$root = 'C:\aira-ci'
$src = Join-Path $root 'gecko'
$kit = $env:GITHUB_WORKSPACE
if (!$env:AIRA_REVISION -or $env:AIRA_REVISION -notmatch '^[a-f0-9]{40}$') {
  throw 'Revisão upstream inválida ou não validada.'
}
if ((Get-PSDrive C).Free -lt 40GB) {
  throw 'O runner não tem os 40 GB livres mínimos documentados pela Mozilla. Nenhum build será iniciado.'
}
if (Test-Path $root) { throw 'Pasta de build inesperadamente existente.' }
New-Item -ItemType Directory -Path $root | Out-Null
$installer = Join-Path $root 'MozillaBuildSetup.exe'
Invoke-WebRequest -Uri 'https://ftp.mozilla.org/pub/mozilla/libraries/win32/MozillaBuildSetup-Latest.exe' -OutFile $installer
Get-FileHash -Algorithm SHA256 $installer | Format-List
$p = Start-Process -FilePath $installer -ArgumentList '/S','/D=C:\mozilla-build' -PassThru -Wait
if ($p.ExitCode -ne 0 -or !(Test-Path 'C:\mozilla-build\start-shell.bat')) {
  throw 'Instalação MozillaBuild não concluída.'
}
git init $src
Check-Exit 'git init'
git -C $src config core.longpaths true
Check-Exit 'core.longpaths'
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
$env:MOZ_AUTOMATION = '1'
# Use the MozillaBuild shell (MSYS2, version 4+), not Git Bash.
& 'C:\mozilla-build\start-shell.bat' -no-start -defterm -here -c 'bash "$(cygpath -u "$AIRA_KIT")/ci/build-cloud.sh"'
Check-Exit 'compilação nativa'
python "$kit\ci\collect.py" $src "$kit\pilot-output"
Check-Exit 'coleta e validação'
