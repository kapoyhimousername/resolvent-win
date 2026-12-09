# Planned for future releases

Things Vince asked to keep for a later release of Resolvent. None of them is in 2.0.0. Each entry says what was asked, what 2.0.0 does today, and what has to be settled before the work starts.

## 1. Testing on the Converge and Flint 2 network

**Asked for:** Resolvent for Windows should also test the Converge and Flint 2 network in a later release.

**In 2.0.0:** that network is recognized by the Flint 2's hardware (MAC) address, or by its address together with Converge as the provider, and testing is turned off there (requirement R01 and R33). Resolvent 1.2.0 on Linux tests it with its own `converge-flint2` profile.

**What testing it properly needs (from Resolvent 1.2.0):**

- Port 53 to public resolvers is redirected to AdGuard Home on that network, so public plain DNS cannot be measured there. The router's own tiers (AdGuard Home on port 53, SmartDNS on port 5335) are tested as references instead.
- DoT, DoQ and DoH3 are blocked there by design and must be reported as "blocked by this network", never as resolver failures.
- Router guards: no test while the WAN outage flag is set, within 10 minutes of a router boot, or across the 18:01 and 23:01 SQM switches and the 05:05 reboot on the 1st and 15th.
- Watching AdGuard Home, SmartDNS and dnsmasq for restarts during a test, which needs the router password over SSH.
- Reading AdGuard Home's query log for its own timings, which needs the AdGuard Home password.
- The SmartDNS race judging and the decision across tests.

**To settle first:** where the router and AdGuard Home passwords are kept on Windows (Windows Credential Manager is the usual place), and that no password is sent before the router's SSH host key is confirmed. The PLDT Deco uses the same 192.168.254.1 address, so a password sent without that check would go to the Deco.

## 2. One installer for Windows and Linux

**Asked for:** one installer that includes both the Windows and the Linux version, where the user chooses which to install. The manual in the repository describes it.

When the user chooses Linux, the installer offers two choices:

1. **"Enter the OpenWrt password"** (deliberately cryptic). The installer tries `ssh root@192.168.254.1` with the password typed.
   - Password correct: it installs the Linux version that is on the ThinkBook now, with the Flint 2 and OpenWrt handling and the password integration (Resolvent 1.2.0's `converge-flint2` mode).
   - Password wrong: it installs the Linux version without the Flint 2 and OpenWrt handling.
2. **"I don't know what that means":** it installs the Linux version without the Flint 2 and OpenWrt handling.

**What has to be settled before the work starts:**

- **One file cannot run on both systems.** A Windows installer (.exe) does not run on Linux, and a Linux script does not run on Windows. The usual answers are one download that holds both, with a small starter for each system, or a website or release page with one download per system. The choice above (password or "I don't know") then belongs to the Linux starter, because it runs on the ThinkBook.
- **The password check must not leak the password.** The PLDT Deco also answers at 192.168.254.1. The installer must check the router's SSH host key against a known key before it sends the password (Resolvent 1.2.0 already works this way). Otherwise, on the Deco network, the Flint 2's root password would be sent to the Deco.
- **The password itself is never stored in the installer or the repository.** The installer only uses it once, to decide which version to install. Where Resolvent keeps it afterwards is the same question as in section 1.
- **The repository is public.** The Flint 2 version's code shows details of the home network (addresses, ports, the router's design). A choice to make: keep that version in a private repository or a private release, or accept that it is public. The password prompt hides the option in the installer, not in the published code.

## 3. Taskbar icon on the first start from the installer

- **What was asked (10 December 2026):** when Resolvent is started from the installer's last page ("Start Resolvent"), its taskbar button shows a blank, generic icon. Every later start, from the Start menu, the desktop or the exe, shows the Resolvent icon. Left for a later release, because only that first start is affected.
- **What 2.0.0 does:** the process sets its AppUserModelID before the first window, the Start menu and desktop shortcuts carry the same ID, and the window itself carries the ID, the relaunch icon (the exe's first icon) and the relaunch name (`winshell.set_window_identity`, checked by the Windows UI test). The blank icon still appears on that first start, so the window's own values are not what Windows reads at that moment.
- **What is needed:** find what the taskbar reads for a process started by the installer. Ideas to test, none verified yet:
  - Start Resolvent through its new Start menu shortcut instead of the exe (Inno Setup `[Run]` with the shortcut and the `shellexec` flag), so Windows links the window to the shortcut it just created.
  - Tell the shell about the new shortcut before starting the app (`SHChangeNotify`, or Inno Setup's `ChangesAssociations`).
  - Check whether the installer's process (and the access token it passes on) changes how the taskbar finds the icon, for example by starting the app with Inno Setup's `runasoriginaluser` flag.
- **To settle first:** a way to reproduce it on a Windows runner, so a fix can be checked without a manual install.

## How this file is kept

When a later request is moved here, it gets its own numbered section with the same four parts: what was asked, what the current release does, what is needed, and what has to be settled first. When a release delivers an entry, the entry moves to that release's notes in `docs/MANUAL.md`.
