<#
.SYNOPSIS
  Signs one file with the Resolvent certificate and a timestamp. Used by Sign-Release.ps1 and by Inno Setup.

.DESCRIPTION
  The timestamp comes from DigiCert. If DigiCert does not answer, Sectigo is tried. A timestamp keeps the
  signature valid after the certificate expires. Exit code 0 means the file carries a signature from this
  certificate with a timestamp.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Path,
    [Parameter(Mandatory)][string]$Thumbprint
)
$ErrorActionPreference = 'Stop'
$cert = Get-ChildItem Cert:\CurrentUser\My, Cert:\LocalMachine\My -ErrorAction SilentlyContinue |
    Where-Object { $_.Thumbprint -eq $Thumbprint -and $_.HasPrivateKey } | Select-Object -First 1
if (-not $cert) { Write-Error "No certificate with thumbprint $Thumbprint and its private key in your store."; exit 1 }

foreach ($ts in 'http://timestamp.digicert.com', 'http://timestamp.sectigo.com') {
    for ($try = 1; $try -le 2; $try++) {
        $null = Set-AuthenticodeSignature -FilePath $Path -Certificate $cert -HashAlgorithm SHA256 -TimestampServer $ts -ErrorAction SilentlyContinue
        $sig = Get-AuthenticodeSignature -FilePath $Path
        if ($sig.SignerCertificate -and $sig.SignerCertificate.Thumbprint -eq $Thumbprint -and $sig.TimeStamperCertificate) {
            Write-Host "Signed $(Split-Path $Path -Leaf) (timestamp from $ts)."
            exit 0
        }
        Start-Sleep -Seconds 3
    }
}
Write-Error "Could not sign $Path with a timestamp. Check the internet connection and try again."
exit 1
