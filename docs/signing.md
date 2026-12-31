# Signing Resolvent

Resolvent is signed with your own self-signed certificate. Signing proves that a copy of Resolvent came from you and has not been changed. It costs nothing, and it all happens on your PC: the build server never sees the certificate or its password.

Only the Windows app and its installer are signed. The Fedora package and the Linux archive have no signature. Their SHA-256 hashes go into the tracker at the release.

Read the steps in order. Steps 1 to 3 happen once. Step 4 happens for every release.

## What you need

- A Windows 11 PC with Windows PowerShell (built in).
- Inno Setup 6, version 6.5 or later (Inno Setup 7 is not used), free from [jrsoftware.org/isdl.php](https://jrsoftware.org/isdl.php). Install it with the default options, so it goes to `C:\Program Files (x86)\Inno Setup 6`. Only step 4 needs it.
- A copy of this repository on the PC. On the [repository page](https://github.com/kapoyhimousername/resolvent-win), choose the `dev` branch (or `main` for a release), then **Code**, then **Download ZIP**, and unzip it, for example to `Documents\resolvent-win`.

## 1. Create the certificate once

1. Open **Windows PowerShell** (Start, type `PowerShell`, press Enter). Administrator rights are not needed.
2. Go to the signing folder of your copy of the repository:
   ```powershell
   cd "$HOME\Documents\resolvent-win\tools\signing"
   ```
3. Run:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\New-SigningCertificate.ps1
   ```
4. Type a password of at least 12 characters, then type it again. Save it in Google Password Manager now.

The script creates an RSA 4096-bit, SHA-256 certificate valid for 10 years, with the subject `CN=Vince Retutal, L=Cebu, C=PH, E=varetutalisawesome@gmail.com`. It keeps the certificate in your personal certificate store, so this PC can sign right away. It also writes two files to `Documents\Resolvent signing`:

| File | What it is | Where it goes |
| --- | --- | --- |
| `Resolvent-signing.pfx` | The certificate and its private key, locked with your password | A USB drive and Google Drive. Never in the repository, never in a chat |
| `Resolvent-publisher.cer` | The public part only | Nowhere in particular. The signing script makes a fresh copy for each installer |

A good result ends with `Created the Resolvent signing certificate.` and shows a thumbprint and the date it expires.

## 2. Back it up (once)

1. Copy `Resolvent-signing.pfx` to a USB drive and to Google Drive.
2. Check that the password is saved in Google Password Manager.

Without the `.pfx` and its password, you cannot sign future versions with the same certificate. You would have to make a new one, and every PC that trusted the old one would need to trust the new one too.

## 3. Use the certificate on your second PC (once)

Copy `Resolvent-signing.pfx` to that PC, then in Windows PowerShell:

```powershell
$pfx = "$HOME\Downloads\Resolvent-signing.pfx"
Import-PfxCertificate -FilePath $pfx -CertStoreLocation Cert:\CurrentUser\My -Password (Read-Host 'Password of the .pfx' -AsSecureString)
```

A good result lists the thumbprint and the subject `CN=Vince Retutal, ...`. Delete the copied `.pfx` from Downloads afterwards. The backups stay on the USB drive and in Google Drive.

## 4. Sign each release

For a release, follow [releasing.md](releasing.md). It contains this step together with the merge and the publishing. The repository copy on the PC must be the one of the version you sign, because the installer takes its version number from there.

1. Open the CI run that built the release. Download `resolvent-app-folder` under **Artifacts**. This needs a sign-in to GitHub.
2. Unzip it, for example to `Downloads\resolvent-app-folder`. It contains `Resolvent.exe` and an `_internal` folder.
3. In Windows PowerShell:
   ```powershell
   cd "$HOME\Documents\resolvent-win\tools\signing"
   powershell -NoProfile -ExecutionPolicy Bypass -File .\Sign-Release.ps1 -BuildDir "$HOME\Downloads\resolvent-app-folder"
   ```

The script signs `Resolvent.exe`, builds the installer with the public certificate inside it, and signs the installer and its uninstaller. Every signature gets a timestamp from DigiCert, or from Sectigo if DigiCert does not answer. The timestamp keeps the signatures valid after the certificate expires.

A good result shows `OK` for `Resolvent.exe` and for the installer, then `Signed installer:` with its path (in `installer\output\signed` of your repository copy). A Windows status of `UnknownError` next to `OK` only means this PC does not trust the certificate yet. Step 5 fixes that.

## 5. Install and trust the certificate

Run the signed installer. On the **Select Additional Tasks** page, **Trust the publisher certificate on this PC** is ticked. Keep it ticked.

- For **Only for me**, Windows shows a security warning about installing a certificate from "Vince Retutal". Click **Yes**. The certificate goes into your own stores only.
- For **all users**, the installer runs as administrator and adds the certificate for every account on the PC without asking.

To check, open Resolvent.exe's **Properties**, then **Digital Signatures**. Select the row **Vince Retutal** in the list (the **Details** button stays gray until a row is selected), then select **Details**. It should say "This digital signature is OK."

## 6. On other PCs

Any PC can run Resolvent, signed or not. On a PC that does not trust your certificate yet, the installer's trust option works the same way as in step 5. Until a PC trusts it, Windows SmartScreen may warn about an unknown publisher (click **More info**, then **Run anyway**).

Smart App Control, if it is turned on, blocks apps with self-signed certificates whatever you trust. It is off on most PCs that were upgraded or set up without it. You can check in Windows Security, App & browser control, Smart App Control.

## Removing the trust

Run `certmgr.msc` (for an install only for you) or `certlm.msc` (for all users). Delete the "Vince Retutal" certificate from **Trusted Root Certification Authorities** and from **Trusted Publishers**. Uninstalling Resolvent leaves the certificate in place on purpose, because other versions use it too.

## If something goes wrong

| Message | Meaning | What to do |
| --- | --- | --- |
| `The Resolvent signing certificate is not in your store` | This PC has no copy of the certificate | Step 3 |
| `Inno Setup 6 is not installed (Inno Setup 7 is not used)` | ISCC.exe was not found in the Inno Setup 6 folder (Inno Setup 7 installs to another folder and is not used) | Install Inno Setup 6 with the default options |
| `Could not sign ... with a timestamp` | Neither timestamp server answered | Check the internet connection and run step 4 again |
| `A Resolvent signing certificate already exists` | Step 1 was already done | Nothing to do |
