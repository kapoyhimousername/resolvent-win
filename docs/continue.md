# Where the work stands

For whoever continues, a person or a language model. Read [AGENTS.md](../AGENTS.md) first, then this page. [files.md](files.md) explains every file.

**Now:** version 3.0.0 was released on 1 January 2027 from `main`. Later work goes to `dev`.

## Stages of 3.0.0

| Stage | Content | State |
| --- | --- | --- |
| 1 | Shared base, network checks, internet loss, font and icons (A01 to A14) | Done |
| 2 | Layout, scrolling, graphics (B01 to B07) | Done |
| 3 | Domain lists and resolvers (C01 to C06) | Done |
| 4 | My router (D01 to D18) | Done, tried against a made-up router. The owner tries it on the real one |
| 5 | RPM, tar.gz, build checks | Done |
| 6 | Checks and documents | Done |
| 7 | The owner approved the resolver list (C07) and tried the first packages. His points (F01 to F07) are in | Done |
| 8 | Release | Done, 1 January 2027 |

## The released build

GitHub run [52988599902](https://github.com/kapoyhimousername/resolvent-win/actions/runs/52988599902) of 31 December 2026, commit `9799381`. Every job passed: tests on both systems, the installer over 2.1.0, real tests in the window with the mouse of the system on Windows, Fedora 44, Fedora 45 and Ubuntu 22.04, the second calculation of their results, the layout at 8 sizes on Windows, and the removal. Later commits up to the release change documents only.

## What to do next

Nothing is open for 3.0.0. Wishes for later versions are at the end of [requirements-tracker.md](requirements-tracker.md).

## What nobody could check yet

| What | Why | Who can |
| --- | --- | --- |
| The IPv6 addresses of the resolvers | GitHub's computers have no IPv6. The addresses come from the providers, and their networks were compared | The owner, on a line with IPv6 |
| My router with the real router | The router is in the owner's home | The owner |
| GNOME with a real screen: dock, notification, keyring, light and dark | The build uses Weston and Xvfb without GNOME | The owner, on the ThinkBook |
| The speed on real PCs, and the blur with a real graphics card | Build computers draw in software | The owner |

## Rules for this work

- Every request is in [requirements-tracker.md](requirements-tracker.md). Change its status in the same commit as the code.
- The PIN, passwords and the certificate never enter the repository, a commit message or a test.
- The owner tests on Fedora Workstation 44 (GNOME, Wayland) and on two Windows 11 PCs.
