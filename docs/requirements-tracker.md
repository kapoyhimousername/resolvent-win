# Requirements tracker

This file lists every requirement Vince Retutal set for Resolvent 2.0.0 in the planning conversation of 6 December 2026, together with the stage that delivers it and its status. The build plan is the full specification: [Resolvent 2.0.0 for Windows: Build Plan](https://claude.ai/artifact/AMRwHqyswq3MzGqDUfqYe9). The approved screen designs are in the [GUI mockup](https://claude.ai/artifact/Uo6kEnUTJ7EkU89xudftPu).

Every stage ends by checking this file line by line. A requirement is marked Done only when a test, the Windows mock build, or the user's first-run checklist shows it working.

Status values: Planned, In progress, Done.

Last checked: 6 December 2026, after Stage 0 (Windows mock build run 47615881396 passed every step).

## Scope and platform

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R01 | Windows 11 (64-bit) only. Tests every network except the Converge and Flint 2 network | 1, 2 | Planned |
| R02 | Remove the converge-flint2 profile, SSH, AdGuard Home, and all router management code | 1 | Planned |
| R03 | Support plain DNS over UDP and TCP, DoT, DoH, DoH3, and DoQ | 1 | Planned |
| R04 | Offer IPv4 only, IPv6 only, or both | 1, 2 | Planned |
| R05 | Methodology that reflects real-world performance (see R40 to R46) | 1 | Planned |
| R06 | Compare any runs the user picks | 2 | Planned |
| R07 | Import the 13 Linux runs from Resolvent 1.2.0 read-only, under their own network | 2 | Planned |
| R08 | A complete user manual | 2 | Planned |
| R09 | Works when the user changes Windows DNS settings (manual IPs, DoH, DoT). The router's DNS comes from DHCP, not from the PC's own setting | 1 | Planned |

## Look and feel

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R10 | Modern, sleek glass look (Mica) that matches the approved mockup and does not look like a generic template | 2 | Planned |
| R11 | Follows the Windows light or dark setting, with an override in Settings | 2 | Planned |
| R12 | Visual presentation (diagrams, tiles, gauges, range bars) instead of plain text, while keeping full detail | 2 | Planned |
| R13 | Tooltips on every control and a "?" teaching tip on every card | 2 | Planned |
| R14 | Buttons that open the matching Windows settings: power, sleep, Windows Update, Wi-Fi, adapter DNS, VPN, Windows Security, Task Manager | 2 | Planned |
| R15 | All text follows the writing style rules in the plan (complete sentences, no LLM patterns) | 1, 2 | Planned |
| R16 | No text overflow at any size. Automated layout checks at 100% to 200% scaling and many window widths (the mockup's DoH3 chip fault) | 2 | Planned |
| R17 | Presentable in every Snap Layout zone and at any size the user drags to. Minimum 640 x 560, collapsing sidebar, remembered position | 2 | Planned |
| R18 | Better than the old Ultimate DNS Bench, UDB Enterprise Architect, and Resolvent 1.2.0 combined, with every flaw found in the review fixed | 1, 2 | Planned |

## Identity, icon, and brand

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R20 | The taskbar icon shows correctly everywhere, in every state, without restarting Explorer or clearing icon caches | 0, 2 | In progress |
| R21 | Fixed taskbar ID `VinceRetutal.Resolvent`, set before any window exists | 0 | Done |
| R22 | Window icon compiled into the app as PNG resources | 0 | Done |
| R23 | Author details in the exe's version resource | 0 | Done |
| R24 | Names follow Microsoft guidance: title bar `Resolvent` or `<report> - Resolvent`, no version in the title, one Start shortcut, FileDescription `Resolvent` | 0, 2 | In progress |
| R25 | "by Vince Retutal" only in the sidebar footer, the About page, and exported report footers | 2 | Planned |
| R26 | Version visible in the sidebar footer, the About page, and Installed apps | 2 | Planned |
| R27 | The minimal `Resolvent.ico` for the exe, installer, shortcuts, and taskbar. The complete .ico is not used | 0 | Done |
| R28 | Brand images used appropriately: minimal PNG in the app, complete PNG on the opening screen and installer, JPEGs where an opaque background is needed | 2 | Planned |
| R29 | About banner: the complete JPEG cropped around the tile and plate, corners rounded at 21.8% of its width to match the icon | 0, 2 | In progress |
| R30 | About page shows "Made by Vince Andrei B. Retutal", email, Facebook, and Discord `_vret` | 2 | Planned |

## Network detection and safety

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R31 | Detect the network at startup behind a blurred loading panel. No hard-coded network profile | 1, 2 | Planned |
| R32 | Detect network changes while the app is open through Windows change notices, without polling | 1 | Planned |
| R33 | Saved networks with user-chosen names. The Converge and Flint 2 network is shown with testing turned off | 1, 2 | Planned |
| R34 | Mobile data (hotspot, tethering, built-in modem) detected automatically, with phone device cards and a metered warning | 1, 2 | Planned |
| R35 | Four safety confirmations before every test, each ticked separately: antivirus web protection (red, first), VPN, ad blockers, DNS apps | 1, 2 | Planned |
| R36 | A live certificate check locks Continue while interception is found | 1 | Planned |
| R37 | A reminder after each test to turn web protection back on | 2 | Planned |

## Methodology

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R40 | Shuffled, interleaved rounds with per-resolver pace limits | 1 | Planned |
| R41 | Windows-like UDP behavior: one retry after 1 second, failure at 5 seconds | 1 | Planned |
| R42 | Router ping baseline, Wi-Fi readings, and background traffic monitor. Spikes are set aside for every resolver | 1 | Planned |
| R43 | Score in milliseconds with 95% ranges. Overlapping ranges are ties. Failures cost time | 1 | Planned |
| R44 | Device cards for routers, iPhone, Android, and Windows, with "different companies" and "same company" choices | 1, 2 | Planned |
| R45 | Test lengths Quick 5, Standard 15, Thorough 30, Overnight 8 hourly runs. A change needs 4 Standard runs: 2 peak, 2 off-peak, 2 days | 1, 2 | Planned |
| R46 | Engine and window run as separate processes of one exe. No PowerShell or cmd windows | 0, 1 | In progress |

## Installer, signing, and delivery

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R50 | PyInstaller one-folder build and an Inno Setup installer | 0, 2 | In progress |
| R51 | Installer asks: "Only for me" (preselected) or all users | 0, 2 | In progress |
| R52 | Reports in `Documents\Resolvent`, settings in `%APPDATA%\Resolvent` | 1, 2 | Planned |
| R53 | Self-signed code signing: `CN=Vince Retutal, L=Cebu, C=PH, E=...`, RSA 4096, SHA-256, 10 years, DigiCert timestamp with Sectigo fallback | 2, 3 | Planned |
| R54 | Installer option to trust the publisher certificate on any PC | 2 | Planned |
| R55 | Verbatim, numbered procedures for every step the user performs | 0 to 3 | In progress |
| R56 | Every build is compiled, installed, self-tested, and uninstalled on a Windows runner before it reaches the user | 0 | Done |
| R57 | Public repository `kapoyhimousername/resolvent-win` with a full description and README. Work goes to `dev`, tested releases to `main` | 0 | In progress |
| R58 | The finished app is committed and pushed to the repository | 3 | Planned |
| R59 | No invented facts or check results. Every check reported as run was run | All | In progress |
