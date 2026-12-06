<p align="center">
  <img src="assets/brand/about-banner.png" alt="Resolvent by Vince Retutal" width="240">
</p>

# Resolvent

[![Build and test](https://github.com/kapoyhimousername/resolvent-win/actions/workflows/build.yml/badge.svg?branch=dev)](https://github.com/kapoyhimousername/resolvent-win/actions/workflows/build.yml)

Resolvent is a Windows 11 app that measures DNS resolvers on the network your PC is connected to and recommends what to set on each of your devices. It tests every resolver the way phones, consoles, and laptops actually use it, and it reports each result as a time in milliseconds with a 95% range.

> **Status:** Resolvent 2.0.0 is in development and is built in stages. Work in progress is on the [`dev` branch](https://github.com/kapoyhimousername/resolvent-win/tree/dev), which currently holds Stage 0: the project setup, the Windows build and test pipeline, and the fake test network. The `main` branch receives only tested releases. The app is not ready to use yet.

## What Resolvent does

**Protocols and addresses**

- Tests plain DNS over UDP and TCP, DNS over TLS (DoT), DNS over HTTPS (DoH), DNS over HTTP/3 (DoH3), and DNS over QUIC (DoQ).
- Tests over IPv4 only, IPv6 only, or both.
- Marks a protocol as blocked on the current network when the network does not let it through, so a blocked port never counts against a resolver.

**Network detection**

- Detects the current network when it starts: Wi-Fi band and signal, router, the DNS the router hands out, internet provider, the nearest Cloudflare site, and IPv6 support.
- Notices when you switch networks while it is open, through Windows change notices.
- Saves each network under a name you choose and recognizes it the next time you connect. Mobile data through a phone hotspot or USB tethering is detected automatically.
- Works correctly even when you set your own DNS servers, DoH, or DoT in Windows, because every test talks to each resolver directly.

**Safety checks before each test**

- Asks you to confirm four things separately before every test: antivirus web protection is off, no VPN is on, no ad-blocking app is filtering, and no DNS app is running.
- Checks the certificates on encrypted DNS and refuses to start while it finds interception, such as an antivirus web shield that re-signs encrypted traffic.
- Reminds you to turn web protection back on when the test ends.

**Measurement**

- Spreads queries across all resolvers in a shuffled order every round, with a pace limit for each resolver.
- Retries UDP queries the way Windows does: once after 1 second, with a failure at 5 seconds.
- Reuses open connections for encrypted protocols, as devices do, and measures the cost of a new connection separately.
- Pings your router throughout the test and sets aside any moment when the Wi-Fi spikes, for every resolver equally.
- Measures how close the servers in each answer are, so a resolver that sends you to a distant content server scores lower.

**Results and decisions**

- Scores each resolver as the expected time of one everyday lookup, with failures counted as lost time, and marks resolvers whose ranges overlap as tied.
- Recommends settings for your router (for example a TP-Link Deco or an ASUS ZenWiFi), iPhone, Android, and Windows, from either different companies (safer) or the same company (more consistent content servers).
- Compares any runs you pick. It recommends a change only after at least four standard runs: two at peak hours and two off-peak, on at least two days.
- Exports each run as JSON, CSV, and an HTML report.

**Windows design**

- Uses the Windows 11 look with Mica, follows the light or dark setting, and stays readable at any window size, in every Snap Layout zone, and at display scaling from 100% to 200%.
- Explains every control with a tooltip and every section with a help button.
- Shows the test progress on its taskbar button.

## Privacy

Resolvent has no account, no telemetry, and no update check. It sends only DNS queries to the resolvers in your list, one request to 1.1.1.1 that returns your public IP address and the nearest Cloudflare site, one DNS lookup to Team Cymru for the name of your internet provider, and pings to your router during a test.

## System requirements

- Windows 11 (64-bit)
- About 250 MB of disk space

## How every build is tested

Each push to the `dev` or `main` branch runs [this workflow](https://github.com/kapoyhimousername/resolvent-win/blob/dev/.github/workflows/build.yml):

1. Lint, type checks, and the test suite on Linux, including the fake network, which runs scripted resolvers over all six protocols.
2. The same tests on Windows Server 2025.
3. A PyInstaller build of `Resolvent.exe`, followed by a check of its version information, icon sizes, and subsystem.
4. An Inno Setup installer, installed silently for the current user, with checks of the Start menu shortcut and the Installed apps entry.
5. The installed app's built-in self-test, which checks its identity, taskbar ID, icon resources, window, and test engine.
6. A silent uninstall that must leave no files, shortcuts, or registry entries behind.

The installer and the logs from each run are kept as build artifacts for 14 days.

## Building from source

You need Python 3.13 (64-bit) and, for the installer, Inno Setup 6.

```powershell
python -m pip install -e ".[dev,build]"
python tools/build_resources.py
python tools/make_version_file.py
python -m pytest
python -m PyInstaller --noconfirm --clean resolvent.spec
python tools/check_exe.py dist/Resolvent/Resolvent.exe
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\resolvent.iss
```

The installer appears in `installer\output`. Release builds are signed on the author's PC. The signing certificate never enters this repository.

## Project layout

The paths below are on the `dev` branch until the first release.

| Path | Contents |
| --- | --- |
| `src/resolvent` | The app: window, test engine, Windows helpers, self-test |
| `tests` | The test suite and the fake network (`tests/fakenet`) |
| `assets` | The app icon, PNG sizes from 16 to 1024 px, and brand images |
| `installer` | The Inno Setup script |
| `tools` | Build helpers: resources, version information, exe checks, icon builder |
| `docs` | The requirements tracker |

## Author

Resolvent is made by Vince Retutal.

- Email: varetutalisawesome@gmail.com
- Discord: `_vret`

Copyright © 2026 Vince Retutal. All rights reserved.
