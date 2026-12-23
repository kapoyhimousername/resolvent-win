# Changelog

This file lists what each version of Resolvent added, changed and fixed, and where the change is in the code. The newest version comes first. The evidence behind changes to the measurement is in [docs/METHOD.md](docs/METHOD.md).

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
