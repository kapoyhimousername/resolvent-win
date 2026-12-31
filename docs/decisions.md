# Decisions

What was decided, when, and why. A decision stays until a newer row replaces it. The requirement IDs belong to `docs/requirements-tracker.md`.

## Version 3.0.0

| Date | Decision | Reason |
| --- | --- | --- |
| 31 Dec 2026 | One release, 3.0.0, with Linux and the router section | Layout and Linux work change the same files |
| 31 Dec 2026 | One package per system. No single file for both | A Windows program does not run on Linux, and a script for Linux does not run on Windows |
| 31 Dec 2026 | Lists stay built in. Nothing is downloaded | The November 2026 Chrome ranking for the Philippines was read for comparison. 128 of its 873 top domains end in `.ph`, and much of the local part is gambling and adult sites on names that change. Of 111 sites that are in the top 1,000 of at least 4 of 5 neighboring countries, 97 are in the Philippine top 1,000 too |
| 31 Dec 2026 | Every built-in domain list is on, except `legacy` | The owner's choice. `legacy` holds the top sites of 2008. Only 4 of 40 are in the Philippine top 1,000, and it would make up about 15% of the score for common domains |
| 31 Dec 2026 | The network lock is removed | It also stopped other Converge customers whose router uses 192.168.254.1. A check for redirected DNS works on every network |
| 31 Dec 2026 | The router section is recognized by the router's SSH host key alone | The Deco network uses the same address. A hardware address can be copied, a private key cannot |
| 31 Dec 2026 | A PIN before the router setup, stored as a salted scrypt hash | The PIN keeps the section out of sight. It is no protection: 1,000,000 combinations can be tried in days. The router's key and password protect the router |
| 31 Dec 2026 | The section closes with the app, and its settings and passwords stay | The owner's choice. The PIN is asked once per start |
| 31 Dec 2026 | `asyncssh` for the router connection | OpenSSH for Windows cannot share a connection (ControlMaster), and a new login for every poll would need the password each time. `asyncssh` runs the same on both systems and checks the host key before the login |
| 31 Dec 2026 | The app reads upstreams, ports and schedule from the router | A copy in a settings file goes out of date. On 31 December the router had 7 upstreams, and every note still said 6 |
| 31 Dec 2026 | A lookups only in the router test | The router answers AAAA (`force_aaaa_soa`, `aaaa_disabled`) and HTTPS (a rewrite rule) by itself. They never reach an upstream |
| 31 Dec 2026 | AdGuard Home's filtering stays on during a test | The test measures what the devices get. DoH tests and port 5335 do not pass the filter anyway |
| 31 Dec 2026 | An internet loss pauses a test for up to 4 hours | The modem is switched off every day at 4:30 and may stay off until about 8:00 |
| 31 Dec 2026 | Google Sans Flex and Google Sans Code | Same family as Molt, free license (OFL), one file for all weights and sizes |
| 31 Dec 2026 | License GPL-3.0 | The owner's choice, and the same as Molt, so both can share code |
| 31 Dec 2026 | The Fedora package uses Fedora's own Qt and libraries and carries only dnspython | One small package works on every Fedora release. Fedora 44 has dnspython 2.8.0, and the owner wants the newest |
| 31 Dec 2026 | The menu entry on Linux is named `io.github.kapoyhimousername.Resolvent` and starts `/usr/bin/resolvent` | Version 1.2.0 put `resolvent.desktop` and `resolvent` into the home folder. Both would win over files of the same name in the system |
| 31 Dec 2026 | Settings on Linux lie in `~/.config/resolvent-app` | `~/.config/resolvent` belongs to 1.2.0, whose files have another form |
| 31 Dec 2026 | A redirect of known servers is found by comparing 4 providers with each other | Fixed forms of their names were wrong at the first real try (`docs/METHOD.md`) |
| 31 Dec 2026 | `METHOD` is 3, and tests of 2.1.0 no longer count | The lists that are on grew from 167 to 262 names, and a score over other names is another score |
| 31 Dec 2026 | The owner approved the list of 36 resolvers. Quad9 (no filter, ECS) and Gcore are on from the start, so 14 are | His choice. With them, a Quick test still takes about 3 minutes, a Standard one 9 and a Thorough one 18 |
| 31 Dec 2026 | A resolver that becomes a default is added to a saved selection, and one that the person took out stays out | Otherwise nobody with an earlier version would get the new defaults |
| 31 Dec 2026 | Checks press buttons with the mouse, at the place where they are drawn | The first check of the hidden section called the code behind the version number. It passed, and the owner pressed the number 10 times without any effect |
| 31 Dec 2026 | About and `--version` name the build | A test build and the release have the same version number |
| 31 Dec 2026 | The results are calculated a second time by code that shares nothing with the app (`tests/recount.py`), on every build and on both systems | A mistake in the calculation gives no error message. It only gives another number |
| 31 Dec 2026 | OneDNS stays out | 5 of its 6 protocols did not answer from abroad |
| 31 Dec 2026 | PDF reports wait | Not important for this release |
| 31 Dec 2026 | Privacy is no reason to leave facts out of the documents | The owner makes the repository private later. The PIN, passwords, the certificate and its password still never enter it |

## Earlier versions

The decisions of 2.0.0 and 2.1.0 stand beside their requirements in `docs/requirements-tracker.md`. The reasons behind the measurement are in `docs/METHOD.md`, and those behind the look in `docs/DESIGN.md`.
