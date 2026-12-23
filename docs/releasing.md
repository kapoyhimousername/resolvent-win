# Releasing a version

These steps take a tested build on `dev` to a signed release. They take about 20 minutes, and the owner does them on a Windows PC. Do them in order. The commands name version 2.1.0. For a later version, replace the number.

## Before you start

- The build was tested with [checking-a-build.md](checking-a-build.md).
- This PC has the signing certificate and Inno Setup 6. [signing.md](signing.md) describes both. They are set up once.
- The app folder of the build still exists. GitHub deletes it 14 days after the build.

| | For 2.1.0 |
| --- | --- |
| Build to sign | [Run 51157720486](https://github.com/kapoyhimousername/resolvent-win/actions/runs/51157720486), commit `43f9a57`, the build the owner tested. GitHub deletes its app folder early on 6 January 2027 (Philippine time) |
| Changes after that commit | Documents, and the list of files that the writing check reads. The app is the same |

## 1. Merge dev into main

1. Open [the comparison of `main` and `dev`](https://github.com/kapoyhimousername/resolvent-win/compare/main...dev).
2. Click **Create pull request**. Type `Resolvent 2.1.0` as the title, then click **Create pull request** again.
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

A good result: the last line shows `#define AppVersion "2.1.0"`. If it shows another version, the merge in step 1 did not happen. If the rename fails because a file is in use, close the windows that have the folder open and paste the block again.

## 3. Download the app folder

1. Open the build to sign from the table above. Sign in to GitHub first, because the download needs it.
2. Scroll down to **Artifacts** and click **resolvent-app-folder**. The browser saves a zip file of about 100 MB in Downloads.
3. In the same PowerShell window, paste:

```powershell
$app = "$HOME\Downloads\resolvent-app-2.1.0"
$zip = Get-ChildItem "$HOME\Downloads\resolvent-app-folder*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Expand-Archive -LiteralPath $zip.FullName $app -Force
(Get-Item "$app\Resolvent.exe").VersionInfo.FileVersion
```

A good result: `2.1.0.0`. If it shows `2.0.0.0`, the newest zip in Downloads is from the earlier release. Delete the folder `resolvent-app-2.1.0`, download the artifact again, and repeat the block.

## 4. Sign

In the same window, paste:

```powershell
cd "$HOME\Documents\resolvent-win\tools\signing"
powershell -NoProfile -ExecutionPolicy Bypass -File .\Sign-Release.ps1 -BuildDir "$HOME\Downloads\resolvent-app-2.1.0"
```

A good result: `OK   Resolvent.exe`, then `OK   Resolvent-2.1.0-win-x64-setup.exe`, then `Signed installer:` with its path. The end of [signing.md](signing.md) explains the error messages.

Open the folder with the signed installer:

```powershell
explorer "$HOME\Documents\resolvent-win\installer\output\signed"
```

## 5. Check the signed installer

1. Run `Resolvent-2.1.0-win-x64-setup.exe` from that folder. It installs over the test build, and settings and results stay.
2. Start Resolvent from the last page. The sidebar shows "Version 2.1.0".
3. In PowerShell, paste:

```powershell
Get-AuthenticodeSignature "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe" | Format-List Status, SignerCertificate
```

A good result: `Status : Valid`, and the certificate's subject starts with `CN=Vince Retutal`. The path is for an installation with **Only for me**.

## 6. Publish the release

1. Open [a new release](https://github.com/kapoyhimousername/resolvent-win/releases/new).
2. Click **Choose a tag** (newer pages say **Select tag**), type `v2.1.0`, and click **Create new tag: v2.1.0 on publish**.
3. Set **Target** to `main`.
4. Type `Resolvent 2.1.0` as the title.
5. Copy the text of [release-notes/2.1.0.md](release-notes/2.1.0.md) into the description. The button **Copy raw file** above the file copies it.
6. Drag the signed installer from the folder of step 4 into the box "Attach binaries". Wait until its name and size appear.
7. Leave **Set as a pre-release** off and **Set as the latest release** on. Click **Publish release**.

A good result: the [Releases page](https://github.com/kapoyhimousername/resolvent-win/releases) shows "Resolvent 2.1.0" with the label **Latest**, and the installer is under **Assets**.

## 7. Clean up

- In Downloads, delete `resolvent-app-2.1.0`, the two zip files, and the unsigned test installer. Two installers with the same name are easy to confuse.
- Delete the `resolvent-win-old-...` folder in Documents when nothing in it is needed.
- On the [Branches page](https://github.com/kapoyhimousername/resolvent-win/branches), delete `lab/icon-first-start` and `lab/qps`. They were test branches for 2.1.0.

## For the next version

Before a release, whoever prepares it updates the table at the top, the version numbers in this file, `CHANGELOG.md`, and a new file in `docs/release-notes`.
