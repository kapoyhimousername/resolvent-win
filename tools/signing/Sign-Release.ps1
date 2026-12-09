<#
.SYNOPSIS
  Signs a Resolvent build and builds the signed installer. Run on your own PC.

.DESCRIPTION
  1. Signs Resolvent.exe in the build folder (the "resolvent-app-folder" download from a CI run, unzipped).
  2. Builds the installer with Inno Setup, with the publisher certificate inside it so the installer can offer
     to trust it. Inno Setup signs the installer and its uninstaller through Sign-File.ps1.
  3. Checks every signature and prints where the signed installer is.

  Needs Inno Setup 6 (free, https://jrsoftware.org/isdl.php) and the signing certificate in your store
  (made by New-SigningCertificate.ps1, or imported from your .pfx backup).

.PARAMETER BuildDir
  The folder that holds Resolvent.exe and its _internal folder.

.PARAMETER Thumbprint
  Which certificate to use. Leave it out to use the Resolvent certificate in your store.

.PARAMETER OutDir
  Where the signed installer goes. The default is installer\output\signed in the repository folder.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BuildDir,
    [string]$Thumbprint,
    [string]$Iscc,
    [string]$OutDir
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Resolve-Path (Join-Path $here '..\..')
$Subject = 'CN=Vince Retutal, L=Cebu, C=PH, E=varetutalisawesome@gmail.com'

$BuildDir = (Resolve-Path $BuildDir).Path
if (-not (Test-Path (Join-Path $BuildDir 'Resolvent.exe'))) { throw "No Resolvent.exe in $BuildDir." }

if (-not $Thumbprint) {
    $cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Where-Object { $_.Subject -eq $Subject -and $_.NotAfter -gt (Get-Date) -and $_.HasPrivateKey } |
        Sort-Object NotAfter -Descending | Select-Object -First 1
    if (-not $cert) { throw 'The Resolvent signing certificate is not in your store. See docs/signing.md, steps 1 and 2.' }
    $Thumbprint = $cert.Thumbprint
}
if (-not $Iscc) {
    $Iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $Iscc) { throw 'Inno Setup 6 is not installed (Inno Setup 7 is not used). Get version 6 from https://jrsoftware.org/isdl.php.' }
}

if (-not $OutDir) { $OutDir = Join-Path $repo 'installer\output\signed' }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$signOne = Join-Path $here 'Sign-File.ps1'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $signOne -Path (Join-Path $BuildDir 'Resolvent.exe') -Thumbprint $Thumbprint
if ($LASTEXITCODE -ne 0) { throw 'Signing Resolvent.exe failed.' }

$cer = Join-Path $env:TEMP 'Resolvent-publisher.cer'
Export-Certificate -Cert (Get-Item "Cert:\CurrentUser\My\$Thumbprint") -FilePath $cer -Type CERT | Out-Null

$signTool = "resolventsign=powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$signOne`" -Thumbprint $Thumbprint -Path " + '$f'
& $Iscc "/DSourceDir=$BuildDir" "/DPublisherCert=$cer" '/DSigned' "/S$signTool" "/O$OutDir" (Join-Path $repo 'installer\resolvent.iss')
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE." }

$setup = Get-ChildItem (Join-Path $OutDir 'Resolvent-*-setup.exe') | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$bad = @()
foreach ($f in @((Join-Path $BuildDir 'Resolvent.exe'), $setup.FullName)) {
    $s = Get-AuthenticodeSignature -FilePath $f
    if (-not $s.SignerCertificate -or $s.SignerCertificate.Thumbprint -ne $Thumbprint -or -not $s.TimeStamperCertificate) { $bad += $f }
    else { Write-Host ("OK   {0}  (Windows status: {1})" -f (Split-Path $f -Leaf), $s.Status) }
}
if ($bad) { throw "Not signed correctly: $($bad -join ', ')" }
Write-Host ''
Write-Host "Signed installer: $($setup.FullName)"
Write-Host 'A status of UnknownError only means this PC does not trust the certificate yet. Installing with "Trust the publisher" ticked fixes that.'
