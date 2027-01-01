# File map

Every folder and every file of the repository, with its purpose. `tests/test_files.py` compares this page with the repository. It fails when a file has no row and when a row names a file that is gone. A new file therefore needs its row in the same commit.

"Made by" names the tool that writes a file. Change the source and run the tool. Everything else is written by hand.

Not in the repository, because they are made at build time: `src/resolvent/gui/resources_rc.py` and `assets/resources.qrc` (`tools/build_resources.py`), and `build/`, `dist/` and `installer/output/`.

## `/`

The start of the repository.

| File | Purpose |
| --- | --- |
| `.gitattributes` | Line endings per file type. Inno Setup and PowerShell files keep the Windows form |
| `.gitignore` | Keeps build results, certificates and passwords out of the repository. `tools/check_ignored.py` checks it |
| `AGENTS.md` | Rules, reading order and checks for every contributor, a person or a language model |
| `CHANGELOG.md` | What each version added, changed and fixed, with the place in the code |
| `LICENSE` | GPL-3.0. Every package contains it |
| `README.md` | First page on GitHub: what Resolvent is and how to get it |
| `THIRD_PARTY_NOTICES.md` | The work of others with source and license. Every package contains it |
| `pyproject.toml` | The Python package: version, dependencies, and the settings of pytest, ruff and mypy |
| `resolvent.spec` | PyInstaller builds the program folder from it, on Windows and Linux |

## `.github/workflows/`

What GitHub runs.

| File | Purpose |
| --- | --- |
| `build.yml` | Builds and tests every package on each push: Windows installer, Fedora package, Linux archive |
| `lists.yml` | Asks every built-in resolver and looks up every built-in domain when a list changes |

## `assets/brand/`

Pictures of the logo.

| File | Purpose |
| --- | --- |
| `about-banner.png` | Banner of About and README |
| `resolvent-complete-1024.png` | Logo with the name, 1024 pixels |
| `resolvent-complete-512.png` | Logo with the name, 512 pixels |

## `assets/brand/source/`

The original pictures of the logo.

| File | Purpose |
| --- | --- |
| `resolvent-complete-2048.png` | Logo with the name, 2048 pixels |
| `resolvent-complete.jpg` | Logo with the name, original |
| `resolvent-minimal-2048.png` | Logo without the name, 2048 pixels |
| `resolvent-minimal.jpg` | Logo without the name, original |

## `assets/fonts/`

The unchanged fonts of Google. `tools/make_fonts.py` makes the fonts of the window from them.

| File | Purpose |
| --- | --- |
| `GoogleSansCode.ttf` | Font Google Sans Code |
| `GoogleSansFlex.ttf` | Font Google Sans Flex |

## `assets/icons/`

| File | Purpose |
| --- | --- |
| `Resolvent.ico` | Icon of the exe and the installer, all sizes in one file. Made by `tools/make_resolvent_ico.py` |

## `assets/icons/png/`

| File | Purpose |
| --- | --- |
| `resolvent-1024.png` | Icon with 1024 pixels |
| `resolvent-16.png` | Icon with 16 pixels |
| `resolvent-20.png` | Icon with 20 pixels |
| `resolvent-24.png` | Icon with 24 pixels |
| `resolvent-256.png` | Icon with 256 pixels |
| `resolvent-32.png` | Icon with 32 pixels |
| `resolvent-40.png` | Icon with 40 pixels |
| `resolvent-48.png` | Icon with 48 pixels |
| `resolvent-512.png` | Icon with 512 pixels |
| `resolvent-64.png` | Icon with 64 pixels |
| `resolvent-96.png` | Icon with 96 pixels |

## `assets/installer/`

Pictures of the installer in the sizes for each display scaling. Made by `tools/make_installer_images.py`.

| File | Purpose |
| --- | --- |
| `wizard-202x386.png` | Large picture |
| `wizard-269x515.png` | Large picture |
| `wizard-336x643.png` | Large picture |
| `wizard-403x772.png` | Large picture |
| `wizard-430x824.png` | Large picture |
| `wizard-498x953.png` | Large picture |
| `wizard-534x1022.png` | Large picture |
| `wizard-small-116.png` | Small picture |
| `wizard-small-124.png` | Small picture |
| `wizard-small-143.png` | Small picture |
| `wizard-small-159.png` | Small picture |
| `wizard-small-58.png` | Small picture |
| `wizard-small-77.png` | Small picture |
| `wizard-small-97.png` | Small picture |

## `docs/`

Every document. `AGENTS.md` gives the reading order.

| File | Purpose |
| --- | --- |
| `DESIGN.md` | How the window and the report look, move and lay out |
| `MANUAL.md` | The user manual |
| `METHOD.md` | How a test measures and scores, how the lists were picked, and the evidence |
| `WRITING.md` | How every text is written |
| `checking-a-build.md` | What the owner tries on his PCs before a release |
| `continue.md` | Where the work stands and what comes next |
| `decisions.md` | Decisions with date and reason |
| `files.md` | This page |
| `future-releases.md` | Plans for later versions and what has to be settled first |
| `releasing.md` | The steps of a release, for the owner |
| `requirements-tracker.md` | Every request by version, with its state |
| `research-dns-tools.md` | Other DNS test tools compared with Resolvent, and the proposal for 3.1.0 |
| `resolver-sources.md` | Source and last check of every resolver address |
| `router-test.md` | My router: the hidden section, the network it tests, and how to use it |
| `signing.md` | The signing certificate and how a build is signed |
| `writing-allow.txt` | Texts that `tools/check_writing.py` flags and a person decided to keep |

## `docs/release-notes/`

| File | Purpose |
| --- | --- |
| `2.1.0.md` | Text of the release 2.1.0 on GitHub |
| `3.0.0.md` | Text of the release 3.0.0 on GitHub |

## `installer/`

| File | Purpose |
| --- | --- |
| `resolvent.iss` | Inno Setup builds the Windows installer from it |

## `packaging/fedora/`

| File | Purpose |
| --- | --- |
| `build.sh` | Builds the Fedora package on Fedora |
| `resolvent.spec` | Contents and requirements of the Fedora package |

## `packaging/linux/`

| File | Purpose |
| --- | --- |
| `build.sh` | Builds the archive for other Linux systems |
| `install.sh` | Part of the archive: adds Resolvent to the menu and removes it |
| `io.github.kapoyhimousername.Resolvent.desktop` | The menu entry on Linux. Its name is the app id of the window, and the dock finds the icon with it |

## `src/resolvent/`

The app. The engine parts run without a window.

| File | Purpose |
| --- | --- |
| `__init__.py` | Resolvent: a DNS resolver benchmark for Windows 11 and Linux |
| `__main__.py` | Allows python -m resolvent |
| `addresses.py` | Server addresses as people write them, one per line, turned into what Resolvent tests |
| `analyze.py` | Turn raw records into per-unit results |
| `cli.py` | Command-line entry point for Resolvent.exe |
| `config.py` | Configuration |
| `decide.py` | Compare runs, decide across runs, and import runs from Resolvent 1.2.0 |
| `dnsmsg.py` | DNS message building and answer classification |
| `headless.py` | A test without the window: Resolvent.exe --test |
| `htmlreport.py` | Report.html: the results of one test as one page, with the content of the Results page of the window and the numbers behind it |
| `identity.py` | Fixed identity values for Resolvent |
| `linnet.py` | What Linux knows about the current network, for winnet, wifi and safety |
| `netcheck.py` | What the current network lets through |
| `networks.py` | Which network this PC is on, and the networks Resolvent has seen before |
| `pacing.py` | Rate limits and backoff |
| `paths.py` | Where Resolvent keeps its files |
| `plan.py` | Turn a profile and your choices into units (resolver address x protocol) and per-round task lists, and estimate how long the run takes and how much data it uses |
| `providers.py` | Internet providers as families of networks (autonomous systems, ASNs) |
| `race.py` | Race simulation for devices that ask all their upstreams at once and use the first answer (SmartDNS) |
| `recommend.py` | Recommendations for each device, for devices that ask one server at a time and for those that ask all at once |
| `report.py` | Write a run's results |
| `runner.py` | Execute a plan within the budget and write the raw records |
| `safety.py` | Checks that run before a test: things on this PC that change DNS answers or timing |
| `scoring.py` | The score of each server, and how sure one test is about the difference between two servers |
| `selftest.py` | Built-in self-test, run with Resolvent.exe --self-test --out result.json |
| `servercheck.py` | 'Check what this server supports' |
| `session.py` | One test from start to finish: check the network, plan, run, analyze, and write the reports |
| `settingsrules.py` | What each setting may be set to, and the checks a change must pass before it is saved |
| `stats.py` | Small, dependency-free statistics with honest uncertainty |
| `transports.py` | DNS transports with honest timing |
| `wifi.py` | Wi-Fi details for the report: signal, band, channel, and link rate, through the Native Wifi API (wlanapi.dll) |
| `winnet.py` | What Windows knows about the current network, read through the IP Helper API (iphlpapi.dll) and the registry |
| `winshell.py` | Small Windows shell helpers called through ctypes |

## `src/resolvent/defaults/`

What the app ships with. Changes of a user lie in his settings folder.

| File | Purpose |
| --- | --- |
| `domains.toml` | The domain lists |
| `resolvent.toml` | Speed limits, scoring, test lengths and devices |
| `resolvers.toml` | The resolver catalog |
| `targets.toml` | Websites that are timed, and zones for uncached lookups |

## `src/resolvent/engine/`

| File | Purpose |
| --- | --- |
| `__init__.py` | The test engine |
| `link.py` | The link between the window process and the test engine process |
| `main.py` | Entry point of the engine process |

## `src/resolvent/gui/`

The Python side of the window.

| File | Purpose |
| --- | --- |
| `__init__.py` | The Resolvent window (PySide6) |
| `app.py` | Creates the application and the main window |
| `backdrop.py` | The Mica material, painted by Resolvent itself from the desktop wallpaper |
| `bridge.py` | The window's side of the engine link |
| `desktop.py` | One name for what the window needs from the desktop, on Windows (winfx.py) and on Linux (linuxfx.py) |
| `hands.py` | Hands for the checks: they press and type like a person, through the window |
| `layoutcheck.py` | Layout check of every page for cut, overlapping and escaping text, with a walk by keyboard and pictures on request |
| `linuxfx.py` | Linux desktop: animations, text size and contrast of the system, progress in the dock, notification, settings pages |
| `motion.py` | Motion for the window: the user's preference and the timing tokens, read in QML as motion |
| `sampledata.py` | Made-up test results for checking the window's layout and taking screenshots |
| `theme.py` | Colors and type for the window, taken from the approved mockup |
| `uitest.py` | The --ui-test command: a real test driven through the window, with real mouse and key events (hands.py) |
| `winfx.py` | Windows 11 window effects through DWM |

## `src/resolvent/gui/fonts/`

Fonts of the window. Made by `tools/make_fonts.py`.

| File | Purpose |
| --- | --- |
| `OFL-GoogleSansCode.txt` | License of the font |
| `OFL-GoogleSansFlex.txt` | License of the font |
| `ResolventCode-Regular.ttf` | Font Resolvent Code Regular |
| `ResolventCode-SemiBold.ttf` | Font Resolvent Code Semi Bold |
| `ResolventDisplay-Bold.ttf` | Font Resolvent Display Bold |
| `ResolventDisplay-ExtraBold.ttf` | Font Resolvent Display Extra Bold |
| `ResolventDisplay-SemiBold.ttf` | Font Resolvent Display Semi Bold |
| `ResolventSans-Bold.ttf` | Font Resolvent Sans Bold |
| `ResolventSans-Medium.ttf` | Font Resolvent Sans Medium |
| `ResolventSans-Regular.ttf` | Font Resolvent Sans Regular |
| `ResolventSans-SemiBold.ttf` | Font Resolvent Sans Semi Bold |

## `src/resolvent/gui/qml/`

The window itself, in QML.

| File | Purpose |
| --- | --- |
| `Main.qml` | The Resolvent window: sidebar, pages, the opening panel while the network is read, and the safety checks |
| `NetworkEditor.qml` | Edit the current network: its name, whether it is mobile data, and its peak hours |
| `OfflineDialog.qml` | After 10 minutes without internet during a test: a red pane of glass over the blurred window |
| `ResolverEditor.qml` | Add a resolver of your own, change one you added, or start from a copy of a built-in one |
| `SafetyChecks.qml` | The four safety confirmations before every test |
| `Sidebar.qml` | The sidebar: brand, pages, and the footer with the version and the author |
| `UnlockDialog.qml` | The PIN for the hidden section |

## `src/resolvent/gui/qml/ResolventStyle/`

| File | Purpose |
| --- | --- |
| `ToolTip.qml` | Resolvent's tooltip: the Basic tooltip on a rounded overlay surface with a soft shadow |
| `qmldir` | Makes the folder a style of Qt Quick Controls |

## `src/resolvent/gui/qml/pages/`

One file for each page.

| File | Purpose |
| --- | --- |
| `AboutPage.qml` | About: the logo beside the version, what the app is, and how to reach the author |
| `CompareView.qml` | Compare: pick two or more tests and see each resolver's score side by side |
| `DecisionView.qml` | The decision: per network, whether there are enough tests to change DNS, and what to pick |
| `ResultsPage.qml` | Past tests: a list on the left, the chosen test's results on the right (stacked on narrow windows) |
| `RouterPage.qml` | My router: the hidden section for the owner's network (docs/router-test.md) |
| `RunningPage.qml` | The test in progress: overall progress, a live board of the fastest resolvers so far, events, and Stop |
| `SettingsPage.qml` | The Settings page with its sections |
| `TestPage.qml` | The main screen: the network Resolvent found, what to test, and Start |

## `src/resolvent/gui/qml/pages/results/`

The cards of the Results page.

| File | Purpose |
| --- | --- |
| `ConsistencyCard.qml` | How steady each address was: the middle answer, the slow 10%, and the slowest 1% on one scale |
| `DecisionCard.qml` | The decision for one device over the counted tests |
| `DetailCard.qml` | What one server's score is made of (the bar adds up to the score), and everything else measured about it |
| `DevicesCard.qml` | What to set on each device for this test: the servers it can use, and the other choice (all from one company) where a device has it |
| `HeatmapCard.qml` | Name by name: the middle answer time of each name for the best addresses |
| `HeroCard.qml` | The answer first, on the page's feature card |
| `NotesCard.qml` | Two cards: servers that were not ranked, and notes on the result |
| `ProtocolsCard.qml` | The best address of each protocol side by side (what each kind of device could get), and how fast the websites opened at the addresses the best resolvers gave |
| `RankingCard.qml` | The ranking: each resolver address with its score and 95% range on one scale |
| `TableCard.qml` | Every server and its main numbers in one table: sort by any column, and copy it into a spreadsheet |
| `TimelineCard.qml` | How answer times moved during the test, for the best few resolvers and your network's DNS |

## `src/resolvent/gui/qml/pages/router/`

The parts of My router.

| File | Purpose |
| --- | --- |
| `DayStrip.qml` | A line for the next 24 hours: the planned test from now, and the times at which a test waits |
| `RouterCard.qml` | The router's state above its test |
| `RouterSetup.qml` | The setup in two steps |

## `src/resolvent/gui/qml/pages/settings/`

The sections of Settings.

| File | Purpose |
| --- | --- |
| `DevicesSection.qml` | The devices the verdicts are written for: what each can use (protocols, how many servers, filtering) and the servers it uses now |
| `LimitsSection.qml` | Speed limits, the Custom test length, and how tests are scored |
| `LookSection.qml` | The color theme, motion, and the folders Resolvent saves to |
| `NamesSection.qml` | The lists of names a test looks up |
| `ResolversSection.qml` | Every resolver: what it is, its servers written one per line, and what you can do with it |
| `WebsitesSection.qml` | The websites that a test times, and the zones for uncached lookups |

## `src/resolvent/gui/qml/pages/test/`

The parts of the Test page. My router uses them too.

| File | Purpose |
| --- | --- |
| `LengthTiles.qml` | The four test lengths as tiles, and the Custom length under them |
| `NetworkCard.qml` | The network this PC is on: its name, the way a lookup takes, and what needs attention before a test |
| `PrepareButtons.qml` | Shortcuts to the settings of the system that matter before a test |
| `ResolverPicker.qml` | The list of resolvers with a box to find one |
| `StartBar.qml` | The same as StartPanel for a window without room beside the page: a bar of glass that floats over it |
| `StartPanel.qml` | The panel beside the Test page: a scope with the length of the test in its middle, what it sends, and Start |

## `src/resolvent/gui/qml/parts/`

Shared parts. Look here before you draw something new.

| File | Purpose |
| --- | --- |
| `Bar.qml` | The scroll bar: thin at rest, wider under the pointer |
| `Btn.qml` | A button. accent: the primary action (one per screen), a lit gradient with a bright top rim and a soft accent glow |
| `BtnRow.qml` | A row of buttons that wraps onto more lines when the window is narrow, so no button is ever pushed out of its card. end |
| `Bubble.qml` | The reminder: a small drop of glass with a smaller one under it, like a thought |
| `Card.qml` | A glass card. level 2 is a standard card, level 3 the one feature card of a screen (stronger rim, accent wash, larger padding, an outline of its own) |
| `CheckChip.qml` | A choice chip: a title, an optional second line, and a check mark when chosen |
| `Choice.qml` | A drop-down list in the window's style |
| `Clip.qml` | Text that wraps to up to four lines when there is no room on one (lines |
| `CountUp.qml` | A number that counts to its value |
| `DecoEcho.qml` | An echo: two rings that spread once from a point and fade, marking an arrival (a test finished, the pick found, a save done) |
| `DecoField.qml` | A quiet instrument surface |
| `DialogSurface.qml` | The surface of a dialog or panel that floats over the window (level 4) |
| `Field.qml` | A one-line field with its name above it |
| `FindBox.qml` | A one-line box to find something in a list |
| `FloatGlass.qml` | A pane of liquid glass that floats over the content: it shows what lies below it, blurred and bent at the edge |
| `FocusRing.qml` | The keyboard focus ring: drawn around a control while it has focus from the keyboard (Tab), as Windows does, and never for mouse clicks |
| `Fold.qml` | One line of a settings list: an icon, a title, what is chosen now, and a chevron |
| `GlassDialog.qml` | A dialog of liquid glass over the blurred window. behind is the item it lies over |
| `GlassSurface.qml` | The glass of a card or a raised control: shadow, fill, light, and rim |
| `Glyph.qml` | One icon from icons.js, by name |
| `Heading.qml` | A card heading: a small eyebrow line above the title, and an optional help button on the right |
| `Help.qml` | The "?" button |
| `LightField.qml` | The light behind the glass: a few large, soft pools of the brand colors on the content sheet |
| `LineChart.qml` | A line chart on one axis |
| `LineChecks.qml` | What each line of a TextBox means, or why it cannot be used |
| `LiveTile.qml` | A live tile, after the tiles of Windows Phone and Windows 8 to 10 |
| `Logo.qml` | The Resolvent logo, decoded at the exact physical size for this screen's scaling, so it stays sharp at any scaling. kind "icon" |
| `MainButton.qml` | The one main button of a page: larger than the others |
| `Meter.qml` | A progress bar in the theme's colors, filled with a blue to cyan light |
| `NavItem.qml` | One entry in the sidebar |
| `Notice.qml` | A short note on a card that needs attention, with an optional button |
| `NumField.qml` | A number with its label, the range it may take, and the reason when the typed value is outside it |
| `Page.qml` | A page that scrolls: one wheel handler (Wheel.qml), a slim scroll bar, and no bounce at the ends |
| `Para.qml` | Body text that wraps to the width of its column, and to about 80 characters at most |
| `PathDiagram.qml` | The way a DNS query leaves this PC: the PC and its connection, the router, the internet provider, and the DNS servers the network hands out |
| `ProgressRing.qml` | A ring that fills toward a goal, split into one segment per needed item (tests at peak, days), like an activity ring |
| `Radar.qml` | The radar scope behind the hero card, the decision cards, the running gauge and the opening panel |
| `ResolverRow.qml` | One resolver in the list: check box, name, operator, its protocols, and whether it filters |
| `Seg.qml` | A segmented switch: one choice out of a few, shown side by side on a recessed track (wraps on a narrow window) |
| `SegDots.qml` | Segments in a row: filled for each test that counts, hollow for the rest (evidence and wins) |
| `Shimmer.qml` | A line of text over which a band of light runs from time to time while run is on |
| `Swap.qml` | The transition when a page, a section or a view changes |
| `Tag.qml` | A small label chip. tone: acc, cy, ok, warn, bad, mute |
| `TextBox.qml` | A box for several lines of text (server addresses, names), with a border that turns red when a line has an error |
| `Ticks.qml` | Bearing ticks: a short ruler of hairlines that fades to the right, with a taller tick every fourth |
| `Tip.qml` | A tooltip for an item that is not a control |
| `Wheel.qml` | The mouse wheel for one scrolling area |
| `icons.js` | Resolvent's own icons as line drawings |

## `src/resolvent/gui/qml/shaders/`

| File | Purpose |
| --- | --- |
| `pane.frag` | Shader of the floating glass |
| `pane.frag.qsb` | Made from `pane.frag` by `tools/build_shaders.py` |

## `src/resolvent/reportkit/fonts/`

Fonts of the report, cut to the characters it needs.

| File | Purpose |
| --- | --- |
| `OFL-GoogleSansCode.txt` | License of the font |
| `OFL-GoogleSansFlex.txt` | License of the font |
| `code-400.woff2` | Font code 400 |
| `display-700.woff2` | Font display 700 |
| `sans-400.woff2` | Font sans 400 |
| `sans-600.woff2` | Font sans 600 |

## `src/resolvent/reportkit/`

What `htmlreport.py` puts into every report.

| File | Purpose |
| --- | --- |
| `logo.png` | Logo in the report |
| `report.css` | Look of `report.html` |
| `report.js` | Behavior of `report.html`: theme, menu, sorting |

## `src/resolvent/router/`

The engine side of My router.

| File | Purpose |
| --- | --- |
| `__init__.py` | My router: the hidden section that tests the owner's network behind his OpenWrt router (docs/router-test.md) |
| `facts.py` | What the router's own settings say, read from the output of the fixed commands in link.py |
| `gate.py` | The PIN that opens the section |
| `guard.py` | Watches the router while a test runs, and lets the test wait when the router is not in its normal state |
| `link.py` | The connection to the router: SSH with a pinned host key, and AdGuard Home's web interface |
| `overlay.py` | The test catalog of the owner's network: the built-in one, with what the router's settings say laid over it |
| `schedule.py` | Times at which a test should not run: the router's cron jobs that matter, and the modem's power cut |
| `section.py` | The commands of the engine for the hidden section "My router" |
| `vault.py` | Where the setup of the section is kept |

## `tests/`

Run them with `python -m pytest`.

| File | Purpose |
| --- | --- |
| `__init__.py` | Makes the tests a package, so they can share helpers |
| `conftest.py` | Settings and fixtures for all tests |
| `recount.py` | A second opinion on every number: computes the results of a test again from its raw records |
| `router_engine.py` | The engine for tests/test_router_window.py: the real one, with the made-up router's port, a PIN of the test, and a password store in a file |
| `test_addresses.py` | The server address lines of the resolver editor: what each accepted form means, and the errors |
| `test_app_and_engine.py` | The command line, the engine link, the window, and the self-test work from source |
| `test_audit_fixes.py` | Fixes from the 2026-12-09 logic audit: each test names the finding it covers |
| `test_backdrop.py` | The Mica picture Resolvent builds from the wallpaper (gui/backdrop.py) |
| `test_engine_run.py` | Whole tests against the fake network: plan, run, analyze, and report, over all six protocols |
| `test_fakenet.py` | The fake network answers correctly over all six protocols and applies each behavior |
| `test_files.py` | This page against the repository |
| `test_identity_and_assets.py` | Identity values agree everywhere, and the shipped icon and images are what the plan requires |
| `test_judging.py` | The judging rules carried over from Resolvent 1.2.0: back-off, the race simulation, the retry after a dropped connection, and the statistics helpers |
| `test_layoutcheck.py` | The layout checker must catch the faults it is meant to catch, and pass layouts that are fine |
| `test_linux_network.py` | The Linux side of the network details, with the output of real tools and with missing or broken ones |
| `test_lists.py` | The built-in lists: nothing doubled, every address well formed, and the promises of docs/decisions.md kept |
| `test_method.py` | How tests are measured and scored since 2.1.0 |
| `test_netcheck.py` | Redirected DNS, blocked protocols and IPv6 that leads nowhere, with a made-up network |
| `test_outage.py` | The internet goes away during a test: the test waits, asks the lost lookups again and goes on |
| `test_results_views.py` | What the redesigned Results, Compare and Decide views and report.html read from the summaries |
| `test_router.py` | The hidden section for the owner's router |
| `test_router_window.py` | My router through the window, the way the owner uses it |
| `test_servercheck.py` | 'Check what this server supports' against the fake network |
| `test_shared_cache.py` | The shared-cache check |
| `test_transports.py` | The engine's transports against the fake network: every protocol, retries, and error classes |
| `test_truth.py` | Whole tests against servers whose true behavior is known |
| `test_windows_detection.py` | Network detection, safety checks, and change notices |

## `tests/fakenet/`

Made-up DNS servers for the tests.

| File | Purpose |
| --- | --- |
| `__init__.py` | A fake network for tests: scripted resolvers over every protocol Resolvent supports |
| `behavior.py` | What a fake resolver does with each query |
| `certs.py` | Test certificates for the fake resolvers |
| `servers.py` | Fake resolvers that answer over UDP, TCP, DoT, DoH, DoH3, and DoQ on 127.0.0.1 |

## `tools/`

| File | Purpose |
| --- | --- |
| `build_resources.py` | Compile the app's icons and brand images into a Qt resource module |
| `build_shaders.py` | Compile the shaders of the window (gui/qml/shaders) |
| `check_all.py` | Run every check that CI runs before the build, and stop at the first that fails |
| `check_exe.py` | Check the built Resolvent.exe before it is packaged |
| `check_ignored.py` | Fail when git ignores any file that is not a known build output or secret |
| `check_network.py` | Print what the network checks of netcheck.py see on this line: the raw answers, not only the verdict |
| `check_writing.py` | Check the texts a person reads against docs/WRITING.md |
| `click_check.py` | Uses the installed app the way a person does: from outside, with the mouse of the system |
| `desktop_shots.py` | Real desktop screenshots of the installed app on a Windows runner |
| `make_fonts.py` | Make the font files of the window and of report.html from the two variable fonts in assets/fonts |
| `make_installer_images.py` | Make the installer's wizard images from the brand images (requirement R28) |
| `make_resolvent_ico.py` | Makes `Resolvent.ico` and the PNG icons from the source picture |
| `make_version_file.py` | Write build/version_info.txt, the version resource PyInstaller embeds in Resolvent.exe |
| `resolver_candidates.toml` | Resolvers that were tried and are not in the catalog |
| `verify_domains.py` | Look up every name of the built-in domain lists with four large resolvers, and list the names that no longer work |
| `verify_resolvers.py` | Ask every resolver of the catalog, and the candidates in resolver_candidates.toml, over every protocol they may offer |

## `tools/signing/`

PowerShell scripts for the owner.

| File | Purpose |
| --- | --- |
| `New-SigningCertificate.ps1` | Creates the signing certificate, once, on the owner's PC |
| `Sign-File.ps1` | Signs one file. `Sign-Release.ps1` and Inno Setup call it |
| `Sign-Release.ps1` | Signs a build and makes the signed installer, on the owner's PC |
