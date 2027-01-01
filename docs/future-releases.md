# Planned for future releases

Things Vince asked to keep for a later release of Resolvent, and faults found after the release. None of them is in 3.0.0. Each entry says what was asked, what the current release does, and what has to be settled before the work starts.

## 1. Saving a report as a PDF

**Asked for (23 December 2026):** a PDF copy of `report.html`, A4 landscape.

**In 3.0.0:** the report has a print style (A4 landscape, every details section open, no floating bar). The browser's **Print > Save as PDF** makes the file. A Thorough test with 85 servers prints about 80 pages.

**What it needs:** a page layout of its own with one idea per page and a choice of how much to include, and a way to make the file without a browser. Qt can do this with QtWebEngine, which adds about 150 MB to the installer. Starting Microsoft Edge without a window (`msedge --headless --print-to-pdf`) needs nothing extra and has to be tested on the user's PCs.

**To settle first:** how much of a long test belongs in the PDF.

## 2. Public launch

**Asked for (23 December 2026):** a blueprint of what has to change before Resolvent is promoted to anyone, anywhere. Today it is shared with friends and family in the Philippines, and nothing here is needed for them. The owner agreed with every change below and placed them in a much later version.

**In 3.0.0:** the app works for the owner's home and for the Philippines. The table lists what does not fit other people.

| What | Where | Effect on others |
| --- | --- | --- |
| About half of the 262 domains in the built-in tests are for the Philippines or Asia. So are the zone `gov.ph` and 2 of the 18 test websites | `defaults/domains.toml` (`ph-local`, `ph-services`, `ph-popular`, `asia-popular`, `gambling`, `app-backends`, `cdn`), `defaults/targets.toml` | The score measures websites they do not use |
| The lists `adult-misc` (11 domains) and `gambling` (10) are on in the built-in tests | `defaults/domains.toml` | A test at work or school looks up such websites without a notice |
| The hidden section My router is made for the owner's router | `src/resolvent/router` | None. It stays closed without the PIN |
| The device list has the TP-Link Deco XE75 Pro and the ASUS ZenWiFi BT8 | `defaults/resolvent.toml` | Recommendations for devices they do not own |
| Examples and help texts name PLDT, Globe, Converge and the Philippines | `ResolverEditor.qml`, `NamesSection.qml`, `docs/MANUAL.md` | Low. The examples look foreign |
| DNS servers and provider families of Philippine internet providers are built in | `defaults/resolvers.toml`, `providers.py` | None. The servers are off by default, and other providers are named from the public registry |
| Router addresses and network details of the owner's home are in the tests and documents | `tests/test_windows_detection.py`, `docs/router-test.md`, `docs/checking-a-build.md`, `docs/requirements-tracker.md` | None for others. This concerns the owner's privacy |

These parts already work anywhere: network names (built from Windows' network name and the provider, or typed by the user), provider detection, and peak hours (7 to 11 PM on the PC's own clock, editable for each network).

### Step 1: Change the app

1. **Make the domain lists regional.** A worldwide list is the default. Regional lists are options, and the current Philippine lists become the first one. The app can suggest the region from the country that the registry gives for the provider. The user confirms it. The test websites and zones need the same split.
2. **Turn `adult-misc` and `gambling` off by default**, with its description in Settings.
3. **Use general devices:** "Router (unencrypted DNS only)" and "Router with DoT or DoH" beside Windows, Android and iPhone. A user adds real models in Settings > Devices. The owner's saved devices stay on his PCs.
4. **Use neutral examples** in the window and the manual.

New default domains can make new tests incomparable with older ones. Decide with `docs/METHOD.md` whether `METHOD` in `plan.py` has to go up. Existing settings and tests have to survive the update, so the current Philippine setup needs a migration that keeps it for people who already use it.

### Step 2: Clean the documents and tests

1. Replace real router addresses, network names and PC names with made-up ones in the tests and the build checklist.
2. Move the owner's home details out of `docs/requirements-tracker.md`, `docs/router-test.md` and `docs/checking-a-build.md`.
3. The owner's name, email, city and Discord name stay. He confirmed on 23 December 2026 that they may be public.

### Step 3: Remove the home details from the history

The owner agreed to a full removal at that time. Old commits, the installers so far, and every release before the launch contain them. Copies that people already downloaded cannot be recalled. Two ways:

| Way | Steps | Result |
| --- | --- | --- |
| A new repository (suggested) | Make this repository private. Create a new public one from the cleaned files, with one first commit | Nothing old is reachable. Stars, links, build runs and pull requests start again |
| Rewrite this one | Run `git filter-repo` with a replacement list, force-push all branches and tags, and delete the old releases and build runs. Ask GitHub Support to remove cached views and the references of pull requests | The address stays. Support removes only data it considers sensitive, so old commits may stay reachable by their number |

Make a full private backup first. Links to old commits in `CHANGELOG.md`, the tracker and `docs/releasing.md` stop working in both cases.

### Step 4: Prepare the launch

1. Test on networks and providers outside the Philippines, with at least a few people in other countries.
2. Decide what a stranger sees first: the README with pictures of the window and the report, and a short privacy text that lists every server the app contacts (from the manual).
3. Set up a place for questions and faults (GitHub Issues with a form), and a way to report security problems.
4. Decide about the self-signed certificate. Windows warns strangers about an unknown publisher. A certificate from a public authority or a signing service costs money and needs an identity check. Look up the current offers then.
5. Publish the first public version through `docs/releasing.md`.

**To settle first:** the region lists for the first launch, and which way to clean the history.

## 3. Lists from the internet

**Asked for (10 December 2026):** lists of domains and resolvers from the internet instead of only built-in ones.

**In 3.0.0:** decided against, on 31 December 2026 (`docs/decisions.md`). The lists stay built in and grew by hand. The entry stays here so that nobody plans it again without the reasons.

## 4. A longer protected time for the modem's power cut

**Asked for (1 January 2027):** the time that **My router** keeps free for the daily power cut of the modem has to end at 4:45. The owner placed the change in a later release.

**In 3.0.0:** the time is 4:28 to 4:40 (`DEFAULT_MODEM` in `src/resolvent/router/section.py`). The smart plug has two entries: off at 4:30, and off again at 4:40 with power back at 4:41, in case the first entry is late. The router's log of 27 to 31 December 2026 shows the internet back at about 4:42 on each of the five days. The second cut starts when the protected time ends. A test at that moment runs into an outage, which the guard then waits out. The owner can already type 4:45 under **To** on the My router page.

**What it needs:**

1. Set `DEFAULT_MODEM` to 4:28 and 4:45.
2. Change the time that a PC already saved. `set_up` writes the default into the setup, so a new default does not reach a PC that is set up. Replace a saved 4:28 to 4:40 by the new time once. Leave every other saved time as it is.
3. Change the same times in `tests/test_router.py`, `src/resolvent/gui/sampledata.py` and `docs/router-test.md`. Add a test for the saved time.

**To settle first:** nothing. If the plug's schedule changes before that release, take the times from the new schedule.

## 5. An upstream of the router that Resolvent takes for another company

**Found (1 January 2027):** in a check of 3.0.0 against the router's settings of that day. All seven upstreams, the ports and the schedule were read correctly. One company was not recognized.

**In 3.0.0:** SmartDNS uses OpenDNS Sandbox as `sandbox.opendns.com` at 208.67.220.2. The built-in list has its DoH server under `doh.sandbox.opendns.com`. `overlay.apply` compares host name and path, finds no entry, and adds one with the host name as its operator. The test then has two OpenDNS Sandbox servers over DoH, one of "Cisco" and one of "sandbox.opendns.com". The rule of one server per company does not see that they belong together. In a simulation with made-up lookup times, the result named OpenDNS Sandbox as the best server to add although the router already uses it. A swap can name it for the same reason. Measured times are not affected, and nothing changes the router. Until the fix, turn off "OpenDNS Sandbox (unfiltered)" in the resolver list of My router and leave the router's own "OpenDNS_Sandbox" on.

**What it needs:**

1. In `src/resolvent/router/overlay.py`, look for the address of an upstream in every endpoint of the list when host name and path do not match. Take the operator from the entry that has it.
2. Add a test to `tests/test_router.py`: the upstream at 208.67.220.2 gets the operator "Cisco".

**To settle first:** nothing.

## 6. Ties with the fastest server when many are tested

**Found (2 January 2027):** in the research on other tools (`docs/research-dns-tools.md`). Simulations with the app's own code showed it.

**In 3.0.0:** each server is compared with the fastest one alone. In simulations with 14 and 28 equal servers, 15% to 45% of them were called slower than the fastest in one test. With 2 servers it was about 3%. Scores are right. The list of ties is too short, and Decide can leave out a good server.

**What it needs:**

1. In `src/resolvent/scoring.py`, one joint range for all comparisons with the fastest, from the same draws. A count of 0 resent or failed lookups gets the uncertainty that its number of lookups allows.
2. The same check for the swaps in `src/resolvent/race.py`, which picks the best of many options.
3. A test with many equal servers, the new numbers in `docs/METHOD.md`, and the same rule in `tests/recount.py`.

**To settle first:** a comparison of the old and the new rule on real tests, as in 2.1.0.

## 7. Ideas from other tools

**Asked for (2 January 2027):** improvements and features for the next release, from DNS Benchmark v2 and other tools, without forcing any.

**In 3.0.0:** `docs/research-dns-tools.md` compares them point by point.

**What it needs:** the owner's choice from the proposal at the end of that document.

**To settle first:** the questions in the same document.

## How this file is kept

When a later request is moved here, it gets its own numbered section with the same four parts: what was asked, what the current release does, what is needed, and what has to be settled first. When a release delivers an entry, the entry moves to `CHANGELOG.md` and to that release's notes in `docs/MANUAL.md`.
