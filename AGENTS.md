# Working on Resolvent

This file is for whoever changes this repository: a person, or a coding assistant from any vendor. Together with `docs/` it holds what is needed to continue the project without any earlier conversation.

## What Resolvent is

Resolvent measures DNS resolvers from the PC it runs on, and recommends which DNS servers to set on a router, a phone or a PC. It is an app for Windows 11 and Linux from one code base (Python, PySide6 with QML), made by Vince Retutal, who decides what goes into it and publishes every release.

| Read | For |
| --- | --- |
| `docs/continue.md` | Where the work stands now. Read it right after this page |
| `docs/files.md` | What every file is for |
| `docs/MANUAL.md` | What the app does, as the user sees it |
| `docs/METHOD.md` | How a test measures and scores, and the evidence behind each choice |
| `docs/DESIGN.md` | How the window and the report look, move and lay out |
| `docs/WRITING.md` | How every text is written |
| `docs/requirements-tracker.md`, `docs/decisions.md` | What was asked for, version by version, and why it was decided so |
| `docs/router-test.md` | My router, the hidden section for the owner's network |
| `docs/resolver-sources.md` | Source and last check of every resolver address |
| `docs/future-releases.md` | What is planned, and what has to be settled first |
| `CHANGELOG.md`, `docs/release-notes/` | What each version added, changed and fixed |
| `docs/checking-a-build.md`, `docs/releasing.md`, `docs/signing.md` | What the owner does with a finished build |

## Where things are

| Path (under `src/resolvent`) | Contents |
| --- | --- |
| `defaults/*.toml` | Resolvers, domains, targets, test lengths, limits and weights |
| `netcheck.py` | Before a test: redirected DNS, blocked protocols, IPv6. During a test: is the internet there |
| `plan.py`, `pacing.py`, `runner.py`, `transports.py` | Which lookups are sent, how fast, and over which protocol |
| `analyze.py`, `scoring.py`, `stats.py` | From raw lookups to scores, ranges and ties |
| `recommend.py`, `decide.py` | Servers for each device, and the decision over several tests |
| `report.py`, `htmlreport.py`, `reportkit/` | `summary.json`, and `report.html` with its CSS, script and fonts |
| `engine/`, `session.py`, `headless.py` | The engine process and how the window or the command line drives it |
| `gui/`, `gui/qml/` | The window. `gui/theme.py` has the colors, `gui/qml/parts` the shared components |
| `router/` | My router: PIN, SSH, the router's settings, guards, passwords |
| `winshell.py`, `winnet.py`, `gui/winfx.py` | Windows: taskbar, network, window effects |
| `linnet.py`, `gui/linuxfx.py` | Linux: network, Wi-Fi, desktop. `winnet.py`, `wifi.py`, `safety.py` and `gui/desktop.py` pick the right side |
| `selftest.py`, `gui/uitest.py`, `gui/layoutcheck.py` | Checks that run inside the installed app |

## Set up

```
python -m pip install -e ".[dev,build]"
python tools/build_resources.py
python -m resolvent
```

It starts on Windows and on Linux. Run `tools/build_resources.py` again after any change to a QML file, because the app loads the compiled copy.

## The order of work

1. Read the code before you change it. Do not guess what a file holds.
2. Work on `dev`. `main` holds released versions only.
3. Change what was asked for and leave the rest as it is. Name other problems you notice instead of fixing them on the side.
4. For a change to the measurement or the score, collect evidence first. Compare the old and the new way on the same data, and write the result into `docs/METHOD.md`.
5. Add or change tests with the code, for faults and strange cases too: no answer, a wrong answer, a lost connection, a missing tool. A test server for all six protocols is in `tests/fakenet`. A new file gets its row in `docs/files.md`.
6. Run `python tools/check_all.py`. After a change to the window, add `--with-layout`. After a change to any text, run `python tools/check_writing.py`.
7. Look at pictures of what you changed, in light and dark mode, narrow and wide, and with large text. `RESOLVENT_SHOTS=<folder>` makes the layout check save them.
8. Update the manual and `CHANGELOG.md`. Update the tracker when a requirement or a decision changed.
9. Push to `dev` and follow the workflow in `.github/workflows/build.yml` to its end. It builds the three packages, installs each, runs real tests and removes them.
10. The owner tests the packages on his PCs. Prepare `docs/releasing.md` and a file in `docs/release-notes` for the version. The owner then follows `docs/releasing.md`.

A pull request or a report says which checks were run and which were only thought through. A check that did not run is never described as passed.

## Rules that do not change

- **Secrets.** The signing certificate and its password never enter this repository, a chat or CI. Signing happens on the owner's PC. `.gitignore` blocks `*.pfx`, `*.p12`, `*.key`, `*.pem`, `*.cer`, `/signing/` and `.env`. CI signs with a throwaway certificate and deletes it.
- **The PIN** of My router stays out of code, tests, documents and commit messages. `router/gate.py` holds only its salted hash.
- **Router passwords** go to the password store of the system or stay in memory. Nothing is sent to a router before its SSH key matches the saved one, because two of the owner's routers use the same address.
- **Private data.** The owner allows facts of his home network in the documents. Test results, passwords and keys stay out. Tests use made-up data.
- **Politeness to DNS providers.** The limits in `resolvent.toml` have a ceiling in `settingsrules.py`. Do not raise it without asking the owner.
- **Comparable tests.** The four built-in test lengths mean the same in every copy of a version. When the measurement changes so much that old and new tests no longer agree, raise `METHOD` in `plan.py`. Older tests then stay viewable and stop counting toward a recommendation.
- **No contact with other servers** besides the ones the manual lists under privacy.
- **Both systems.** A change works on Windows and on Linux, and with Qt 6.11, which Fedora 44 has.
- **Lists.** Built-in domains are only added to. A new resolver address needs a source and an answer in `tools/verify_resolvers.py`.
- **Existing features stay.** A feature nobody mentioned is a feature that works. Motion, light and glass are part of the product, so performance work makes them cheaper and keeps them.
- **Tags and releases** are made by the owner on GitHub.

## Version numbers

The version is written in `pyproject.toml`, `src/resolvent/identity.py` (twice), `installer/resolvent.iss` (twice) and `.github/workflows/build.yml`. A test compares the first three. The Linux packages read it from `identity.py`. The documents name it too: search for the old number before a release.
