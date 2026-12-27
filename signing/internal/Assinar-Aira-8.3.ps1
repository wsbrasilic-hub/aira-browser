# Aira Browser - WS Brasil IC. Internal test signing only.
# Requires Windows PowerShell 5.1 on the designated signing computer.
# Never imports certificates into trusted stores or changes security policy.
[CmdletBinding()]
param([string]$Archive)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ArtifactSha256 = '5619614F5DB0ACA4F9C144F290C609192A778DE9146F82F419E34C299C3EB82E'
$InstallerName = 'Aira_Browser_8_3_RC_Windows_x64.exe'
$PublisherSubject = 'CN=WS Brasil IC - Aira Browser (Teste Interno)'
$CertLabel = 'WS Brasil IC | Aira Browser | Teste Interno'

function Assert-ArchiveHash([string]$Path, [string]$Expected) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { throw 'Arquivo ZIP nao encontrado.' }
    $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
    if ($actual -ne $Expected) { throw "ZIP diferente do publicado pelo GitHub. Nao assinado. SHA-256 recebido: $actual" }
    return $actual
}

function Read-VerifiedInstaller([string]$ZipPath, [string]$ExpectedHash, [string]$Name, [string]$OutputDir) {
    $archiveHash = Assert-ArchiveHash $ZipPath $ExpectedHash
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($ZipPath)
    try {
        # No extraction of arbitrary paths. Accept only the known installer
        # and its checksum file, either at the root or in pilot-output.
        $matches = @($zip.Entries | Where-Object { $_.FullName -ceq $Name -or $_.FullName -ceq "pilot-output/$Name" })
        if ($matches.Count -ne 1) { throw 'Instalador esperado nao encontrado uma unica vez no ZIP.' }
        $entry = $matches[0]
        $prefix = $entry.FullName.Substring(0, $entry.FullName.Length - $Name.Length)
        $sums = @($zip.Entries | Where-Object { $_.FullName -ceq ($prefix + 'SHA256SUMS.txt') })
        if ($sums.Count -ne 1 -or $sums[0].Length -gt 32768) { throw 'Manifesto de integridade invalido.' }
        $reader = [IO.StreamReader]::new($sums[0].Open())
        try { $manifest = $reader.ReadToEnd() } finally { $reader.Dispose() }
        $pattern = '(?m)^([A-Fa-f0-9]{64})[ \t]+\*?' + [regex]::Escape($Name) + '\r?$'
        $hits = [regex]::Matches($manifest, $pattern)
        if ($hits.Count -ne 1) { throw 'SHA-256 do instalador ausente ou ambiguo.' }
        if ($entry.Length -lt 1024 -or $entry.Length -gt 400MB) { throw 'Tamanho do instalador fora do esperado.' }
        $dest = Join-Path $OutputDir $Name
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $false)
        $hash = (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash
        if ($hash -ne $hits[0].Groups[1].Value) { throw 'Integridade do instalador invalida.' }
        return [pscustomobject]@{ Path=$dest; SHA256=$hash; ArchiveSHA256=$archiveHash }
    } finally { $zip.Dispose() }
}

function Get-InternalSigningCertificate([string]$Subject, [string]$Label) {
    $now = Get-Date
    $existing = @(Get-ChildItem -Path Cert:\CurrentUser\My -CodeSigningCert | Where-Object {
        $_.Subject -eq $Subject -and $_.FriendlyName -eq $Label -and
        $_.HasPrivateKey -and $_.NotBefore -le $now -and $_.NotAfter -gt $now
    })
    if ($existing.Count -gt 1) { throw 'Mais de um certificado interno valido. Selecao deve ser feita por TI.' }
    if ($existing.Count -eq 1) {
        $cert = $existing[0]
        if ($cert.Issuer -ne $cert.Subject) { throw 'O certificado interno existente nao e autoassinado.' }
        $rsa = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
        if ($null -eq $rsa) { throw 'Chave RSA interna indisponivel.' }
        try {
            if ($rsa -isnot [System.Security.Cryptography.RSACng] -or $rsa.Key.ExportPolicy -ne [System.Security.Cryptography.CngExportPolicies]::None) {
                throw 'A chave existente nao corresponde a politica privada nao exportavel.'
            }
        } finally { $rsa.Dispose() }
        return $cert
    }
    # Private key is created by Windows in CurrentUser\\My, is not exportable
    # and stays on this computer. No trust store or administrator access.
    return New-SelfSignedCertificate -Type CodeSigningCert -Subject $Subject -FriendlyName $Label `
        -CertStoreLocation 'Cert:\CurrentUser\My' -Provider 'Microsoft Software Key Storage Provider' `
        -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 -KeyExportPolicy NonExportable `
        -NotAfter $now.AddYears(1)
}


# Call the same Windows Authenticode trust provider directly to distinguish
# the expected untrusted-root HRESULT from any other signature failure.
# No trust configuration is changed and no trust failure is overridden.
function Get-WinTrustCode([string]$Path) {
    if (-not ('AiraInternalTrust' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class AiraInternalTrust {
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    private struct FileInfo {
        public uint cbStruct;
        [MarshalAs(UnmanagedType.LPWStr)] public string pcwszFilePath;
        public IntPtr hFile, pgKnownSubject;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct TrustData {
        public uint cbStruct;
        public IntPtr pPolicyCallbackData, pSIPClientData;
        public uint dwUIChoice, fdwRevocationChecks, dwUnionChoice;
        public IntPtr pFile;
        public uint dwStateAction;
        public IntPtr hWVTStateData, pwszURLReference;
        public uint dwProvFlags, dwUIContext;
        public IntPtr pSignatureSettings;
    }
    [DllImport("wintrust.dll", ExactSpelling=true, PreserveSig=true)]
    private static extern int WinVerifyTrust(IntPtr hwnd, ref Guid action, ref TrustData data);
    public static string Verify(string path) {
        FileInfo fi = new FileInfo();
        fi.cbStruct = (uint)Marshal.SizeOf(typeof(FileInfo));
        fi.pcwszFilePath = path;
        IntPtr ptr = Marshal.AllocHGlobal((int)fi.cbStruct);
        Marshal.StructureToPtr(fi, ptr, false);
        TrustData td = new TrustData();
        td.cbStruct = (uint)Marshal.SizeOf(typeof(TrustData));
        td.dwUIChoice = 2;             // WTD_UI_NONE
        td.fdwRevocationChecks = 1;    // WTD_REVOKE_WHOLECHAIN
        td.dwUnionChoice = 1;          // WTD_CHOICE_FILE
        td.pFile = ptr;
        td.dwStateAction = 1;          // WTD_STATEACTION_VERIFY
        Guid action = new Guid("00AAC56B-CD44-11d0-8CC2-00C04FC295EE");
        try {
            int rc = WinVerifyTrust(new IntPtr(-1), ref action, ref td);
            return unchecked((uint)rc).ToString("X8");
        } finally {
            td.dwStateAction = 2;      // WTD_STATEACTION_CLOSE
            try { WinVerifyTrust(new IntPtr(-1), ref action, ref td); }
            finally {
                Marshal.DestroyStructure(ptr, typeof(FileInfo));
                Marshal.FreeHGlobal(ptr);
            }
        }
    }
}
'@
    }
    return [AiraInternalTrust]::Verify((Resolve-Path -LiteralPath $Path).Path)
}

function Sign-InternalCopy([string]$Source, [string]$Destination, $Certificate) {
    $before = Get-AuthenticodeSignature -LiteralPath $Source
    if ([string]$before.Status -ne 'NotSigned') { throw "O arquivo original nao esta no estado esperado: $($before.Status)." }
    if (Test-Path -LiteralPath $Destination) { throw 'Destino ja existente.' }
    Copy-Item -LiteralPath $Source -Destination $Destination
    try {
        $null = Set-AuthenticodeSignature -LiteralPath $Destination -Certificate $Certificate -HashAlgorithm SHA256 -IncludeChain Signer
        $sig = Get-AuthenticodeSignature -LiteralPath $Destination
        if (!$sig.SignerCertificate -or $sig.SignerCertificate.Thumbprint -ne $Certificate.Thumbprint) {
            throw 'A assinatura nao corresponde ao certificado interno.'
        }
        $trustCode = Get-WinTrustCode $Destination
        if ($trustCode -notin @('800B0109','00000000') -or [string]$sig.Status -in @('HashMismatch','NotSigned','NotSupportedFileFormat','Incompatible')) {
            throw "Verificacao Authenticode rejeitada: 0x$trustCode - $($sig.Status) - $($sig.StatusMessage)"
        }
        # 800B0109 means untrusted root, NOT valid public trust.
        return [pscustomobject]@{ Status=$sig.Status; StatusMessage=$sig.StatusMessage; WinTrustCode=$trustCode }
    } catch {
        # Never leave a rejected executable looking like a completed output.
        Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
        throw
    }
}

function Invoke-AiraSigning([string]$InputArchive) {
    Add-Type -AssemblyName System.Windows.Forms
    if (!$InputArchive) {
        $picker = New-Object Windows.Forms.OpenFileDialog
        try {
            $picker.Title = 'Selecione o ZIP oficial da Aira Browser 8.3 RC'
            $picker.Filter = 'Arquivo ZIP (*.zip)|*.zip'
            $picker.CheckFileExists = $true
            if ($picker.ShowDialog() -ne [Windows.Forms.DialogResult]::OK) { return }
            $InputArchive = $picker.FileName
        } finally { $picker.Dispose() }
    }
    $zipPath = (Resolve-Path -LiteralPath $InputArchive).Path
    $null = Assert-ArchiveHash $zipPath $ArtifactSha256
    $msg = "Assinar somente o instalador 8.3 RC verificado para teste interno? A chave privada sera criada/reutilizada no seu usuario Windows, sem importar certificados de confianca. Nao e uma assinatura publica."
    if ([Windows.Forms.MessageBox]::Show($msg,'WS Brasil IC - Assinatura interna','YesNo','Question') -ne 'Yes') { return }
    $output = Join-Path (Split-Path -Parent $zipPath) ('Aira-8.3-RC-Assinatura-Interna-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    if (Test-Path -LiteralPath $output) { throw 'Pasta de saida existente. Tente novamente.' }
    $null = New-Item -ItemType Directory -Path $output
    $source = Read-VerifiedInstaller $zipPath $ArtifactSha256 $InstallerName $output
    # Extraction/copy may not retain Internet-zone metadata. Preserve warning
    # semantics on the resulting executable; never remove the original mark.
    try { Set-Content -LiteralPath $source.Path -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" -Encoding ASCII -ErrorAction Stop }
    catch { throw 'O destino nao permite preservar a marca de zona da Internet. Use uma pasta NTFS local; nao execute os arquivos.' }
    $cert = Get-InternalSigningCertificate $PublisherSubject $CertLabel
    $signed = Join-Path $output 'Aira_Browser_8_3_RC_ASSINADO_TESTE_INTERNO.exe'
    $sig = Sign-InternalCopy $source.Path $signed $cert
    try { Set-Content -LiteralPath $signed -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" -Encoding ASCII -ErrorAction Stop }
    catch {
        Remove-Item -LiteralPath $signed -Force -ErrorAction SilentlyContinue
        throw 'Nao foi possivel preservar a marca de zona da Internet na copia. Assinatura nao entregue.'
    }
    $cer = Join-Path $output 'WS_Brasil_IC_Aira_Teste_Interno_publico.cer'
    $null = Export-Certificate -Cert $cert -FilePath $cer -Type CERT
    $report = [ordered]@{
        finalidade = 'Somente teste interno; nao distribuir em producao'
        origem = 'https://github.com/wsbrasilic-hub/aira-browser/actions/runs/52004589515/artifacts/17940835664'
        zip_sha256 = $source.ArchiveSHA256
        exe_original_sha256 = $source.SHA256
        exe_assinado_sha256 = (Get-FileHash -LiteralPath $signed -Algorithm SHA256).Hash
        emissor = $cert.Issuer
        titular = $cert.Subject
        certificado_sha256 = (Get-FileHash -LiteralPath $cer -Algorithm SHA256).Hash
        thumbprint = $cert.Thumbprint
        validade_ate = $cert.NotAfter.ToString('o')
        status_authenticode = [string]$sig.Status
        winverifytrust = "0x$($sig.WinTrustCode)"
        detalhe_windows = $sig.StatusMessage
        confianca_publica = $false
        carimbo_tempo = $false
        escopo = 'Somente EXE instalador; arquivos internos ainda nao assinados pela WS Brasil IC.'
    }
    $report | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $output 'Relatorio_Assinatura_Interna.json') -Encoding UTF8
    if ((Get-FileHash -LiteralPath $source.Path -Algorithm SHA256).Hash -ne $source.SHA256) { throw 'O original foi alterado.' }
    [void][Windows.Forms.MessageBox]::Show("Copia com assinatura interna preparada. Estado do Windows: $($sig.Status), 0x$($sig.WinTrustCode).`n`nO certificado nao tem confianca publica. Nao instale em computadores operacionais.`n`nPasta: $output",'WS Brasil IC - Concluido','OK','Information')
    Write-Host "RESULTADO: $output"
}

# The dot-source mode allows isolated CI tests of the functions without
# launching the GUI or creating a user's real certificate.
if ($MyInvocation.InvocationName -ne '.') {
    try { Invoke-AiraSigning $Archive }
    catch {
        try { Add-Type -AssemblyName System.Windows.Forms; [void][Windows.Forms.MessageBox]::Show($_.Exception.Message,'Assinatura nao concluida','OK','Error') } catch {}
        Write-Error $_
        exit 1
    }
}
