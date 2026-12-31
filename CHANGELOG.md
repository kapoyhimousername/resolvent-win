# Changelog

This file lists what each version of Resolvent added, changed and fixed, and where the change is in the code. The newest version comes first. The evidence behind changes to the measurement is in [docs/METHOD.md](docs/METHOD.md).

## 3.0.0 (built on 31 December 2026)

One app for Windows 11 and Linux. It replaces 2.1.0 on Windows and 1.2.0 on Linux.

### Systems and packages

| Change | Code |
| --- | --- |
| The app runs on Linux with everything it does on Windows. Network, Wi-Fi, DNS servers, VPN and security apps are read with the tools of the system and without root | `linnet.py`, `gui/linuxfx.py`, `gui/desktop.py` |
| A Fedora package (RPM) for Fedora 44 and later, and an archive for other Linux systems | `packaging/` |
| The dock on Linux shows Resolvent's icon. 1.2.0 used the stock icon `network-workgroup`. The menu entry has a name of its own, so an old entry of 1.2.0 cannot take its place | `packaging/linux`, `identity.DESKTOP_ID` |
| dnspython 2.9.2 in every package | `pyproject.toml`, `packaging/fedora/build.sh` |
| License GPL-3.0, with a list of the work of others | `LICENSE`, `THIRD_PARTY_NOTICES.md` |

### Checks before a test

| Change | Before | Now | Code |
| --- | --- | --- | --- |
| Locked network | The owner's Converge network could not be tested, and neither could other Converge lines at the same address | No network is locked | `networks.py`, `netcheck.py` |
| Redirected DNS | Not noticed | Found with several addresses, for IPv4 and IPv6 apart, also when a network redirects only the servers it knows. The message names the PC as a possible cause | `netcheck.py` |
| Blocked protocols | Only a refusal was noticed | A network that drops packets without an answer is noticed too | `netcheck.py` |
| IPv6 | Offered when the PC had an address | Offered when a real lookup worked | `netcheck.py` |

### Measurement

- **Internet loss.** A test waits for up to 4 hours, asks the lost lookups again and goes on. After 10 minutes, a red dialog tells about it without stopping anything (`runner.py`, `session.py`, `OfflineDialog.qml`).
- **Lists.** 95 more domains in the lists that are on: Philippine services, popular in the Philippines, popular in Asia, more servers of phone apps, and a list for gambling websites. No domain was removed (`defaults/domains.toml`, `docs/METHOD.md`).
- **Resolvers.** 7 more public resolvers (IIJ, CleanBrowsing, DNS4EU in 2 versions, 114DNS, Volcano Engine, CIRA). 18 others have more protocols or addresses, for example DoH3 and DoQ at Quad9 (`defaults/resolvers.toml`, `docs/resolver-sources.md`).
- **Selected from the start:** Automatic DNS and 13 public resolvers. Quad9 without filter and with ECS, and Gcore are new among them. A selection from an earlier version gets both once (`defaults/resolvers.toml`, `pages/TestPage.qml`).
- A server with too few checked answers got a distance of 0 ms, as if its answers were the nearest. It now gets the median distance of the other servers (`scoring.py`).
- Whether a provider answers from a shared cache is decided with 20,000 random draws instead of 300. With 300, a clear case could go the wrong way and shift the scores of a provider by about 2 ms (`stats.median_gap_ci`).
- Up to 16 bursts per server instead of 10, so half of the longer list still goes in bursts (`plan.py`).
- Tests from before 3.0.0 can be opened and compared. They do not count toward a recommendation, because they looked up fewer domains (`METHOD` in `plan.py`).
- A Standard test at home takes about 9 minutes instead of 6, and a Thorough one about 18 instead of 11 to 12.

### Window

- **Test page:** one line for each choice, which opens in place, and a panel with time, size and the start button that stays in view. In a narrow window it is a floating bar (`pages/TestPage.qml`, `pages/test/`).
- **Results:** the name of the test and 3 views (overview, charts, all numbers) stay at the top (`pages/ResultsPage.qml`).
- **About:** a smaller logo beside the version, contact details as rows, and the build of the app.
- **Settings > Resolvers** says that the list is complete, how many servers each resolver has, and which are selected from the start.
- **Report:** `report.html` has the fonts of the window, its sidebar, and its 3 views. Printed, it has white paper in light mode too, and the details of the servers stand in 2 columns (`htmlreport.py`, `reportkit/`).
- One handler for the mouse wheel on every page. Cards below the visible part no longer wait for the scroll position (`parts/Wheel.qml`, `parts/Page.qml`).
- Own fonts (Google Sans Flex and Google Sans Code) and own icons on both systems (`gui/fonts`, `parts/icons.js`).
- Floating parts are liquid glass that shows the page through it (`parts/FloatGlass.qml`).

### Fixed

- The blurred background of a dialog kept its old size when the window was resized while the dialog was open.
- The selection mark in the narrow sidebar sat beside its icon.
- The Windows installer copied a new version over the old one and left libraries of the old version behind. It now clears that folder first. Settings and tests lie elsewhere (`installer/resolvent.iss`).
- The box of a choice chip touched its border.
- Rows of the ranking chart and the examples in the resolver editor were 23 px high, less than the 24 px that a pointer needs.
- With text at 200% and more, the footer of the sidebar, the switches and the dialog about lost internet no longer run out of their boxes. The bubble of a chart stays inside the chart.
- An error in a command without a window (self-test, test, layout check) ends with a report. The packaged Windows app used to show a message box and wait for a click (`cli.py`).

### For the project

- `docs/files.md` explains every file, and a test compares it with the repository. `docs/decisions.md` and `docs/continue.md` are new.
- GitHub builds and tries all three packages, on Windows, Fedora 44, Fedora 45 (X11 and Wayland) and Ubuntu 22.04.
- `tools/verify_resolvers.py`, `tools/verify_domains.py` and `tools/check_network.py` check the lists and the network checks against the real internet.
- The window test presses with the mouse of the system on Windows and Linux. Every build calculates its results a second time with separate code (`gui/hands.py`, `tools/click_check.py`, `tests/recount.py`).
- My router, a section for the owner's network, is described in `docs/router-test.md`.

## 2.1.0 (23 December 2026)

Tested by the owner on a Windows 11 PC on 23 December 2026: the taskbar icon after repeated installs, a Standard test, the report on desktop and phone, and tests from 2.0.0.

### Measurement

| Change | Before | Now | Code |
| --- | --- | --- | --- |
| Total speed at home | 10 lookups a second | 20 a second. The limit per server stays at 2, and mobile data stays at 5 in total | `defaults/resolvent.toml` |
| Length of a default test | Standard about 10 minutes, Thorough about 20 | Standard about 6 minutes, Thorough about 11 to 12 | `plan.py` |
| Common domains | One at a time | Half of them in bursts of 8 | `plan.py`, `runner.py` |
| Zones for uncached lookups | Assigned in turn, so servers got different ones | The same for every server | `plan.py` |
| Lookups on a new connection, per encrypted server and round | Quick 2, Standard 4, Thorough 6 | Quick 4, Standard 12, Thorough 12 | `defaults/resolvent.toml` |
| DoT with several lookups at once | One after another | Sent together, and matched by their ID | `transports.py` |
| DoH timing | Included work around the request | Timed at the request itself | `transports.py` |
| Packet loss at several DNS providers at once | Counted against each server | Set aside for every server | `analyze.py` |

### Scoring

| Change | Before | Now | Code |
| --- | --- | --- | --- |
| Comparing servers | The 95% range of each server alone | Domain by domain, with one 95% range for the difference | `scoring.py`, `stats.py` |
| Resent UDP lookups | Mostly hidden by the cap on the slowest 1% | The full 1-second wait counts | `scoring.py` |
| New encrypted connections | Not in the score | 20% of lookups carry the extra time. This is a setting | `scoring.py`, `settingsrules.py` |
| A domain that a server failed to answer | Left out of its lookup time | Filled in with a typical value for that server | `scoring.py` |
| Tests from 2.0.0 and 1.2.0 | 2.0.0 counted toward a recommendation | Both can be opened and compared. Neither counts | `decide.py`, `METHOD` in `plan.py` |

### Report

- `report.html` was rebuilt with a compact layout, the fonts of the owner's guide pages, and Resolvent's colors and logo (`htmlreport.py`, `reportkit/`).
- New content: every bar split into the parts of the score, lookup times by kind, all domains with the largest differences first, and a table of every number that sorts by any column.
- It has a floating bar, light and dark mode, a phone layout and a print layout. It works offline, and all data shows without scripts.
- In the grids, a small difference keeps a pale color. The full color needs at least twice the time of the fastest server.

### Window

- The details of a server show the five parts of its score and the time until a burst is answered (`DetailCard.qml`).
- The ranking starts with 25 servers, and **Show all** opens the rest. One slow server no longer squeezes the other bars (`RankingCard.qml`).
- The timeline marks moments of shared packet loss (`TimelineCard.qml`).
- Settings > Limits and scoring has the new field for connection share (`LimitsSection.qml`).
- Tips, help and notes are shorter and show one sentence per line (`Para.qml`, `ToolTip.qml`, `Help.qml`). About 150 texts were reworded.
- Text in dark mode has more contrast (`theme.py`).

### Speed of the window

| | 2.0.0 | 2.1.0 |
| --- | --- | --- |
| Opening a large test | 0.83 s | 0.18 s |
| Calculating a large test | 3.75 s | 1.18 s |
| Frames drawn by an idle window | 60 a second | 15 a second |

These times are from the Linux development machine. Motion, glass and light effects were kept.

### Fixed

- **Blank taskbar icon on the first start from the installer.** 2.0.0 named the icon as `Resolvent.exe,0`. Windows expects the icon's resource number there. The number is now correct, and the window sends its icon to the taskbar again 1.5, 5 and 15 seconds after it opens (`winshell.py`, `gui/app.py`). The fault depended on timing and never appeared in about 120 test installs of 2.0.0. The owner saw the correct icon on every start of 2.1.0.

### For developers

- `AGENTS.md`, `docs/METHOD.md`, `docs/DESIGN.md`, `docs/WRITING.md` and `docs/releasing.md` hold what is needed to continue the project from the repository alone.
- `tools/check_writing.py` checks every text against the writing rules and runs in CI.
- New tests: `tests/test_method.py` for the method, bursts over all protocols in `tests/test_transports.py`, and a check that the UI test's labels exist in the window.

### Not in this version

Domain and resolver lists from the internet, PDF export, testing on the Converge and Flint 2 network, and one installer for Windows and Linux are in [docs/future-releases.md](docs/future-releases.md).

## 2.0.0 (10 December 2026)

The first version for Windows 11, rewritten from the Linux tool Resolvent 1.2.0.

- Tests DNS over UDP and TCP, DoT, DoH, DoH3 and DoQ, over IPv4 and IPv6.
- Detects the network, and asks for four safety confirmations before each test.
- Shows results for one test, compares tests, and recommends servers for each device after 4 counted tests.
- Has a glass window with light and dark themes, a settings page for every list and limit, and an import for results from 1.2.0.
- Comes as a signed installer.
