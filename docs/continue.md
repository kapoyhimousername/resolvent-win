# Where the work stands

For whoever continues, a person or a language model. Read [AGENTS.md](../AGENTS.md) first, then this page. [files.md](files.md) explains every file.

**Now:** version 3.0.0 is built on branch `dev`. The last release is 2.1.0 on `main`.

## Stages of 3.0.0

| Stage | Content | State |
| --- | --- | --- |
| 1 | Shared base, network checks, internet loss, font and icons (A01 to A14) | Done |
| 2 | Layout, scrolling, graphics (B01 to B07) | Done |
| 3 | Domain lists and resolvers (C01 to C06) | Done |
| 4 | My router (D01 to D18) | Done, tried against a made-up router. The owner tries it on the real one |
| 5 | RPM, tar.gz, build checks | Done |
| 6 | Checks and documents | Done |
| 7 | The owner approves the resolver list (C07) and tries the packages | Waiting for the owner |
| 8 | Release | Open |

## The build to try

GitHub run [52935643701](https://github.com/kapoyhimousername/resolvent-win/actions/runs/52935643701) of 31 December 2026, commit `8d8ba06`. Every job passed: tests on both systems, the installer over 2.1.0, real tests in the window on Windows, Fedora 44, Fedora 45 and Ubuntu 22.04, the layout at 8 sizes on Windows, and the removal. Later commits up to the release change documents only, unless the owner changes the resolver list or finds a fault. In that case a new build replaces this one.

## What to do next

1. Wait for the owner's answer about the resolver list. He approves `resolvers.toml` as it is or sends a changed version. A changed version is final. Update [resolver-sources.md](resolver-sources.md) with it.
2. Fix what he finds with [checking-a-build.md](checking-a-build.md).
3. Set the date in `CHANGELOG.md`, and fill in the build in [releasing.md](releasing.md).
4. He merges `dev` into `main` and makes the tag and the release. A language model cannot push tags to this repository.
5. After the release, note the hashes of the files in the tracker, as for 2.1.0.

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
