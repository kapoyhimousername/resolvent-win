# Working on Resolvent

This file is for whoever changes this repository: a person, or a coding assistant from any vendor. Together with `docs/` it holds what is needed to continue the project without any earlier conversation.

## What Resolvent is

Resolvent measures DNS resolvers from the PC it runs on, and recommends which DNS servers to set on a router, a phone or a PC. It is a Windows 11 app (Python 3.13, PySide6 with QML), made by Vince Retutal, who decides what goes into it and publishes every release.

| Read | For |
| --- | --- |
| `docs/MANUAL.md` | What the app does, as the user sees it |
| `docs/METHOD.md` | How a test measures and scores, and the evidence behind each choice |
| `docs/DESIGN.md` | How the window and the report look, move and lay out |
| `docs/WRITING.md` | How every text is written |
| `docs/requirements-tracker.md` | What was asked for, version by version, with the decisions |
| `docs/future-releases.md` | What is planned, and what has to be settled first |
| `CHANGELOG.md`, `docs/release-notes/` | What each version added, changed and fixed |
| `docs/checking-a-build.md`, `docs/releasing.md`, `docs/signing.md` | What the owner does with a finished build |

## Where things are

| Path (under `src/resolvent`) | Contents |
| --- | --- |
| `defaults/*.toml` | Resolvers, domains, targets, test lengths, limits and weights |
| `plan.py`, `pacing.py`, `runner.py`, `transports.py` | Which lookups are sent, how fast, and over which protocol |
| `analyze.py`, `scoring.py`, `stats.py` | From raw lookups to scores, ranges and ties |
| `recommend.py`, `decide.py` | Servers for each device, and the decision over several tests |
| `report.py`, `htmlreport.py`, `reportkit/` | `summary.json`, and `report.html` with its CSS, script and fonts |
| `engine/`, `session.py`, `headless.py` | The engine process and how the window or the command line drives it |
| `gui/`, `gui/qml/` | The window. `gui/theme.py` has the colors, `gui/qml/parts` the shared components |
| `winshell.py`, `winnet.py`, `wifi.py` | Windows: taskbar, network, Wi-Fi |
| `selftest.py`, `gui/uitest.py`, `gui/layoutcheck.py` | Checks that run inside the installed app |

## Set up

```
python -m pip install -e ".[dev,build]"
python tools/build_resources.py
python -m resolvent
```

The window also starts on Linux, for work on the layout. Run `tools/build_resources.py` again after any change to a QML file, because the app loads the compiled copy.

## The order of work

1. Read the code before you change it. Do not guess what a file holds.
2. Work on `dev`. `main` holds released versions only.
3. Change what was asked for and leave the rest as it is. Name other problems you notice instead of fixing them on the side.
4. For a change to the measurement or the score, collect evidence first. Compare the old and the new way on the same data, and write the result into `docs/METHOD.md`.
5. Add or change tests with the code. A test server for all six protocols is in `tests/fakenet`.
6. Run `python tools/check_all.py`. After a change to the window, add `--with-layout`. After a change to any text, run `python tools/check_writing.py`.
7. Look at pictures of what you changed, in light and dark mode, narrow and wide, and with large text. `RESOLVENT_SHOTS=<folder>` makes the layout check save them.
8. Update the manual and `CHANGELOG.md`. Update the tracker when a requirement or a decision changed.
9. Push to `dev` and follow the workflow in `.github/workflows/build.yml` to its end. It builds the installer, installs it, runs a real test and uninstalls it.
10. The owner tests the installer on a real PC. Prepare `docs/releasing.md` and a file in `docs/release-notes` for the version. The owner then follows `docs/releasing.md`.

A pull request or a report says which checks were run and which were only thought through. A check that did not run is never described as passed.

## Rules that do not change

- **Secrets.** The signing certificate and its password never enter this repository, a chat or CI. Signing happens on the owner's PC. `.gitignore` blocks `*.pfx`, `*.p12`, `*.key`, `*.pem`, `*.cer`, `/signing/` and `.env`. CI signs with a throwaway certificate and deletes it.
- **Private data.** This repository is public. Test results of real networks, network names, addresses and router settings stay out of it. Tests use made-up data.
- **Politeness to DNS providers.** The limits in `resolvent.toml` have a ceiling in `settingsrules.py`. Do not raise it without asking the owner.
- **Comparable tests.** The four built-in test lengths mean the same in every copy of a version. When the measurement changes so much that old and new tests no longer agree, raise `METHOD` in `plan.py`. Older tests then stay viewable and stop counting toward a recommendation.
- **No contact with other servers** besides the ones the manual lists under privacy.
- **The locked network.** The app refuses to test one known network until its own version exists (`docs/future-releases.md`, section 1).
- **Existing features stay.** A feature nobody mentioned is a feature that works. Motion, light and glass are part of the product, so performance work makes them cheaper and keeps them.
- **Tags and releases** are made by the owner on GitHub.

## Version numbers

The version is written in `pyproject.toml`, `src/resolvent/identity.py` (twice), `installer/resolvent.iss` (twice) and `.github/workflows/build.yml`. A test compares the first three. The documents name it too: search for the old number before a release.
