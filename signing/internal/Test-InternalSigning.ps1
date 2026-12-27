# Only a disposable GitHub-hosted Windows VM. Never upload the test certificate,
# private key or signed EXE. This uses the real previously accepted 8.3 RC ZIP.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Archive)
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Run exclusively on a disposable hosted GitHub runner.'
}
$fixtureArchive = $Archive
. "$PSScriptRoot\Assinar-Aira-8.3.ps1"
$parsedTokens=$null; $parseErrors=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile("$PSScriptRoot\Assinar-Aira-8.3.ps1",[ref]$parsedTokens,[ref]$parseErrors)
if ($parseErrors.Count) { throw "PowerShell syntax errors: $parseErrors" }
$out=Join-Path $env:RUNNER_TEMP ('aira-signing-fixture-' + [guid]::NewGuid())
$null=New-Item -ItemType Directory -Path $out
$cert=$null
$subject='CN=Aira Signing CI Disposable Test Only'
$label='Aira signing CI ephemeral'
function TrustSnapshot {
    @(Get-ChildItem Cert:\CurrentUser\Root,Cert:\CurrentUser\TrustedPublisher,Cert:\LocalMachine\Root,Cert:\LocalMachine\TrustedPublisher |
        ForEach-Object { $_.Thumbprint } | Sort-Object) -join ','
}
$before=TrustSnapshot
try {
    $rejected=$false
    try { $null=Assert-ArchiveHash $fixtureArchive ('0' * 64) } catch { $rejected=$true }
    if (!$rejected) { throw 'Wrong archive digest was accepted.' }
    $source=Read-VerifiedInstaller $fixtureArchive $ArtifactSha256 $InstallerName $out
    Write-Host 'OK: exact official artifact and inner checksum verified; wrong hash rejected.'
    $cert=Get-InternalSigningCertificate $subject $label
    $again=Get-InternalSigningCertificate $subject $label
    if ($again.Thumbprint -ne $cert.Thumbprint) { throw 'Certificate unexpectedly recreated.' }
    if (!$cert.HasPrivateKey) { throw 'Signing key not available.' }
    $rsa=[System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
    try {
        if ($rsa -isnot [System.Security.Cryptography.RSACng] -or $rsa.KeySize -lt 3072 -or $rsa.Key.ExportPolicy -ne [System.Security.Cryptography.CngExportPolicies]::None) { throw 'Unexpected key exportability or size.' }
    } finally { $rsa.Dispose() }
    Write-Host 'OK: reusable non-exportable RSA code-signing key; test identity only.'
    $signed=Join-Path $out 'ci-test-signed.exe'
    $sig=Sign-InternalCopy $source.Path $signed $cert
    if ($sig.WinTrustCode -ne '800B0109') { throw "Unexpected trust code for the disposable self-signed key: $($sig.WinTrustCode)" }
    $tampered=Join-Path $out 'tampered-test.exe'
    Copy-Item -LiteralPath $signed -Destination $tampered
    $stream=[IO.File]::Open($tampered,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite)
    try {
        $stream.Position=64
        $byte=$stream.ReadByte()
        $stream.Position=64
        $stream.WriteByte([byte]($byte -bxor 1))
    } finally { $stream.Dispose() }
    $tamperCode=Get-WinTrustCode $tampered
    if ($tamperCode -ne '80096010') { throw "Tampered signature not rejected with bad digest: $tamperCode" }
    Write-Host 'OK: untrusted-root code classified exactly; modified signed PE rejected with bad digest.'
    Set-Content -LiteralPath $signed -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" -Encoding ASCII
    if ((Get-FileHash -LiteralPath $source.Path -Algorithm SHA256).Hash -ne $source.SHA256) { throw 'Original changed.' }
    if ((Get-FileHash -LiteralPath $signed -Algorithm SHA256).Hash -eq $source.SHA256) { throw 'Signed bytes did not change.' }
    $public=Join-Path $out 'public.cer'
    $null=Export-Certificate -Cert $cert -FilePath $public -Type CERT
    $exported=[System.Security.Cryptography.X509Certificates.X509Certificate2]::new($public)
    try { if ($exported.HasPrivateKey -or $exported.Thumbprint -ne $cert.Thumbprint) { throw 'Incorrect public export.' } } finally { $exported.Dispose() }
    if ((TrustSnapshot) -ne $before) { throw 'Trusted certificate stores changed.' }
    Write-Host ("OK: signed copy detected, Windows status = " + $sig.Status + " / 0x" + $sig.WinTrustCode + "; original preserved; public CER only; trust unchanged.")
    Write-Host 'No signed output or certificate will be uploaded.'
} finally {
    if ($cert) { Remove-Item -LiteralPath ("Cert:\CurrentUser\My\" + $cert.Thumbprint) -DeleteKey -Force -ErrorAction SilentlyContinue }
    Remove-Item -LiteralPath $out -Recurse -Force -ErrorAction SilentlyContinue
}
