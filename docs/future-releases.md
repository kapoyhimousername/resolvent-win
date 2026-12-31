# Planned for future releases

Things Vince asked to keep for a later release of Resolvent. None of them is in 2.1.0. Each entry says what was asked, what the current release does, and what has to be settled before the work starts.

> Sections 1 to 3 are settled by version 3.0.0 (`docs/requirements-tracker.md`). They leave this file with the release.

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

- Sources with a license that allows this use and a format that stays stable. Candidates to check: the Tranco list for domains, and the public resolver lists of the dnscrypt-proxy project and AdGuard.
- A fixed copy per test. A list that changes between tests makes them impossible to compare, so each test has to save the version it used, and a recommendation may only add up tests with the same list.
- A check of what is downloaded: size, valid names, and no execution of anything in it.
- A clear switch, off by default. Resolvent makes no request of its own today, and the manual's privacy section says so.

**To settle first:** whether a world list helps at all. The built-in lists were chosen for the websites, apps and games of this household and the Philippines. A list of the most visited websites in the world describes other people's lookups.

## 4. Saving a report as a PDF

**Asked for (23 December 2026):** a PDF copy of `report.html`, A4 landscape.

**In 2.1.0:** the report has a print style (A4 landscape, every details section open, no floating bar). The browser's **Print > Save as PDF** makes the file. A Thorough test with 85 servers prints about 80 pages.

**What it needs:** a page layout of its own with one idea per page and a choice of how much to include, and a way to make the file without a browser. Qt can do this with QtWebEngine, which adds about 150 MB to the installer. Starting Microsoft Edge without a window (`msedge --headless --print-to-pdf`) needs nothing extra and has to be tested on the user's PCs.

**To settle first:** how much of a long test belongs in the PDF.

## 5. Public launch

**Asked for (23 December 2026):** a blueprint of what has to change before Resolvent is promoted to anyone, anywhere. Today it is shared with friends and family in the Philippines, and nothing here is needed for them. The owner agreed with every change below and placed them in a much later version.

**In 2.1.0:** the app works for the owner's home and for the Philippines. The table lists what does not fit other people.

| What | Where | Effect on others |
| --- | --- | --- |
| The network lock names the owner's Converge and Flint 2 network. It also applies to any Converge customer whose router uses 192.168.254.1 | `networks.py` (`lock_state` and its messages) | They cannot test, and the message describes a network that is not theirs |
| 54 of the 167 domains in the built-in tests are for the Philippines or Southeast Asia. So are the zone `gov.ph` and 2 of the 18 test websites | `defaults/domains.toml` (`ph-local`, `app-backends`, `cdn`), `defaults/targets.toml` | The score measures websites they do not use |
| The list `adult-misc` (11 domains) is on in the built-in tests | `defaults/domains.toml` | A test at work or school looks up adult and torrent websites without a notice |
| The device list has the TP-Link Deco XE75 Pro and the ASUS ZenWiFi BT8 | `defaults/resolvent.toml` | Recommendations for devices they do not own |
| Examples and help texts name PLDT, Globe, Converge and the Philippines | `ResolverEditor.qml`, `NamesSection.qml`, `docs/MANUAL.md` | Low. The examples look foreign |
| DNS servers and provider families of Philippine internet providers are built in | `defaults/resolvers.toml`, `providers.py` | None. The servers are off by default, and other providers are named from the public registry |
| Router addresses and network details of the owner's home are in the code, tests and documents | `networks.py`, `tests/test_windows_detection.py`, `docs/checking-a-build.md`, `docs/requirements-tracker.md`, section 1 of this file | None for others. This concerns the owner's privacy |
| The repository has no license file | | Others have no clear permission to reuse or change the code |

These parts already work anywhere: network names (built from Windows' network name and the provider, or typed by the user), provider detection, and peak hours (7 to 11 PM on the PC's own clock, editable for each network).

### Step 1: Change the app

1. **Replace the lock with a check for intercepted DNS.** Before a test, the app sends an unencrypted lookup to an address that runs no DNS server. An answer means that the network redirects port 53. Unencrypted results (UDP and TCP) are then marked as not measurable on this network, and encrypted DNS is still tested. The lock, its messages and the router address are removed. This replaces the lock of section 1 for every network. The rest of section 1 (router guards, the router's own DNS tiers) stays a separate project.
2. **Make the domain lists regional.** A worldwide list is the default. Regional lists are options, and the current Philippine lists become the first one. The app can suggest the region from the country that the registry gives for the provider. The user confirms it. The test websites and zones need the same split.
3. **Turn `adult-misc` off by default**, with its description in Settings.
4. **Use general devices:** "Router (unencrypted DNS only)" and "Router with DoT or DoH" beside Windows, Android and iPhone. A user adds real models in Settings > Devices. The owner's saved devices stay on his PCs.
5. **Use neutral examples** in the window and the manual.

New default domains can make new tests incomparable with older ones. Decide with `docs/METHOD.md` whether `METHOD` in `plan.py` has to go up. Existing settings and tests have to survive the update, so the current Philippine setup needs a migration that keeps it for people who already use it.

### Step 2: Choose a license

Nothing is chosen yet. The options:

| Option | What others may do |
| --- | --- |
| MIT | Use, change and sell the code, also inside closed products. They keep the copyright notice |
| GPL-3.0 | Use and change it. Whoever distributes a changed version has to publish its source under the same license |
| All rights reserved | Use the app under terms the owner writes. The code can be read on GitHub and not reused |

Check before the choice, if needed with someone who knows software licenses:

- PySide6 and Qt are LGPL-3.0 (or GPL). The installer has to carry their license texts and keep the conditions for replacing the library.
- certifi is MPL-2.0. The other Python packages are MIT, BSD, ISC, PSF or Apache-2.0. The report's fonts are under the SIL Open Font License, and their texts are in `reportkit/fonts`.
- The app needs a page or file with all these notices, whichever license it gets.

### Step 3: Clean the documents and tests

1. Replace real router addresses, network names and PC names with made-up ones in the tests and the build checklist.
2. Move the owner's home details out of `docs/requirements-tracker.md`, `docs/checking-a-build.md` and section 1 of this file.
3. The owner's name, email, city and Discord name stay. He confirmed on 23 December 2026 that they may be public.

### Step 4: Remove the home details from the history

The owner agreed to a full removal at that time. Old commits, the installers of 2.0.0 and 2.1.0, and every release before the launch contain them. Copies that people already downloaded cannot be recalled. Two ways:

| Way | Steps | Result |
| --- | --- | --- |
| A new repository (suggested) | Make this repository private. Create a new public one from the cleaned files, with one first commit | Nothing old is reachable. Stars, links, build runs and pull requests start again |
| Rewrite this one | Run `git filter-repo` with a replacement list, force-push all branches and tags, and delete the old releases and build runs. Ask GitHub Support to remove cached views and the references of pull requests | The address stays. Support removes only data it considers sensitive, so old commits may stay reachable by their number |

Make a full private backup first. Links to old commits in `CHANGELOG.md`, the tracker and `docs/releasing.md` stop working in both cases.

### Step 5: Prepare the launch

1. Test on networks and providers outside the Philippines, with at least a few people in other countries.
2. Decide what a stranger sees first: the README with pictures of the window and the report, and a short privacy text that lists every server the app contacts (from the manual).
3. Set up a place for questions and faults (GitHub Issues with a form), and a way to report security problems.
4. Decide about the self-signed certificate. Windows warns strangers about an unknown publisher. A certificate from a public authority or a signing service costs money and needs an identity check. Look up the current offers then.
5. Publish the first public version through `docs/releasing.md`.

**To settle first:** the license, the region lists for the first launch, and which way to clean the history.

## How this file is kept

When a later request is moved here, it gets its own numbered section with the same four parts: what was asked, what the current release does, what is needed, and what has to be settled first. When a release delivers an entry, the entry moves to `CHANGELOG.md` and to that release's notes in `docs/MANUAL.md`.
