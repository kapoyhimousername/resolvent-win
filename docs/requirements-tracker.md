# Requirements tracker

This file lists every requirement Vince Retutal set for Resolvent 2.0.0 in the planning conversation of 6 December 2026, together with the stage that delivers it and its status. The build plan is the full specification: [Resolvent 2.0.0 for Windows: Build Plan](https://claude.ai/artifact/AMRwHqyswq3MzGqDUfqYe9). The approved screen designs are in the [GUI mockup](https://claude.ai/artifact/Uo6kEnUTJ7EkU89xudftPu).

Every stage ends by checking this file line by line. A requirement is marked Done only when a test, the Windows mock build, or the user's first-run checklist shows it working.

Status values: Planned, In progress, Done.

Last checked: 6 December 2026, during Stage 1. The engine's share of each "In progress" item is built and tested, and the notes at the end say what remains. The window's share comes in Stage 2.

## Scope and platform

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R01 | Windows 11 (64-bit) only. Tests every network except the Converge and Flint 2 network | 1, 2 | Planned |
| R02 | Remove the converge-flint2 profile, SSH, AdGuard Home, and all router management code | 1 | Done |
| R03 | Support plain DNS over UDP and TCP, DoT, DoH, DoH3, and DoQ | 1 | Done |
| R04 | Offer IPv4 only, IPv6 only, or both | 1, 2 | In progress |
| R05 | Methodology that reflects real-world performance (see R40 to R46) | 1 | In progress |
| R06 | Compare any runs the user picks | 2 | Built, waiting for your check |
| R07 | Import the 13 Linux runs from Resolvent 1.2.0 read-only, under their own network | 1, 2 | In progress |
| R08 | A complete user manual | 2 | In progress |
| R09 | Works when the user changes Windows DNS settings (manual IPs, DoH, DoT). The router's DNS comes from DHCP, not from the PC's own setting | 1 | Built, waiting for your check |

## Look and feel

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R10 | Modern, sleek glass look (Mica) that matches the approved mockup and does not look like a generic template | 2 | Planned |
| R11 | Follows the Windows light or dark setting, with an override in Settings | 2 | Built, waiting for your check |
| R12 | Visual presentation (diagrams, tiles, gauges, range bars) instead of plain text, while keeping full detail | 2 | Built, waiting for your check |
| R13 | Tooltips on every control and a "?" teaching tip on every card | 2 | Built, waiting for your check |
| R14 | Buttons that open the matching Windows settings: power, sleep, Windows Update, Wi-Fi, adapter DNS, VPN, Windows Security, Task Manager | 2 | Built, waiting for your check |
| R15 | All text follows the writing style rules in the plan (complete sentences, no LLM patterns) | 1, 2 | Built, waiting for your check |
| R16 | No text overflow at any size. Automated layout checks at 100% to 200% scaling and many window widths (the mockup's DoH3 chip fault) | 2 | Built, waiting for your check |
| R17 | Presentable in every Snap Layout zone and at any size the user drags to. Minimum 480 x 400 (approved 7 December 2026, was 640 x 560), collapsing sidebar, remembered position | 2 | Built, waiting for your check |
| R18 | Better than the old Ultimate DNS Bench, UDB Enterprise Architect, and Resolvent 1.2.0 combined, with every flaw found in the review fixed | 1, 2 | Built, waiting for your check |

## Identity, icon, and brand

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R20 | The taskbar icon shows correctly everywhere, in every state, without restarting Explorer or clearing icon caches | 0, 2 | In progress |
| R21 | Fixed taskbar ID `VinceRetutal.Resolvent`, set before any window exists | 0 | Done |
| R22 | Window icon compiled into the app as PNG resources | 0 | Done |
| R23 | Author details in the exe's version resource | 0 | Done |
| R24 | Names follow Microsoft guidance: title bar `Resolvent` or `<report> - Resolvent`, no version in the title, one Start shortcut, FileDescription `Resolvent` | 0, 2 | Built, waiting for your check |
| R25 | "by Vince Retutal" only in the sidebar footer, the About page, and exported report footers | 2 | Built, waiting for your check |
| R26 | Version visible in the sidebar footer, the About page, and Installed apps | 2 | Built, waiting for your check |
| R27 | The minimal `Resolvent.ico` for the exe, installer, shortcuts, and taskbar. The complete .ico is not used | 0 | Done |
| R28 | Brand images used appropriately: minimal PNG in the app, complete PNG on the opening screen and installer, JPEGs where an opaque background is needed | 2 | Built, waiting for your check |
| R29 | About banner: the complete JPEG cropped around the tile and plate, corners rounded at 21.8% of its width to match the icon | 0, 2 | In progress |
| R30 | About page shows "Made by Vince Andrei B. Retutal", email, Facebook, and Discord `_vret` | 2 | In progress |

## Network detection and safety

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R31 | Detect the network at startup behind a blurred loading panel. No hard-coded network profile | 1, 2 | In progress |
| R32 | Detect network changes while the app is open through Windows change notices, without polling | 1, 2 | In progress |
| R33 | Saved networks with user-chosen names. The Converge and Flint 2 network is shown with testing turned off | 1, 2 | Built, waiting for your check |
| R34 | Mobile data (hotspot, tethering, built-in modem) detected automatically, with phone device cards and a metered warning | 1, 2 | In progress |
| R35 | Four safety confirmations before every test, each ticked separately: antivirus web protection (red, first), VPN, ad blockers, DNS apps | 1, 2 | In progress |
| R36 | A live certificate check locks Continue while interception is found | 1, 2 | In progress |
| R37 | A reminder after each test to turn web protection back on | 2 | In progress |

## Methodology

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R40 | Shuffled, interleaved rounds with per-resolver pace limits | 1 | Done |
| R41 | Windows-like UDP behavior: one retry after 1 second, failure at 5 seconds | 1 | Done |
| R42 | Router ping baseline, Wi-Fi readings, and background traffic monitor. Spikes are set aside for every resolver | 1 | Done |
| R43 | Score in milliseconds with 95% ranges. Overlapping ranges are ties. Failures cost time | 1 | Done |
| R44 | Device cards for routers, iPhone, Android, and Windows, with "different companies" and "same company" choices | 1, 2 | Built, waiting for your check |
| R45 | Test lengths Quick 5, Standard 15, Thorough 30, Overnight 8 hourly runs, plus Custom (set in Settings, compared but not counted in Decide). A change needs 4 Standard runs: 2 peak, 2 off-peak, 2 days | 1, 2 | Built, waiting for your check |
| R46 | Engine and window run as separate processes of one exe. No PowerShell or cmd windows | 0, 1 | In progress |

## Installer, signing, and delivery

| ID | Requirement | Stage | Status |
| --- | --- | --- | --- |
| R50 | PyInstaller one-folder build and an Inno Setup installer | 0, 2 | Done |
| R51 | Installer asks: "Only for me" (preselected) or all users | 0, 2 | Done |
| R52 | Reports in `Documents\Resolvent`, settings in `%APPDATA%\Resolvent` | 1, 2 | Done |
| R53 | Self-signed code signing: `CN=Vince Retutal, L=Cebu, C=PH, E=...`, RSA 4096, SHA-256, 10 years, DigiCert timestamp with Sectigo fallback | 2, 3 | Done |
| R54 | Installer option to trust the publisher certificate on any PC | 2 | Done |
| R55 | Verbatim, numbered procedures for every step the user performs | 0 to 3 | Done |
| R56 | Every build is compiled, installed, self-tested, and uninstalled on a Windows runner before it reaches the user | 0 | Done |
| R57 | Public repository `kapoyhimousername/resolvent-win` with a full description and README. Work goes to `dev`, tested releases to `main` | 0 | Done |
| R58 | The finished app is committed and pushed to the repository | 3 | Done |
| R59 | No invented facts or check results. Every check reported as run was run | All | Done |

## Stage 1 notes

- R03: CI run 47621893823 passed with every protocol ranked: the installed app's self-test got answers over all six (UDP 9.2 ms, TCP 18.2, DoT 10.0, DoH 41.6, DoH3 11.2, DoQ 39.0), and its Quick test ranked UDP, TCP, DoT, DoH, DoH3, and DoQ results. CI runs a real Quick test from the installed app against Cloudflare, Google, Quad9, and AdGuard over all six protocols. UDP, TCP, DoT, and DoH must produce ranked results. DoH3 and DoQ results are reported, because some networks block their UDP ports.
- R04: the engine plans IPv4 only, IPv6 only, or both, and skips resolvers with no address in the chosen family. The catalog's IPv6 addresses come from each operator's documentation (Control D and DNSPod from two independent listings). The window's choice comes in Stage 2.
- R07: the engine imports 1.2.0 run folders read-only and analyzes them with the 2.0 rules (checked with the 13 real runs, which stay out of this public repository). The window's import button comes in Stage 2.
- R09: "This network's DNS" uses the servers DHCP hands out, even when DNS servers were typed into Windows. Windows' own DoH servers are read and shown. To be confirmed on your PC in the Stage 1 gate.
- R32: change notices come from NotifyIpInterfaceChange, NotifyRouteChange2, and a registry change notice for the TCP/IP interface keys. Nothing is polled.
- R33: networks are identified by adapter type, gateway MAC address, and internet provider (Team Cymru over DNS), and saved with your name for them. The Converge and Flint 2 network (gateway 192.168.254.1, AS17639) is locked in the engine and in `--test`.
- R34: phone hotspots are recognized by their gateway (172.20.10.1 for iPhone, 192.168.43.1 for older Android) and built-in modems by adapter type. Other tethering shows as a home network until you change its type.
- R35: the engine reports findings in the four categories (antivirus, VPN, ad blockers, DNS apps) from the process list, adapters, proxy setting, and port 53. Antivirus is detected by process name: Windows Server has no Security Center, so a WMI query could not be tested in CI.
- R36: the certificate check compares what Windows trusts with the public list of authorities. It caught the TLS-inspecting proxy of the build sandbox ("certificate from Anthropic"), and `--test` refused to start, as it should.
- R41: lost UDP packets are sent again after 1 s, and the lookup gives up at 5 s, timed from the first send.
- R42: some routers ignore ping (the CI runner's gateway answered none of 392). The report then says the baseline was unavailable and sets nothing aside, instead of calling the network unstable. Wi-Fi details need "Let desktop apps access your location" since Windows 11 24H2. Without it, Windows denies the request and the window will offer a button to that setting.
- R45: measured estimates for the 12 default resolvers over UDP and DoH, IPv4: Quick about 4 minutes, Standard about 11, Thorough about 22. With IPv4 and IPv6 together: about 7, 18, and 37. The exact time depends on what you pick, and the window shows the estimate before each test. The decision rule (2 peak and 2 off-peak Standard runs on 2 days) is in the engine.
- New finding: dnspython 2.9's HTTP/3 client lost every second answer on a reused connection after a short pause, which would have made every DoH3 server look unreliable. DoH3 now uses its own client built on aioquic, with a regression test.
- R09: Windows 11 keeps the DNS servers typed into Settings for a Wi-Fi network, and the ones DHCP hands out, in a subkey per network (ProfileNameServer and DhcpNameServer), not on the adapter key. Your PC showed both adapter-level values empty. The engine now reads the subkey of the current network.
- R53, R54: `tools/signing` holds the scripts that create the certificate, sign a build, and build the signed installer with the trust option. `docs/signing.md` is the procedure. CI runs both scripts on every build with a throwaway certificate, checks the signatures, and deletes it.
- Stage 1 gate on your PC, 6 December 2026 (Windows 11 build 26200): on the PLDT network with the Deco, the self-test passed with all six protocols, and the Quick test ranked 21 of 22 results. On the Converge network with the Flint 2, the test was refused as it should be.
- Fixed after the gate: the Deco network also uses gateway 192.168.254.1, and on the Flint 2 network the provider lookup failed (port 53 goes to the router), so the lock rule could have locked the Deco network. The lock now uses the Flint 2's MAC address, or the gateway address together with Converge as the provider.
- Fixed after the gate: the self-test failed on the Flint 2 network because the router refuses DoT and blocks QUIC on purpose. Refused or dropped ports now show as "blocked by this network". The check fails only for faults in the app.
- Fixed after the gate: the Quick test took 9 minutes, of which 2 minutes waited on queued answer probes and 3 minutes on owner lookups one at a time. Probes now run at 6 a second with no second probe after the queries end, the wait is capped at 45 seconds, and owner lookups run 8 at a time. The log shows one progress line every 10 seconds and names each phase.
- New finding: Mullvad ended its public DNS service on 2 November 2026, so it is not in the 2.0 catalog.

## Stage 2 notes

- R09, corrected: the earlier registry command read whichever adapter was up first, so its empty result was wrong. On 6 December 2026 the IdeaPad (DNS typed in on the PLDT Wi-Fi) showed the typed-in servers on the Wi-Fi adapter key as `ProfileNameServer=8.8.4.4,1.1.1.1`, and the Deco's DHCP servers on the same key as `DhcpNameServer=94.140.14.49 94.140.14.59`. The subkeys with `192.168.254.1` are older entries (address .84) from before the Deco handed out AdGuard DNS, so "This network's DNS" on that Wi-Fi is 94.140.14.49 and 94.140.14.59, not the Deco. The other PC (GELOL, DNS automatic) shows the same DHCP servers and no typed-in ones. Both cases are tests with these exact values. A server in use that DHCP did not hand out also counts as typed in, wherever Windows stored it. Windows' DoH servers are read from both `DohInterfaceSettings` and `DohProfileSettings`.
- R16: `--layout-check` sweeps every page, the opening panel and its error text, and the four safety checks at the Snap Layout sizes of five common screens, in light and dark. It reports text that is cut off, squeezed, outside its box or the window, and images shown larger than their pixels (blurry). Synthetic tests prove each rule catches its fault. CI runs it from the installed app at eight combinations of display scaling and Windows text size: 100%, 125%, 150%, 200%, the two home PCs (100% with text 130%, 125% with text 105%), 200% with text 150%, and the largest text size (225%). CI uploads the screenshots as `layout-screenshots`.
- R16, faults the checks found and that are fixed: a blurry logo at 150% and 200% (Qt decodes an image at its logical size unless told the physical size, confirmed with a pixel test), button rows that did not wrap, a safety dialog taller than the window, buttons that lost their text, fixed-width number columns at large text, layout loops, an opening panel whose text overlapped the page when the blur is not drawn, and an unthemed progress bar.
- R11 and R16: the window applies the Windows text size (Settings > Accessibility > Text size) on top of the display scaling, as Windows' own apps do. GELOL uses 130%.
- R10: the IdeaPad has transparency effects turned off. With them off, Windows draws Mica as a flat gray, so the window uses its own opaque background instead. GELOL has them on, so it gets Mica.
- R10, changed 7 December 2026 after the gate check: with Windows' own Mica (a see-through window with DWMWA_SYSTEMBACKDROP_TYPE), maximizing left a box of the backdrop at the old window size, and the tint never showed (white on the CI runner, solid on Vince's PC). Desktop screenshots on the runner showed the box with Direct3D 11 and 12 and none with an opaque window. Resolvent now keeps the window opaque and paints Mica itself: the wallpaper as it lies on the screens, blurred at 1/96 and tinted with the theme color, placed at the window's position, with a matching title bar color, and plain while inactive, with transparency off, or in Battery Saver. CI takes real desktop screenshots each build (normal, maximized, transparency off and on, moved, inactive, light).
- R17: the minimum size is now 480 x 400 instead of 640 x 560. A half-screen Snap zone at 200% on a 1920 x 1080 screen is 480 pixels wide, so a 640 minimum would hang over the other half. The window keeps its size, place, and maximized state, and never reopens off screen.
- R06, R07, R45: Results has three views. Compare lines up any tests you pick (one column per test, one bar scale for the whole table). Decide shows, per network, the tests at peak and off-peak and the days against what the rule needs, the verdict, and how often each resolver tied with the best. "Import 1.2.0 results" opens a folder picker and imports read-only.
- R08: `docs/MANUAL.md` covers the current build in the order of use: install, first start, the Test page, the safety checks, a running test, the three Results views, Settings, files, PowerShell tests, problems, and privacy. The Bitdefender steps were checked against Bitdefender's own support page.
- R14: the Test page's "For a fair test" card opens Power and sleep, Windows Update, Wi-Fi or Ethernet settings, Advanced network settings (adapters), VPN, Windows Security, and Task Manager. The `ms-settings:` addresses were checked against Microsoft's list.
- R13: icons are written as `\uE...` escapes with code points from Microsoft's Segoe Fluent Icons list, and the layout check fails if the font lacks any of them.
- R33, R34: "Edit this network" renames the network and sets its type (home or mobile data) and its peak hours. On mobile data the network card says how much data the chosen test uses. A named network keeps its name when the provider lookup fails (CI found that case).
- Settings: hide or show any resolver, add your own (checked before saving), change or remove them, and add your own names to test. Hidden resolvers stay available for looking up the addresses of encrypted resolvers.
- R16: the layout check also fills the window with made-up data for the parts a fresh install cannot show: four kinds of network, finished tests for Compare and Decide, the network editor, and the resolver dialog. These samples are written only for the check, into its own folder. It also reports chips, tags, and buttons that run out of their box, including sideways out of an area that scrolls up and down.
- R44: device cards offer "Different companies" (the default) and "Same company" when the device takes two or more servers. Same company takes the best company's servers at different addresses.
- R20 (taskbar): test progress shows on the taskbar button through ITaskbarList3, and the installed app's self-test sets and clears it once on Windows.
- R09 and R33, the shared-subnet case: the PLDT Deco and the Converge Flint 2 both use 192.168.254.x. Networks are told apart by the router's hardware (MAC) address and the provider, never by the address alone. Without a MAC, the id adds the DNS servers the network hands out. A network at the Flint 2's address with neither MAC nor provider known stays locked until a scan can tell. A router can hand out specific DNS servers instead of itself, and those are what "This network's DNS" tests. A handed-out server that is also in the list is tested once, under its own name.
- R13 and accessibility: every control has a tooltip (the layout check fails otherwise), can be reached with Tab, shows a focus ring, and is scrolled into view when it gets focus. The layout check walks each page with Tab.
- R16: a UI test (`--ui-test`) runs a real test through the window in CI: choices, Start, the four safety checks (each Continue must stay off until ticked), progress, results, Compare, and Decide.
- R17: Microsoft asks desktop apps to support a minimum width of at most 500 effective pixels for Snap layouts. The approved minimum of 480 x 400 meets that.
- R11: text size and transparency changes made in Settings apply while the window is open (registry change notices, no polling). The self-test checks that a change wakes the watcher.
- R24, R25: the window title names the test on the Results page. Each test has report.html and summary.txt, both ending with "Made with Resolvent 2.0.0 by Vince Retutal."
- R28: the installer shows the brand images, as PNG files at the sizes Inno Setup lists for 100% to 250%. The installer needs Inno Setup 6.5 or later.
- R17, second QA round: buttons, tags and names in lists wrap onto more lines before they shorten anything, so at 100% to 225% text no label is cut in any Snap zone (the layout check found 1234 shortened texts at 225% text before, 0 after). The Compare table puts each name on its own line in a narrow window. "Import 1.2.0 results" moved from the Results toolbar to the Tests card. The layout check now also fails a label that wraps although its control has room, and text that runs out of the sidebar.
- R33, a scan without the router's MAC: Windows (and Linux) can scan before the MAC is in the neighbour cache. A saved network is then found by the router address together with the same known provider and the same handed-out DNS servers, and only when exactly one saved network fits. The PLDT Deco and the Converge Flint 2 never match each other this way (different providers).
- Diagnostics: the engine's error output goes to engine.log in the settings folder (the previous start's log is kept as engine.old.log). It used to be discarded.
- R25: report.html checked in Chrome at desktop and phone widths, light and dark, and in print (A4, two pages for 28 resolvers, header repeated, bars printed).
- R33, the provider: Team Cymru can return several origin records for one address, in any order. The most specific prefix, then the lowest ASN, is used, so the provider and the network id do not change between scans. When the provider lookup fails and the router's MAC is missing, matching handed-out DNS servers identify a saved network only when they are not the router itself or a stub on the PC.
- R33, Philippine providers (8 December 2026): PLDT, Smart, Globe, Converge, Sky and DITO give most homes a changing public address behind CGNAT and move lines between their own ASNs. Providers are now families of registered ASNs (PLDT and Smart 9299, 10139, 7629, 17796, 18114, 18396, 23988; Globe 4775, 132199, 6648; Converge 17639, 56207, 7544; Sky 23944, 17970, 6163, 24306, 59348, 45622; DITO 139831). The network id comes from the router's MAC alone when it is known, and otherwise from the gateway, the handed-out DNS servers and the provider family, never the ASN. The Wi-Fi name is stored and a different Wi-Fi name rules a network out. Every network is remembered the first time it is seen. Tests from before this change may show under an older id: accepted.
- Shared caches: the analysis compares each operator's lookups asked first with the same names asked after another of its addresses. When the later ones are faster beyond the noise (95% range above 0, effect over 1 ms), the difference is added back, so each operator is judged cold for cold. The Results notes show the check.
- Warm cache: each test records the previous test on the same network and how long before. Under 6 hours it is marked warm in the Results hero, Compare and Decide, because the router may still hold those names.
- Settings pages (approved 8 December 2026): Resolvers (every resolver with its servers, hide, copy, add and change in an AdGuard-style one-line-per-server editor with a per-line explanation or error, an examples list, fixed addresses for server names, and "Check what this server supports" over all six protocols), Names (lists with per-line checks, clean up, names that got no address in recent tests), Websites and zones, Devices with their current servers, Limits and scoring with the Custom length, and Look and files. Every form is checked as you type with the same rules the engine applies before saving (`settingsrules.py`), and a hand-edited settings file is held to them as well.
- R45, Custom and speed limits (approved 8 December 2026): Quick, Standard, Thorough and Overnight stay fixed. Custom is set in Settings, can be compared, and is not counted in Decide. Speed limits go down to a floor (0.5 per second in total, 0.1 to one address) and up by at most 20% over the approved values (home 12 and 2.4, mobile 6 and 1.2).
- R12 and R18, the Results redesign: the hero card (best against your network's DNS with the difference in ms and percent, evidence segments, warm cache and provider tags, the translucent radar), a filterable and sortable ranking with your network's DNS marked, a score breakdown per address, answer times over time with the router ping on its own chart and the set-aside moments shaded, consistency, the best of each protocol with websites, a name-by-name grid, a sortable table with copy, and notes. Compare adds a "Before you compare" card (one network or several, the provider, warm and uncounted tests), scores from test to test, peak against off-peak, and rank changes. Decide adds a decision card per device ("Won N of N tests", the difference from your network's DNS on average and in every test, keep or change), the next test to run, and a test-by-test grid. The running page has the radar gauge with tick marks and four tiles. report.html has the same content, offline, with a protocol filter, a sortable table, and every section opened for printing. Chart colors are a fixed series order checked for color vision deficiency in light and dark.
- Scoring changes and device changes judge every test again the next time it is opened, so all tests are ranked by the same rules.
- Sample tests for the layout check now go through the real analysis from made-up lookups, so the window is checked with every field a real test has. The layout check also opens every Settings section with its first editor, the full resolver editor with a server check, and the score details. It also fails an icon typed as the character instead of a `\uE...` escape (it would escape the font check).

### Stage 2, additional tasks of 9 December 2026

- Logic audit (independent review, then fixes with tests in `tests/test_audit_fixes.py`, `test_shared_cache.py`, `test_servercheck.py`):
  - Stop reasons carry a code (`disabled_kind`: not-offered, unreachable, failures, rate-limit, unreliable), so no logic reads the wording any more. Old tests are read from their text.
  - Decide, per device: each test saves its action (use, keep, change). A device is judged on its own tests (a device added later is not judged on tests it was not in), with its own peak, off-peak and day counts. With current servers, a change needs a change suggested in 3 of every 4 of its tests, and names the servers those tests suggested most.
  - A race device ("all at once") now gets its picks, and a failover device with a partial change keeps its kept servers in the picks.
  - Hotspots and mobile adapters: a different carrier on the same phone is another network.
  - The hero card and the report show evidence by the decision's own rule (`decide.evidence`): recommended only when the tests are enough and the server is among the picks.
  - The shared-cache correction now reaches every view of the corrected lookups (per type, per domain, timeline, rounds and the race), not only the score.
  - Automatic DNS is treated like the router: its missing-domain answers count as blocks and it never votes on whether a domain exists.
  - The score breakdown and the report add up to the score (average lookup, not the median).
  - A new resolver never replaces another with the same ID, and Automatic DNS cannot be replaced.
  - Summaries are written whole (unique temporary file, then rename, retried on Windows) under a per-test lock, so two re-judges cannot collide.
  - Results, Compare and Decide drop replies that arrive for an earlier selection.
  - A number field with an invalid entry keeps Save off, and the engine checks values before converting them.
  - An unstable link excludes nothing, so nothing is shaded or claimed as excluded. One shared note (`report.excluded_note`) says what was excluded and why.
  - The server check counts NOERROR and NXDOMAIN as supported, not REFUSED or SERVFAIL.
  - At least one domain list stays in the standard tests.
  - Time left covers every round. Overlapping excluded time counts once.
  - Budget fields that Settings does not offer cannot be changed by hand in `resolvent.toml`.
  - Compare's "Select counted tests" uses Decide's rule (`decide.not_counted_why`).
  - Peak or off-peak is decided by where most of the test ran, not the start hour.
  - The table copy is tab-separated with readable headings, so it pastes into cells in Excel and Google Sheets (comma text landed in one column).
  - Accepted as designed: Wi-Fi and cable on the same router are separate networks (Wi-Fi adds delay and variation). The answer distance cost needs 5 or more domains.
- Writing: every user-facing string in the window, the report, the text summary, engine messages, setting checks, address checks, events and skip reasons was rewritten to the style guide (`ui-writing-guide.md`, 67 sources: Microsoft, Apple, Google, NN/g, GOV.UK and others). Terms: DNS provider, resolver, server ("Quad9 9.9.9.9 (DoT)"), internet provider, network number (ASN), Automatic DNS, manual DNS, lookup, domain, cached and uncached lookups, excluded time, tied with the fastest, 95% range, unencrypted DNS. Tooltips appear only where they add a fact; the layout check fails an icon button without one and a tooltip that repeats its label. Help titles are questions answered by their first sentence. "Not ranked" is its own card.
- Settings guidance: every number setting shows whether to change it (Best left as is, Worth adjusting, Change with care), its impact (low, medium, high), what it controls, its default, and what raising or lowering it does (`settingsrules.FIELD_GUIDE`).
- Visual design ("Echo Field", from `design-brief.md`): glass cards with a shadow, top light, a rim lit at the top left and shaded at the bottom right, and a hairline edge, made from standard Qt Quick items (no custom shaders). One feature card per screen (Results hero, running gauge, test settings, first Decide network, Compare trend, About stage). New palette with signal blue, echo cyan and ember for the pick. Motion follows Windows "Animation effects" (`motion.py`: full, reduced, off), and Battery Saver stops the loops: staggered card entrances, page fades, a travelling sidebar pill and switch thumbs, count-up numbers, growing bars and capsules, chart draw-in, progress rings, a radar sweep while measuring, echoes on arrival, a packet along the network path, animated help popovers, dialogs and rounded tooltips. Motifs carry data where they can: blips at a stable bearing per server, the pick in ember, rings for tests still needed, badges for encrypted protocols. The layout check runs with motion off and fails a card left mid-entrance.
- Independent review (9 December 2026, a separate agent that had not seen the work), all findings fixed:
  - A device's need is the network rule (3 of every 4 tests, at least 3) from the first test on. With current servers entered, only the tests that had them count toward keep or change. Servers the device uses that were not in a test give no keep answer.
  - The comparison point is the fastest ranked Automatic DNS server. An unranked one is named as such, and a tie with the fastest is said in the hero and the report.
  - A server the test stopped (failing, rate-limited, or certain to miss the reliability floor) is not ranked, with the test's own reason.
  - The evidence note names the condition a server missed. Compare counts networks by id, names a renamed network by its latest name, and gives each not-counted test its real reason.
  - Router delays count merged slowdowns, not pings. Excluded moments and the shared-cache check read as one sentence each. results.csv is written whole.
  - Chart axes use round steps in the window and the report. Compare's trend starts near the data, and Automatic DNS stays gray. Charts clamp to the plot and break the area where the line breaks.
  - Wording: counts use the right singular or plural form, built-in resolver names no longer repeat their address, "Default" replaces "approved", failures by kind are in words, and the key findings are plain sentences.
  - Layout: number fields line up side by side, the contact grid and the Test page start card pick their columns from the card's width, the running gauge keeps its blips clear of the clock, the length tiles align at the top, and Compare's table fades at the edge while more tests lie beyond.
- Second review of those fixes (another separate agent): router delays now really count merged slowdowns, keep or change is judged only on tests that measured the current servers (and a test that saved none no longer erases them), device cards count toward 4 tests ("3 of 4 needed"), the chart axis never exceeds 4 steps, a DNS REFUSED answer is named as an answer and not a connection failure, and the Compare scroll fade is opaque.
- Windows CI after both reviews: the UI test labels follow the reworded window, the Custom test note on the Test page stacks under its button at 480x400 with 225% text, and the Decide and running tiles keep one height per row. Run 48259669372 on 6939aae passed: Linux tests, the installed-app UI test, a real Quick test (20 servers ranked), and the layout check at 8 scale and text settings with no problems and nothing shortened.
- Terminology answer: results say "DNS provider", not "company" (a nonprofit such as Quad9 or an internet provider is not a company in the usual sense, and "provider" alone is confused with the internet provider).
- Stage 2 status: all items above are done. Stage 3 (signing and release) has not started.

### Stage 2, request of 9 December 2026 (evening): motion and real-use methodology

- Motion ("living glass"), all following the Motion setting (Follow Windows, Full, Reduced) in Appearance and files, with the moving loops stopped by Battery Saver:
  - Pages slide in from their side of the sidebar out of a light blur with a slight overshoot. Settings sections and the One test, Compare and Decide views slide sideways (`parts/Swap.qml`).
  - Cards cascade in from the top down whenever a page or section comes into view, and cards below the fold enter when scrolled into view. Their motifs drift against the scroll (parallax).
  - A slow light field of the brand colors lies behind the glass, so the glass has something to show through. It leans away from the pointer and moves to a new spot for each page. Card fills were made more translucent to let it through.
  - The glass catches a highlight where the pointer is, and its lit rim turns toward it.
  - The feature card has an expressive outline (two opposite corners rounder), and the Results feature card shows up to 2 stacked sheets for the counted tests behind it.
  - Buttons, switches and the sidebar pill are capsules. Buttons and choice chips are glass, press in and spring back with a bounce, and send out an echo ring from the press point. "Copy table" confirms with a popping check mark. A chip's check mark pops in.
  - The sidebar pill and the switch thumbs travel like a liquid drop (the leading edge first). Sidebar icons wiggle on hover and hop when chosen.
  - The running page's 4 tiles are live tiles that flip now and then to a second number (share done, share answered, share of time counted, fastest server so far), pausing under the pointer.
  - Test length tiles tilt toward the press point. A number field shakes when its value becomes invalid. The window frosts behind dialogs.
  - Tooltips wrap at about 320 px (at 100% text), and pop in.
- Methodology checked against Windows DNS client behavior (1 s before the next server, Microsoft KB 2834226) and published measurements (Hounsel et al., WWW 2020: lookup time alone does not decide page load time). Changes:
  - A difference smaller than 3 ms, or 5% of the fastest score, is too small to notice: such servers are tied with the fastest, and no change of servers (single or all-at-once devices) is suggested for a smaller gain. Setting: Smallest noticeable difference.
  - An answer pointing to a farther website copy counts 3 times its extra connect time (a page fetch makes at least 3 round trips to it). Setting: Weight of answer distance.
  - When Automatic DNS is among the servers tied with the fastest in 3 of every 4 tests, Decide says a change would make no noticeable difference in speed.
  - The manual explains how the score relates to real use. Kept as they were, with the reasons in the manual: 80/20 common and uncached weights, 1,000 ms failure cost, tail capped at the slowest 1%, 4 tests (2 peak, 2 off-peak, 2 days), 3 of every 4.
- Stage 3 first signing (9 December 2026): signing on the owner's PC worked (Resolvent.exe and the installer signed and timestamped). Two findings, fixed:
  - Started from the installer's last page, the window's taskbar button had a blank, generic icon until the next start. The window now carries its own taskbar ID, icon and relaunch name (`winshell.set_window_identity`), so the button no longer depends on Windows having read the new Start menu shortcut. The Windows UI test checks it.
  - The signing guide now says to select the signer row before **Details** (the button stays gray until then), and that Inno Setup 6 is needed, not 7.

### Stage 3, 10 December 2026: signing and release

- The owner signed the CI build of commit `1938467` on his PC with the self-signed certificate (`Sign-Release.ps1`): Resolvent.exe and the installer are signed and timestamped by DigiCert, and Windows reported both as Valid. He installed it for all users with "Trust the publisher" ticked, and Resolvent.exe's Digital Signatures details read "This digital signature is OK."
- The blank taskbar icon on the first start from the installer's last page remains and moves to `docs/future-releases.md`, section 3. Later starts show the right icon.
- `dev` was merged into `main` (commit `89013b7`), and CI passed on `main` (run 48362281513). The owner created and published the GitHub Release `Resolvent 2.0.0` on 10 December 2026, which created the tag `v2.0.0` on that commit, with the signed installer (66,214,592 bytes) as its asset. The signed file went from his PC straight to GitHub.

## Version 2.1.0 (request of 23 December 2026)

| Requirement | Decision | Status |
| --- | --- | --- |
| Find and fix flaws in the test method | Comparison by name, same uncached zones for every server, resent lookups counted in full, shared packet loss set aside (`docs/METHOD.md`) | Done |
| Results closer to real use | Bursts of 8, cost of new encrypted connections, 12 fresh connections per server | Done |
| Faster tests | 20 lookups a second in total after a comparison with 10. The limit per server stays at 2 | Done |
| Tests from 2.0.0 | They stay viewable and do not count toward a recommendation | Done |
| Taskbar icon on the first start from the installer | Correct icon address, and the icon is sent again after the window opens. The fault depends on timing and never appeared on a build server. The owner saw the correct icon on every start | Done |
| Texts without machine-written patterns, shorter tips | `docs/WRITING.md`, `tools/check_writing.py`, one sentence per line | Done |
| Keep glass, light and motion, and make them cheaper | Light field at a third of the size and 15 frames a second, highlights only under the pointer, pages built in steps | Done |
| Contrast, spacing and text width | Text colors raised in dark mode, notes stop at a readable width | Done |
| New report layout with all data | Skill's layout and fonts with Resolvent's colors and logo, phone layout, no purple ID tags | Done |
| Project can continue without any chat | `AGENTS.md`, `docs/METHOD.md`, `docs/DESIGN.md`, `docs/WRITING.md` | Done |
| Online domain and resolver lists, PDF export | Deferred to `docs/future-releases.md` | Deferred |
| Changes documented in the repository | `CHANGELOG.md`, `docs/release-notes/2.1.0.md`, section 13 of the manual | Done |
| Exact release steps | `docs/releasing.md` | Done |

The owner tested the build of commit `43f9a57` on 23 December 2026 and confirmed all points: the icon on every start, the report on desktop and phone, and tests from 2.0.0. He asked to keep the smaller scale of the layout (`docs/DESIGN.md`, "Scale"). He published the signed release on 23 December 2026 at 11:11 (Philippine time).

| Release 2.1.0 | |
| --- | --- |
| Tag | `v2.1.0` on `main`, commit `28bd7ba` (pull request 1) |
| Installer | `Resolvent-2.1.0-win-x64-setup.exe`, 66,352,824 bytes |
| SHA-256 | `1de8e441505f08b41d86fa461623ba2381740bd3037b82e771773cf262c005c6` |
| Signature | Same certificate as 2.0.0, with a DigiCert timestamp of 23 December 2026, 03:03:41 UTC |

## Version 3.0.0 (requests of 31 December 2026)

Status values are the ones above. "Done" needs a test, a build that ran, or the owner's own check. "Built, waiting for your check" means that the tests pass and that a real network, router, desktop or eye has to confirm it. `docs/continue.md` says where the work stands, and `docs/decisions.md` gives the reasons.

### Base

| ID | Requirement | Status | Checked with |
| --- | --- | --- | --- |
| A01 | One code base for Windows and Fedora. Packages: an installer for Windows, an RPM and a tar.gz for Linux, built the way Molt does it | Done | CI builds, installs, tries and removes all three packages |
| A02 | The Linux app has everything of the Windows app. Gaps of 1.2.0 that 2.1.0 closed stay closed, and gaps of 2.1.0 that 1.2.0 had closed are closed again | Done | `test_linux_network.py`, the window tests on Fedora. The lists of gaps are in `CHANGELOG.md` and `router-test.md` |
| A03 | Google Sans Flex in the window, Google Sans Code for addresses and logs | Done | Self-test (fonts) |
| A04 | Icons are part of the app on both systems and no longer come from a Windows font | Done | Self-test and `missing_icons()` |
| A05 | The dock and taskbar icon is Resolvent's own on Windows and on Linux, with a check on both. 1.2.0 used the stock icon `network-workgroup` | Built, waiting for your check | CI: the window names its menu entry on Wayland, and the icon of that entry is installed. Windows: self-test. A real GNOME dock needs your eyes |
| A06 | The newest dnspython that works, in both packages | Done | 2.9.2 in `pyproject.toml` and in the RPM |
| A07 | No network is locked any more. The redirect check replaces the lock | Done | The lock is gone from code and texts |
| A08 | Redirect check: several packets to several addresses, IPv4 and IPv6 each, and a check for networks that redirect only known servers | Done | `test_netcheck.py`, and the real answers on a GitHub computer |
| A09 | A network that silently drops port 53, 853 or 443 is noticed before the test. The affected protocols are skipped with the reason | Done | `test_netcheck.py` |
| A10 | The message about redirected DNS names the PC as a possible cause (a DNS app) | Done | `test_netcheck.py` |
| A11 | IPv6 is tested with real lookups. The choices are gray only when those fail | Built, waiting for your check | `test_netcheck.py`. No build computer has IPv6, so a line with IPv6 has to show it |
| A12 | Internet loss during a test: wait until the connection is stable, then ask the lost lookups again. Limit: 4 hours. Then the test ends and keeps what it has | Built, waiting for your check | `test_outage.py`, with a made-up network. Part 4 of `checking-a-build.md` tries it for real |
| A13 | After 10 minutes without internet, a dialog with a red tint appears over a blurred window. It interrupts nothing, can be closed, and leaves by itself when the internet returns | Built, waiting for your check | Layout check. Part 4 of `checking-a-build.md` |
| A14 | License GPL-3.0 | Done | `LICENSE`, `THIRD_PARTY_NOTICES.md` |

### Window

| ID | Requirement | Status | Checked with |
| --- | --- | --- | --- |
| B01 | Molt as the reference for layout and polish. The graphics, light, glass and motion of Resolvent stay and get better | Built, waiting for your check | Pictures in light, dark, narrow and with large text |
| B02 | Test page: plain rows, folded choices, and a fixed panel at the right with one main button. About 240 px wide, a floating glass bar below 1060 px | Built, waiting for your check | Layout check at 29 window sizes |
| B03 | About: a smaller logo beside the version, contact details as rows | Built, waiting for your check | Layout check |
| B04 | Results: views inside a result with a header that stays in place | Built, waiting for your check | Layout check |
| B05 | Smaller borders and boxes, no boxes inside boxes | Built, waiting for your check | Pictures |
| B06 | One wheel handler for every page. Cards below the fold no longer wait invisibly | Built, waiting for your check | `parts/Wheel.qml`. How a wheel feels needs a real mouse |
| B07 | The compact scale of 2.1.0 stays | Done | The scale did not change |

### Lists

| ID | Requirement | Status | Checked with |
| --- | --- | --- | --- |
| C01 | No lists from the internet. Larger built-in lists, each name picked by hand and checked | Done | `test_lists.py`, `tools/verify_domains.py` |
| C02 | Existing domains stay unchanged. New lists: Philippine services, popular in the Philippines, regional, global | Done | `test_lists.py`. 0 names removed, 95 added |
| C03 | Servers behind phone apps are researched separately | Done | Umbrella ranking of 31 December 2026, `METHOD.md` |
| C04 | Gambling sites get a list of their own. It is on | Done | `gambling`, 10 names. `playtime.ph` stays where it was, in `ph-local` |
| C05 | Every built-in list is on, except `legacy` | Done | `test_lists.py` |
| C06 | More resolvers and providers. Each address has a source and a real check for UDP, TCP, DoT, DoH, DoH3 and DoQ, IPv4 and IPv6 | Built, waiting for your check | Every IPv4 entry answered on 31 December 2026. IPv6 comes from the providers and waits for a line with IPv6 |
| C07 | The owner approves the final resolver list before the release | Done | Approved on 31 December 2026, with Quad9 unfiltered with ECS and Gcore selected from the start (F01) |

### My router

| ID | Requirement | Status | Checked with |
| --- | --- | --- | --- |
| D01 | A section for the owner's Flint 2 that stays hidden. Seven presses on the version in About open a glass dialog for a PIN | Built, waiting for your check | `--ui-test` with real mouse events, `tools/click_check.py` with the mouse of Windows. See F06 |
| D02 | The PIN does not appear in the code, tests, documents or commit messages. The code holds a salted scrypt hash | Built, waiting for your check | A test compares every 6-digit number in the repository with the hash |
| D03 | First setup: the router's key fingerprint, compared by the owner, then the passwords. No password is sent before the key matches | Built, waiting for your check | Real SSH against a made-up router |
| D04 | The section closes with the app. Seven presses and the PIN open it again with everything as it was | Built, waiting for your check | `test_router.py` |
| D05 | "Lock and forget" deletes the passwords, the key and the setup | Built, waiting for your check | `test_router.py` |
| D06 | Passwords are kept in Windows Credential Manager or the Linux keyring. One entry is enough for all tests. A refused password is never repeated by itself | Built, waiting for your check | `test_router.py`. The self-test tries the password store of the PC |
| D07 | One SSH connection for the whole test. It reconnects by itself and survives internet loss, because the router stays reachable | Built, waiting for your check | `test_router.py`, with a cut connection |
| D08 | Upstreams, ports, schedule and state are read from the router before each test | Built, waiting for your check | `test_router.py`, with the output of your router |
| D09 | Tiers: AdGuard Home on port 53 and SmartDNS on port 5335 | Built, waiting for your check | `test_router.py` |
| D10 | Guards: outage flag, 10 minutes after a boot, speed switches, reboot, restarts of the 3 services, an editable time for the modem's power cut | Built, waiting for your check | `test_router.py` |
| D11 | IPv4 (A) lookups only, because the router answers AAAA and HTTPS lookups itself | Built, waiting for your check | `test_router.py` |
| D12 | Names that AdGuard Home blocks count neither as failures nor toward speed | Built, waiting for your check | `test_judging.py`, `test_router.py` |
| D13 | The race of all upstreams, each swap, one server more and one fewer | Built, waiting for your check | `test_judging.py`, `test_router.py` |
| D14 | The same options as a normal test. What the router blocks is gray with the reason | Built, waiting for your check | `test_router.py`, layout check |
| D15 | Own settings: resolvers, domains, websites, limits, choices. They are separate from normal tests and survive a restart | Built, waiting for your check | `test_router.py` |
| D16 | With the section open on this router, the normal Test page is gray and links to My router. Before that, nothing is gray | Built, waiting for your check | Layout check |
| D17 | A test does not start while a VPN carries the traffic | Built, waiting for your check | `test_router.py` |
| D18 | Reminder: a small glass bubble without words near About, and a shimmer on the version that starts by itself. Seldom, never during a test, gone while the section is open. Changed after F06: the shimmer runs whenever About is open, and the drop comes every 3 minutes | Built, waiting for your check | Pictures, `--ui-test` |

### Work

| ID | Requirement | Status | Checked with |
| --- | --- | --- | --- |
| E01 | Everything is recorded in the repository, so any person or language model can continue | Done | `AGENTS.md`, `continue.md`, `decisions.md`, `files.md` |
| E02 | Every file has a row in `docs/files.md`, and a test checks it | Done | `test_files.py` |
| E03 | Tests cover faults and abnormal cases besides normal ones | Done | Outages, blocked and redirected ports, missing tools, damaged files, wrong passwords, another router |
| E04 | Every document is current at the release | Done | `tools/check_writing.py` reads every document. `test_files.py` follows every link between them |
| E05 | No regression from 2.1.0 or from the router test of 1.2.0 | Built, waiting for your check | All tests of 2.1.0 still run. `router-test.md` lists what came from 1.2.0 |

### Approval of 31 December 2026, 20:37

| ID | Requirement | Status | Checked with |
| --- | --- | --- | --- |
| F01 | Quad9 unfiltered with ECS and Gcore are selected from the start | Done | `test_lists.py`, `test_app_and_engine.py` (saved selections get them too) |
| F02 | Testing, data and calculations are right | Done | `tests/recount.py` calculates every result again without code of the app: 0 differences. `tests/test_truth.py` measures made-up servers with known delays and faults. Two faults found and fixed: a server with too few checked answers got a distance of 0 ms, and the decision about a shared cache used too few random draws |
| F03 | The report has the fonts and the layout of the window. Existing reports need no new version | Done | `test_results_views.py`, pictures at 9 widths in light and dark, print, without scripts |
| F04 | No regressions, then the exact steps to sign and release | Done | All earlier tests still run. `docs/releasing.md` |
| F05 | Settings > Resolvers shows 36 resolvers. If more exist, they have to be visible | Done | 36 is the whole list. The page now says so, and `--ui-test` compares it with the catalog |
| F06 | Pressing the version in About did nothing, and the shimmer was not visible. Fix both and keep them from coming back | Done | The effect on the owner's PC could not be reproduced: with the same installer, the dialog opened on a GitHub computer. The button was only as high as its text, lost presses that slid, and gave no sign. It is now 44 px high, counts when the button goes down, and answers every press. The checks press with a real mouse |
| F07 | Every check and fix on Windows and on Linux | Done | GitHub runs them on Windows, Fedora 44, Fedora 45 and Ubuntu 22.04 |

The owner tested the packages on Windows and on Fedora, reported no fault, and published the signed release on 1 January 2027 at 02:48 (Philippine time).

| Release 3.0.0 | |
| --- | --- |
| Tag | `v3.0.0` on `main`, commit `2e7e9a7` (pull request 2). The app is the one of build 52988599902, commit `9799381` |
| Windows | `Resolvent-3.0.0-win-x64-setup.exe`, 70,251,208 bytes, SHA-256 `1896525e175f1832ebec5feccdd42647644150baa4c32f395cf5dab37868961e` |
| Fedora | `resolvent-3.0.0-1.noarch.rpm`, 7,066,126 bytes, SHA-256 `ca776bd06f29fda1d17ea7c2128f001f274407ca51d324067a001462483ca025` |
| Other Linux | `Resolvent-3.0.0-linux-x86_64.tar.gz`, 115,428,539 bytes, SHA-256 `bbd3c5b9267c1b4da4ef7f586de1c2d5dbbdf2f070940758c784bbed52c1d0bd` |
| Signature | Same certificate as 2.1.0, with a DigiCert timestamp of 31 December 2026, 18:26:18 UTC |

## Later versions

| Requirement | Decision | Status |
| --- | --- | --- |
| Public launch: nothing tied to one home, provider or country (23 December 2026) | Blueprint in `docs/future-releases.md`, section 2. No change now, because the app is shared with friends and family in the Philippines | Deferred |
| My router: the protected time for the modem's power cut ends at 4:45 instead of 4:40 (1 January 2027) | Placed in a later release by the owner. Described in `docs/future-releases.md`, section 4 | Deferred |
| My router: OpenDNS Sandbox of the router is taken for another company than the one in the list (found 1 January 2027) | Described in `docs/future-releases.md`, section 5, with a way around it | Deferred |
| Ties with the fastest are too few when many servers are tested (found 2 January 2027) | Described in `docs/future-releases.md`, section 6 | Deferred |
| Improvements from DNS Benchmark v2 and other tools, none forced (2 January 2027) | Compared in `docs/research-dns-tools.md`, with a proposal. The owner's choice is open | Deferred |
| License | GPL-3.0, chosen on 31 December 2026 for 3.0.0 | Done |
| Name, email, city and Discord name in the app and documents | The owner agrees that they are public | Done |
