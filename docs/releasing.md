# Releasing a version

These steps take a tested build on `dev` to a release for Windows and Linux. They take about 30 minutes, and the owner does them on a Windows PC. Do them in order. The commands name version 3.0.0. For a later version, replace the number.

## Before you start

- The build was tested with [checking-a-build.md](checking-a-build.md).
- This PC has the signing certificate and Inno Setup 6. [signing.md](signing.md) describes both. They are set up once.
- The app folder of the build still exists. GitHub deletes it 14 days after the build.

| | For 3.0.0 |
| --- | --- |
| Build to release | [52988599902](https://github.com/kapoyhimousername/resolvent-win/actions/runs/52988599902), commit `9799381`, 31 December 2026. GitHub deletes its files on 14 January 2027 |
| Changes after that commit | Documents only |

The three files of the release come from this one build:

| Artifact on GitHub | File | Signed |
| --- | --- | --- |
| `resolvent-app-folder` | Becomes `Resolvent-3.0.0-win-x64-setup.exe` in step 4 | On your PC |
| `resolvent-fedora` | `resolvent-3.0.0-1.noarch.rpm` | No. `dnf` installs a local file without a signature |
| `resolvent-linux` | `Resolvent-3.0.0-linux-x86_64.tar.gz` | No |

## 1. Merge dev into main

1. Open [the comparison of `main` and `dev`](https://github.com/kapoyhimousername/resolvent-win/compare/main...dev).
2. Click **Create pull request**. Type `Resolvent 3.0.0` as the title, then click **Create pull request** again.
3. Click the arrow beside the green button, choose **Create a merge commit**, then click **Merge pull request** and **Confirm merge**. If GitHub says that checks are still running, the merge can go ahead, because the tested build has passed them.

Do not click **Delete branch** afterwards. Later work continues on `dev`.

A good result: the page says "Pull request successfully merged and closed". A bad result: "This branch has conflicts that must be resolved". Stop there and resolve them on `dev` first.

## 2. Get the new repository copy

The signing script builds the installer from the repository copy on this PC. An old copy would make an installer with the old version number.

Open **Windows PowerShell** (Start, type `PowerShell`, press Enter) and paste:

```powershell
cd "$HOME\Documents"
if (Test-Path resolvent-win) { Rename-Item resolvent-win ("resolvent-win-old-" + (Get-Date -Format yyyyMMdd-HHmm)) }
Invoke-WebRequest -UseBasicParsing https://github.com/kapoyhimousername/resolvent-win/archive/refs/heads/main.zip -OutFile "$HOME\Downloads\resolvent-win-main.zip"
Expand-Archive "$HOME\Downloads\resolvent-win-main.zip" . -Force
Rename-Item resolvent-win-main resolvent-win
(Select-String 'define AppVersion' .\resolvent-win\installer\resolvent.iss).Line
```

A good result: the last line shows `#define AppVersion "3.0.0"`. If it shows another version, the merge in step 1 did not happen. If the rename fails because a file is in use, close the windows that have the folder open and paste the block again.

## 3. Download the app folder

1. Open the build to sign from the table above. Sign in to GitHub first, because the download needs it.
2. Scroll down to **Artifacts** and click **resolvent-app-folder**. The browser saves a zip file of about 100 MB in Downloads. Click **resolvent-fedora** and **resolvent-linux** too.
3. In the same PowerShell window, paste:

```powershell
$app = "$HOME\Downloads\resolvent-app-3.0.0"
$zip = Get-ChildItem "$HOME\Downloads\resolvent-app-folder*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (Test-Path $app) { Remove-Item $app -Recurse -Force }
Expand-Archive -LiteralPath $zip.FullName $app -Force
Start-Process "$app\Resolvent.exe" -ArgumentList '--version','--out',"`"$app.txt`"" -Wait
Get-Content "$app.txt"
```

A good result: `Resolvent 3.0.0 (build 9799381 of 2026-12-31)`. The build has to be the commit in the table above. If it is another one, or the line has no build, the newest zip in Downloads is from an earlier build. Download the artifact again and repeat the block.

4. Unpack the two Linux packages, so that the files themselves can be uploaded:

```powershell
$linux = "$HOME\Downloads\resolvent-linux-3.0.0"
if (Test-Path $linux) { Remove-Item $linux -Recurse -Force }
foreach ($n in 'resolvent-fedora','resolvent-linux') { $z = Get-ChildItem "$HOME\Downloads\$n*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1; Expand-Archive -LiteralPath $z.FullName $linux -Force }
Get-ChildItem $linux | Select-Object Name, Length
Get-FileHash "$linux\*" -Algorithm SHA256 | Format-List Path, Hash
```

A good result: the two files of the table above, and a hash for each.

## 4. Sign

In the same window, paste:

```powershell
cd "$HOME\Documents\resolvent-win\tools\signing"
powershell -NoProfile -ExecutionPolicy Bypass -File .\Sign-Release.ps1 -BuildDir "$HOME\Downloads\resolvent-app-3.0.0"
```

A good result: `OK   Resolvent.exe`, then `OK   Resolvent-3.0.0-win-x64-setup.exe`, then `Signed installer:` with its path. The end of [signing.md](signing.md) explains the error messages.

Open the folder with the signed installer:

```powershell
explorer "$HOME\Documents\resolvent-win\installer\output\signed"
```

## 5. Check the signed installer

1. Run `Resolvent-3.0.0-win-x64-setup.exe` from that folder. It installs over the test build, and settings and results stay.
2. Start Resolvent from the last page and open **About**. The last line says "Build 9799381 of 31 December 2026".
   Press **Version 3.0.0** under the name Resolvent 7 times. Each press gives a ring of light, and the seventh opens the dialog for the PIN. If it does not open, stop here and do not publish.
3. In PowerShell, paste:

```powershell
Get-AuthenticodeSignature "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe" | Format-List Status, SignerCertificate
```

A good result: `Status : Valid`, and the certificate's subject starts with `CN=Vince Retutal`. The path is for an installation with **Only for me**.

## 6. Check the Fedora package

On the ThinkBook:

1. Open the build from the table at the top, sign in to GitHub, and click **resolvent-fedora** under **Artifacts**.
2. Open a terminal and paste:

```
cd ~/Downloads
rm -rf resolvent-rpm && mkdir resolvent-rpm
unzip -o "$(ls -t resolvent-fedora*.zip | head -n 1)" -d resolvent-rpm
if rpm -q resolvent; then sudo dnf reinstall ./resolvent-rpm/resolvent-3.0.0-1.noarch.rpm; else sudo dnf install ./resolvent-rpm/resolvent-3.0.0-1.noarch.rpm; fi
resolvent --version
```

A good result: `Complete!`, and then `Resolvent 3.0.0 (build 9799381 of 2026-12-31)`. The command `dnf install` alone keeps a test package with the same version number, so another build in the last line means that the package was not replaced.

3. Open Resolvent and press **Version 3.0.0** in About 7 times, as on Windows.

## 7. Publish the release

1. Open [a new release](https://github.com/kapoyhimousername/resolvent-win/releases/new).
2. Click **Choose a tag** (newer pages say **Select tag**), type `v3.0.0`, and click **Create new tag: v3.0.0 on publish**.
3. Set **Target** to `main`.
4. Type `Resolvent 3.0.0` as the title.
5. Copy the text of [release-notes/3.0.0.md](release-notes/3.0.0.md) into the description. The button **Copy raw file** above the file copies it.
6. Drag 3 files into the box "Attach binaries": the signed installer from the folder of step 4, and the RPM and the tar.gz from `Downloads\resolvent-linux-3.0.0`. Wait until the name and size of each appear.
7. Leave **Set as a pre-release** off and **Set as the latest release** on. Click **Publish release**.

A good result: the [Releases page](https://github.com/kapoyhimousername/resolvent-win/releases) shows "Resolvent 3.0.0" with the label **Latest**, and the 3 files are under **Assets**.

## 8. Clean up

- In Downloads, delete `resolvent-app-3.0.0`, `resolvent-app-3.0.0.txt`, `resolvent-linux-3.0.0`, the zip files, and the unsigned test installer. Two installers with the same name are easy to confuse.
- Delete the `resolvent-win-old-...` folder in Documents when nothing in it is needed.

## For the next version

Before a release, whoever prepares it updates the table at the top, the version numbers in this file, `CHANGELOG.md`, and a new file in `docs/release-notes`.
