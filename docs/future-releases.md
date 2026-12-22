# Planned for future releases

Things Vince asked to keep for a later release of Resolvent. None of them is in 2.1.0. Each entry says what was asked, what the current release does, and what has to be settled before the work starts.

## 1. Testing on the Converge and Flint 2 network

**Asked for:** Resolvent for Windows should also test the Converge and Flint 2 network in a later release.

**In 2.1.0:** that network is recognized by the Flint 2's hardware (MAC) address, or by its address together with Converge as the provider, and testing is turned off there (requirement R01 and R33). Resolvent 1.2.0 on Linux tests it with its own `converge-flint2` profile.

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
- **The repository is public.** The Flint 2 version's code shows details of the home network (addresses, ports, the router's design). A choice to make: keep that version in a private repository or a private release, or accept that it is public. The password prompt hides the option in the installer. The published code still shows it.

## 3. Domain and resolver lists from the internet

**Asked for (10 December 2026):** Resolvent could load lists of domains (the most visited websites, for example) and lists of public resolvers from the internet instead of only its built-in lists.

**In 2.1.0:** the lists are built in and can be edited in Settings > Domains and Settings > Resolvers. Nothing is downloaded.

**What it needs:**

- Sources with a licence that allows this use and a format that stays stable. Candidates to check: the Tranco list for domains, and the public resolver lists of the dnscrypt-proxy project and AdGuard.
- A fixed copy per test. A list that changes between tests makes them impossible to compare, so each test has to save the version it used, and a recommendation may only add up tests with the same list.
- A check of what is downloaded: size, valid names, and no execution of anything in it.
- A clear switch, off by default. Resolvent makes no request of its own today, and the manual's privacy section says so.

**To settle first:** whether a world list helps at all. The built-in lists were chosen for the websites, apps and games of this household and the Philippines. A list of the most visited websites in the world describes other people's lookups.

## 4. Saving a report as a PDF

**Asked for (23 December 2026):** a PDF copy of `report.html`, A4 landscape.

**In 2.1.0:** the report has a print style (A4 landscape, every details section open, no floating bar). The browser's **Print > Save as PDF** makes the file. A Thorough test with 85 servers prints about 80 pages.

**What it needs:** a page layout of its own with one idea per page and a choice of how much to include, and a way to make the file without a browser. Qt can do this with QtWebEngine, which adds about 150 MB to the installer. Starting Microsoft Edge without a window (`msedge --headless --print-to-pdf`) needs nothing extra and has to be tested on the user's PCs.

**To settle first:** how much of a long test belongs in the PDF.

## 5. Taskbar icon on the first start from the installer (delivered in 2.1.0, waiting for confirmation)

**Asked for (10 December 2026):** when Resolvent is started from the installer's last page, its taskbar button sometimes shows a blank icon. Every later start shows the Resolvent icon.

**What was found:** 2.0.0 named the icon as `Resolvent.exe,0`. Microsoft's format for an icon inside an exe is `,-<resource number>`. Test installers with the old value, the correct value and no value all showed the correct icon, on the PC where the fault had appeared and on Windows Server 2025 and Windows 11 in GitHub's runners. About 120 installs of the real 2.0.0 on Windows Server 2025 did not show the fault either. It therefore depends on timing.

**In 2.1.0:** the icon has the correct address, and the window sends its icon to the taskbar again 1.5, 5 and 15 seconds after it opens (`winshell.refresh_window_icon`). This entry goes away when several installs on the user's PCs have shown the correct icon.

## How this file is kept

When a later request is moved here, it gets its own numbered section with the same four parts: what was asked, what the current release does, what is needed, and what has to be settled first. When a release delivers an entry, the entry moves to that release's notes in `docs/MANUAL.md`.
