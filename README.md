<p align="center">
  <img src="assets/brand/about-banner.png" alt="Resolvent by Vince Retutal" width="240">
</p>

# Resolvent

[![Build and test](https://github.com/kapoyhimousername/resolvent-win/actions/workflows/build.yml/badge.svg?branch=dev)](https://github.com/kapoyhimousername/resolvent-win/actions/workflows/build.yml)

Resolvent is a Windows 11 app that measures DNS resolvers on the network your PC is connected to and recommends what to set on each of your devices. It tests every resolver the way phones, consoles, and laptops actually use it, and it reports each result as a time in milliseconds with a 95% range.

> **Status:** Resolvent 2.1.0 is the current version. The [changelog](https://github.com/kapoyhimousername/resolvent-win/blob/main/CHANGELOG.md) lists what is new. Download the signed installer from [Releases](https://github.com/kapoyhimousername/resolvent-win/releases). The `main` branch holds tested releases, and later work goes to the `dev` branch. The [user manual](https://github.com/kapoyhimousername/resolvent-win/blob/main/docs/MANUAL.md) describes the app.

## What Resolvent does

**Protocols and addresses**

- Tests unencrypted DNS over UDP and TCP, DNS over TLS (DoT), DNS over HTTPS (DoH), DNS over HTTP/3 (DoH3), and DNS over QUIC (DoQ).
- Tests over IPv4 only, IPv6 only, or both.
- Skips a protocol the current network refuses, and says so. A blocked port never counts against a resolver.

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

- Asks every server the same domains in random order, half of them in bursts of 8 as when a page opens, with a pace limit for each server.
- Retries UDP queries the way Windows does: once after 1 second, with a failure at 5 seconds.
- Reuses open connections for encrypted protocols, as devices do, and measures the cost of a new connection separately.
- Pings your router throughout the test and sets aside moments when the Wi-Fi spikes or packets to several DNS providers are lost, for every resolver equally.
- Measures how close the servers in each answer are. A resolver that sends you to a distant content server gets a worse score.

**Results and decisions**

- Scores each server as the time one everyday lookup costs: lookup time, new connections, resent and failed lookups, and the distance of the answers. Servers are compared domain by domain. A server that the test cannot tell from the fastest, or that is less than 3 ms or 5% slower, is tied with it.
- Recommends settings for your router (for example a TP-Link Deco or an ASUS ZenWiFi), iPhone, Android, and Windows, from either different DNS providers (safer) or the same DNS provider (more consistent content servers).
- Compares any tests you pick. It recommends a change only after at least 4 Standard or Thorough tests: 2 at peak hours and 2 off-peak, on at least 2 days.
- Saves each test as JSON, CSV, and an HTML report.

**Windows design**

- Glass cards over Mica, in light or dark to match Windows. Motion follows the Windows Animation effects setting or a choice in Settings. Layouts stay readable at any window size, in every Snap Layout zone, at display scaling from 100% to 200%, and with text up to 225%.
- Explains every control with a tooltip and every section with a help button.
- Shows the test progress on its taskbar button.

## Privacy

Resolvent has no account. It sends no telemetry and does not check for updates. Besides the DNS queries to the resolvers you pick, it sends only these:

- When it identifies the network: a DNS query to OpenDNS that returns your public address, a DNS query to Team Cymru (through 1.1.1.1) for the name of your internet provider, and a DNS query to 1.1.1.1 for the name of the nearest Cloudflare site.
- Before a test: a TLS handshake with 1.1.1.1, 8.8.8.8, and 9.9.9.9 to check that nothing decrypts HTTPS on your PC, and DoH lookups through Cloudflare or Google for the addresses of encrypted resolvers that are listed by name.
- During a test: one ping a second to your router, HTTPS connections to the addresses that resolvers return (to see which answer is nearest), and Team Cymru lookups for the owners of those addresses.

## System requirements

- Windows 11 (64-bit)

## How every build is tested

Each push to the `dev` or `main` branch runs [this workflow](https://github.com/kapoyhimousername/resolvent-win/blob/dev/.github/workflows/build.yml):

1. Lint, type checks, and the test suite on Linux, including the fake network, which runs scripted resolvers over all six protocols.
2. The same tests on Windows Server 2025.
3. A PyInstaller build of `Resolvent.exe`, followed by a check of its version information, icon sizes, and subsystem.
4. An Inno Setup installer, installed silently for the current user, with checks of the Start menu shortcut and the Installed apps entry.
5. The installed app's built-in self-test, which checks its identity, taskbar ID, icon resources, window, settings, and test engine, and sends one real DNS query over each of the six protocols.
6. A real Quick test from the installed app against four public resolvers over all six protocols, which must produce ranked results and every report file.
7. A silent uninstall that must leave no files, shortcuts, or registry entries behind.

The installer and the logs from each run are kept as build artifacts for 14 days.

## Building from source

You need Python 3.13 (64-bit) and, for the installer, Inno Setup 6.5 or later (6.x).

```powershell
python -m pip install -e ".[dev,build]"
python tools/build_resources.py
python tools/make_version_file.py
python -m pytest
python -m PyInstaller --noconfirm --clean resolvent.spec
python tools/check_exe.py dist/Resolvent/Resolvent.exe
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\resolvent.iss
```

The installer appears in `installer\output`. Release builds are signed on the author's PC with a self-signed certificate, as described in [docs/signing.md](https://github.com/kapoyhimousername/resolvent-win/blob/dev/docs/signing.md). The certificate and its password never enter this repository. CI tests the signing scripts with a throwaway certificate on every build and deletes it afterwards.

### Checking a build on your PC

[docs/checking-a-build.md](https://github.com/kapoyhimousername/resolvent-win/blob/dev/docs/checking-a-build.md) walks through installing a development build, running its self-test and a Quick test, and what good and bad results look like.

### Running a test without the window

The installed app can run a test from PowerShell. It runs the same checks as the window first and refuses to start when the network is the locked Converge network or when something decrypts HTTPS.

```powershell
$exe = "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe"
Start-Process $exe -ArgumentList '--test','--profile','quick','--out',"$HOME\quick.json",'--log',"$HOME\quick.log" -Wait
Get-Content "$HOME\quick.log"
```

Options: `--profile` (quick, standard, thorough, overnight), `--resolvers` (default, all, or ids separated by commas), `--protocols` (udp, tcp, dot, doh, doh3, doq), `--family` (auto, ipv4, ipv6, both), and `--budget` (household or mobile). Results go to `Documents\Resolvent\runs`.

## Changing the code

[AGENTS.md](https://github.com/kapoyhimousername/resolvent-win/blob/dev/AGENTS.md) describes the parts of the code, the order of work and the rules that do not change.

## Project layout

The paths below are on the `dev` branch until the first release.

| Path | Contents |
| --- | --- |
| `src/resolvent` | The app: window, test engine, Windows helpers, self-test |
| `src/resolvent/defaults` | The shipped settings, resolver catalog, domain sets, and HTTPS targets |
| `tests` | The test suite and the fake network (`tests/fakenet`) |
| `assets` | The app icon, PNG sizes from 16 to 1024 px, and brand images |
| `installer` | The Inno Setup script |
| `tools` | Build helpers: resources, version information, exe checks, icon builder. `tools/signing`: the signing scripts |
| `docs` | The user manual, the method and its evidence, the design and writing rules, the requirements tracker, the plans, the build check procedure, and the signing guide |

## Author

Resolvent is made by Vince Retutal.

- Email: varetutalisawesome@gmail.com
- Discord: `_vret`

Copyright © 2026 Vince Retutal. All rights reserved.
