<#
.SYNOPSIS
  Creates the self-signed code signing certificate for Resolvent. Run once, on your own PC.

.DESCRIPTION
  Makes an RSA 4096-bit, SHA-256 code signing certificate valid for 10 years with the subject
  "CN=Vince Retutal, L=Cebu, C=PH, E=varetutalisawesome@gmail.com". It stays in your personal certificate
  store (Cert:\CurrentUser\My), so this PC can sign right away, and the script writes two files:

    Resolvent-signing.pfx   the certificate WITH its private key, protected by the password you type.
                            Keep it on a USB drive and in Google Drive. Never put it in the repository.
    Resolvent-publisher.cer the public certificate only. The signing script gives it to the installer,
                            which offers to trust it. It is not secret.

  Nothing is uploaded anywhere.

.PARAMETER OutDir
  Folder for the two files. The default is a "Resolvent signing" folder in your Documents.

.PARAMETER TestPassword
  For the automated test on the build server only. Leave it out and the script asks for the password twice.
#>
[CmdletBinding()]
param(
    [string]$OutDir = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Resolvent signing'),
    [string]$TestPassword
)
$ErrorActionPreference = 'Stop'
$Password = $null
if ($TestPassword) { $Password = ConvertTo-SecureString $TestPassword -AsPlainText -Force }
$Subject = 'CN=Vince Retutal, L=Cebu, C=PH, E=varetutalisawesome@gmail.com'

$existing = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Where-Object { $_.Subject -eq $Subject -and $_.NotAfter -gt (Get-Date) }
if ($existing) {
    Write-Host "A Resolvent signing certificate already exists in your store (thumbprint $($existing[0].Thumbprint), valid until $($existing[0].NotAfter.ToString('yyyy-MM-dd')))."
    Write-Host "Nothing was created. To make a new one anyway, remove the old one in certmgr.msc first."
    exit 0
}

if (-not $Password) {
    $Password = Read-Host 'Type a password for the .pfx backup' -AsSecureString
    $again = Read-Host 'Type the same password again' -AsSecureString
    $p1 = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($Password))
    $p2 = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($again))
    if ($p1 -ne $p2) { throw 'The two passwords differ. Nothing was created.' }
    if ($p1.Length -lt 12) { throw 'Use a password of at least 12 characters. Nothing was created.' }
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject $Subject `
    -KeyAlgorithm RSA -KeyLength 4096 -HashAlgorithm SHA256 `
    -KeyExportPolicy Exportable -KeyUsage DigitalSignature `
    -NotAfter (Get-Date).AddYears(10) -CertStoreLocation Cert:\CurrentUser\My `
    -FriendlyName 'Resolvent code signing'

$pfx = Join-Path $OutDir 'Resolvent-signing.pfx'
$cer = Join-Path $OutDir 'Resolvent-publisher.cer'
Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $Password | Out-Null
Export-Certificate -Cert $cert -FilePath $cer -Type CERT | Out-Null

Write-Host ''
Write-Host 'Created the Resolvent signing certificate.'
Write-Host "  Thumbprint:  $($cert.Thumbprint)"
Write-Host "  Valid until: $($cert.NotAfter.ToString('yyyy-MM-dd'))"
Write-Host "  Backup:      $pfx"
Write-Host "  Public part: $cer"
Write-Host ''
Write-Host 'Next: copy the .pfx to a USB drive and to Google Drive, and save the password in Google Password Manager.'
