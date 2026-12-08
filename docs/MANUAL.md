# Resolvent 2.0 user manual

Resolvent measures DNS resolvers from the network your PC is on, and tells you which ones to set on your router, phones, and PCs. This manual follows the order you use the app in: install it, open it, set up a test, pass the safety checks, read the results, and decide.

Resolvent 2.0 is still in development. This manual describes what the current build on the `dev` branch does. Sections are added as features land.

## 1. Install Resolvent

You need Windows 11 (64-bit).

1. Run `Resolvent-2.0.0-win-x64-setup.exe`.
2. Development builds are not signed yet. If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.
3. The installer asks who Resolvent is for. Keep **Only for me** unless other Windows accounts on this PC need it. "Only for me" needs no administrator rights.
4. Finish the installer. Resolvent appears in the Start menu as **Resolvent**.

To remove Resolvent, open Settings > Apps > Installed apps, find **Resolvent**, and choose **Uninstall**. Your results in `Documents\Resolvent` and your settings in `%APPDATA%\Resolvent` stay on the PC. Delete those two folders yourself if you want them gone.

## 2. The first start

When Resolvent opens, it reads your network before anything else. A panel in the middle of the window says "Reading your network" while it:

- starts its test engine (a second Resolvent process, with no window),
- loads the resolver list,
- finds your router, the DNS servers Windows uses, the ones your network hands out, your internet provider, and the nearest Cloudflare site.

This takes a few seconds. If the panel says "Resolvent could not start", the message under it says why. Close Resolvent and open it again. If it happens again, send the message.

**Location access.** Since Windows 11 24H2, Windows shares Wi-Fi details (signal, channel, band) only with apps that may use your location. The first time Resolvent reads them, Windows may ask. Allowing it is optional: the details help explain slow results, but they never change a score. If you said no, the Wi-Fi card on the Test page has an **Open Location settings** button. There, turn on **Let desktop apps access your location**.

Resolvent follows the Windows light or dark mode, the display scaling, and the text size from Settings > Accessibility > Text size. With transparency effects on (Settings > Personalization > Colors), the window background is Mica: a soft tint taken from your desktop wallpaper, which shifts as you move the window. Like Windows' own Mica, it shows the wallpaper's colors, not its shapes, and it turns into a plain color while another window is active, while transparency effects are off, and while Battery Saver is on.

## 3. The Test page

The Test page has, from top to bottom, everything you need to set up one test.

### Current network

The first card names the network, shows whether IPv6 works and the nearest Cloudflare site, and draws the path a DNS query takes: this PC and its connection (Wi-Fi, cable, or mobile data), the router (its address and hardware address), the internet provider, and the DNS servers the network hands out. Hover over a box for what it means.

- **Scan again** reads the network again. Resolvent also notices by itself when Windows reports a change, for example when you switch Wi-Fi networks.
- **Edit this network** opens a dialog with three settings:
  - **Name:** how this network appears in results and comparisons, for example "PLDT Deco".
  - **Type:** "Home or office", or "Mobile data". Mobile data tests run at a lighter pace, and the card shows how much data the chosen test uses.
  - **Peak hours:** when most people on your provider are online. The default is 7 pm to 11 pm. Resolvent uses these hours to sort tests into peak and off-peak for the decision (section 6).

Resolvent recognizes a network by its router's hardware (MAC) address and its internet provider, so a name you give is kept the next time you connect. It never goes by the router's address alone: two networks can use the same addresses (for example 192.168.254.1 on both the PLDT Deco and the Converge Flint 2) and still stay apart.

**The Converge network with the Flint 2 router is locked.** The card says so, and testing stays off there. Its DNS is tested with the Linux tool on the ThinkBook instead. Every other network can be tested. In the rare case that Windows could not read the router's hardware address and the provider lookup also failed, a network at the Flint 2's address stays locked too, because Resolvent cannot tell the two apart. **Scan again** after a moment usually fixes that.

### DNS on this PC

If you typed DNS servers into Windows (Settings > Network & internet > your network > DNS server assignment), this card says which ones Windows uses, and which ones the network hands out. A router often hands out its own address, but it can be set to hand out other servers instead, and then those are what your devices use.

Resolvent sends every test query straight to each resolver, so your Windows DNS setting does not change any result. The servers the network hands out are tested as **This network's DNS**, because that is what your other devices use. For example, on a Deco that hands out AdGuard DNS (94.140.14.49 and 94.140.14.59), "This network's DNS" means those two servers, even on a PC where you typed 8.8.4.4 and 1.1.1.1.

### Wi-Fi signal

On Wi-Fi, this card shows the signal strength, band, channel, and Wi-Fi standard. A weak signal makes every resolver look slower. If the signal is weak, move closer to the router or use a cable for the test.

### Test settings

**Test length.** Each tile shows the estimated time for the resolvers and protocols you picked.

| Length | What it does | When to use it |
| --- | --- | --- |
| Quick | A short look at the resolvers you picked | A first impression. Too short to decide on. |
| Standard | Every resolver, enough lookups for a clear ranking | The length to decide with (section 6) |
| Thorough | Every popular name and every address of each resolver | When Standard tests are too close to call |
| Overnight | A short round every hour for 8 hours | To see how resolvers change through the night |

With the 12 default resolvers over UDP and DoH on IPv4, Quick takes about 4 minutes, Standard about 11, and Thorough about 22. The tiles always show the estimate for your own choices.

These four lengths never change, so tests of one length can always be compared. Under them is **Custom**, a length you set yourself in Settings (section 7). Custom tests show on the Results page and can be compared, but Decide does not count them, because their length can change from test to test. **Set up Custom** (or **Change Custom**) opens that part of Settings.

**Protocols.** Pick the ways of asking DNS that you want to compare:

- **UDP** and **TCP** (port 53): plain DNS, what most routers and devices use by default.
- **DoT** (DNS over TLS, port 853): Android's "Private DNS".
- **DoH** (DNS over HTTPS, port 443): browsers, Windows encrypted DNS, iPhone profiles.
- **DoH3** (DoH over HTTP/3, UDP port 443) and **DoQ** (DNS over QUIC, UDP port 853): newer encrypted protocols.

If a network blocks a protocol (some routers refuse DoT or block QUIC on purpose), Resolvent marks it as blocked by this network. A blocked protocol never counts against a resolver.

**Internet protocol.** IPv4 only, IPv6 only, or both. The IPv6 choices are off when the network has no IPv6.

### Resolvers to test

The list shows every resolver Resolvent knows. Click a resolver to add it to the test or remove it. **Select the defaults** picks the recommended 12, and **Select none** clears the list. Tags mark resolvers that filter (malware, family, or ads). Hover over a resolver for notes about it.

"This network's DNS" is always worth testing: it is the line to beat. If the network hands out a server that is also in the list (a router set to hand out 1.1.1.1, for example), that server is tested once, under its own name, so it is not asked twice as often.

To add your own resolvers or hide ones you never use, see section 7.

### For a fair test

Anything else that uses the network or the PC during a test makes every resolver look slower at random moments. Before you start:

- Keep the PC awake and plugged in. **Power and sleep** opens the page where you set sleep to Never while plugged in (needed for Overnight tests).
- Pause downloads and updates. **Windows Update** opens the page with **Pause updates**.
- Close apps that stream, sync, or download. **Task Manager** opens it: on the Processes tab, the Network column shows which apps use the network.
- **Wi-Fi settings** (or **Ethernet settings**), **Network adapters**, **VPN**, and **Windows Security** open the matching Windows pages.

None of these buttons changes anything by itself.

### Start the test

The last card sums up the test: the time, the number of queries, the number of resolver addresses, and the data it uses. **Start the test** opens the safety checks.

## 4. The four safety checks

Before every test, Resolvent asks you to confirm four things, one at a time. Each one has its own check box, and **Continue** stays off until you tick it. Each step shows what Resolvent found running on this PC. Resolvent cannot see every app, so check yourself as well.

1. **Turn off antivirus web protection** (shown in red, because it changes encrypted results the most). Web protection can open each encrypted connection to inspect it. That adds delay to DoH, DoT, and DoQ, and it can change which resolvers look fastest. Turn it off for the length of the test.
   - With Bitdefender: open Bitdefender, click **Protection**, click **Settings** in the Online Threat Prevention panel, and turn off **Encrypted web scan**. Turn it on again after the test.
   - Resolvent also checks the certificates of 1.1.1.1, 8.8.8.8, and 9.9.9.9. If something on the PC or network decrypts HTTPS, a red box names the certificate's issuer, and **Continue** stays locked until that stops. **Check again** repeats the check after you change the setting.
2. **Disconnect from any VPN.** A VPN sends DNS through another network, so the results would describe that network.
3. **Pause ad blockers and network filters** that work on the whole PC. Browser extensions do not matter.
4. **Close DNS apps**, such as a local DNS server or a DNS changer.

After the fourth check, **Start the test** begins the test.

## 5. While a test runs

The Test item in the sidebar shows the running test:

- **The gauge:** a radar dial with the time so far against the expected length, for example "6:12 of 15:00", and the minutes left. The arc and the tick marks fill as the test goes. The dots on the dial are the fastest resolvers so far: nearer the center is faster.
- **Four numbers** beside the gauge: **Lookups** sent so far out of the number planned, **Failed** lookups, **Time set aside** (moments when the PC paused or most resolvers failed at once, with the router ping under it), and **Pace** (lookups per second, kept under the speed limits in Settings).
- **So far:** the typical answer time of each resolver while the test runs. The final ranking counts more than this (failures, slow answers, and how near each answer points), so it can differ.
- **What happened:** pauses and other events. For example, Resolvent pauses a resolver for 60 seconds when too many of its lookups fail within 30 seconds, which usually means the resolver is limiting how fast it answers.

Resolvent pings your router once a second during the test. When the ping jumps (for example when the microwave disturbs the Wi-Fi), Resolvent sets that moment aside for every resolver equally.

**Stop the test** ends the test early. The results then cover what was measured.

When the test ends, the page says so, with **Open the results**. If you were working in another window, Resolvent's taskbar button flashes. While a test runs, the taskbar button also shows its progress. **If you turned off web protection, turn it on again now.**

## 6. Results

The Results page has three views: **One test**, **Compare**, and **Decide**.

### One test

On the left (or at the top on a narrow window) is the list of your tests, newest first. Click one to see it. The cards read from top to bottom, the answer first:

- **Best for this network.** The best resolver address, with two bars: its score against your network's own DNS (the baseline, usually the router). Under them, how much faster or slower per everyday lookup, for example "−11 ms per everyday lookup compared with your network's DNS (14% faster)". **Evidence for a change** shows, as segments, in how many of the four deciding tests (section "Decide") this resolver was tied with the best, and what to run next. Tags mark a **warm cache** (the test started within 6 hours of the previous test on this network, so the router may still have held answers, which flatters your network's DNS), the internet provider, and the length and time of day. The translucent radar behind the card places the ten best addresses by speed: nearer the center is faster.
- **What this test found:** the headline, naming the best single server and anything that should not be used, with the reason.
- **What this test says to set** gives one card per device (section 7, Devices). Each card uses only what that device supports. When a device takes two or more servers, the card offers two choices:
  - **Different companies** (the default): if one company has an outage, the other still answers.
  - **Same company**: the best company's servers only. They send you to the same content servers whichever one answers, but one outage takes them all down.
- **Score per resolver address.** The score is the average wait for one everyday lookup, in milliseconds, plus a cost for failed lookups and for answers that point farther away than the best answer. **Lower is better.** The shaded bar is the 95% range, the upright mark the score, and the thin line your network's DNS. Bold rows are **tied with the best**: the test cannot tell them apart. Filter by protocol (All, UDP, DoT, DoH and so on) and sort by score, name, or protocol. Click a row for its details.
- **Details** of the picked address: its score split into its three parts (everyday wait, failed lookups, farther answers) as one bar, then every other number: the middle, slow 10% and slowest 1% answers for names people visit, cached names, names no cache holds, new connections, the share answered correctly, failures by kind, reconnections, set-aside lookups, farther answers, websites over HTTPS, and any shared-cache correction.
- **Answer times during the test:** a line chart of the three best addresses and your network's DNS, with the router ping on its own chart below. Shaded slices were set aside for every resolver alike. Hover for the values at a moment.
- **Steady or jumpy:** for each of the ten best, the middle answer, the slow 10%, and the slowest 1% on one scale. Shorter is steadier.
- **The best of each protocol:** what each kind of device can get, and how fast websites opened at the addresses the best resolvers gave.
- **Which sites each resolver is slow for:** a grid of names against the best five addresses and your network's DNS. Darker cells are slower than the fastest address for that name. Hover a cell for the numbers. **Show more names** adds 50 at a time.
- **Table of every address:** every address and its main numbers. Click a column title to sort, and **Copy as a table** to paste into Excel or Google Sheets.
- **Left out, and other things to know:** addresses not ranked and why, names that got no address from any resolver (left out of every score), the shared-cache check (when addresses of one company answer later lookups from a cache the first one filled, the difference is measured and added back), moments set aside, and the events of the test.
- **Open the report** opens the test as one page in your browser, with the same content, to read, print, or send. It works offline and follows the browser's light or dark mode. Printing opens every details section. **Open the test folder** opens the test's files (section 8).

While a test is shown, the window's title names it, for example "PLDT Deco, 3 Dec 20:15 - Resolvent".

### Compare

Pick two or more tests, or **Pick the tests Decide counts** (the Standard and Thorough tests of the newest test's network).

- **Before you compare** says whether the tests are from one network, and names the provider. Philippine providers move a line between their own numbers (ASNs) and change its public address often, so one home can show a different number from test to test. Resolvent tells networks apart by the router, the Wi-Fi name, and the provider, not by that number. The card also lists tests with a **warm cache** and tests Decide does not count (Quick, Overnight, Custom, imported, or stopped early).
- **Scores from test to test:** a line for each of the four best resolvers and your network's DNS, oldest test on the left.
- **Peak against off-peak:** each resolver's average score at peak and off-peak, side by side.
- **Score per resolver:** one row per resolver address and one column per test. Each cell shows the score and rank, highlighted when tied with the best. The row name ends with the rank change from the first test to the last, for example "#3 → #1". "Not ranked" shows the reason when you hover over it. With many tests, the table scrolls sideways.

### Decide

A single test can be lucky. Resolvent recommends changing your DNS only after enough Standard or Thorough tests on the same network:

- **2 tests at peak** (inside the network's peak hours),
- **2 tests off-peak**,
- on **at least 2 different days**.

A resolver is recommended when it was tied with the best in at least 3 of every 4 of those tests and passed every one of them. For each network the view shows:

- three tiles with how many tests you have and how many are needed, the verdict, and **Next**: the test to run next.
- **A decision card for each device**, for example "DECISION FOR TP-LINK DECO XE75 PRO: Change to Cloudflare [UDP 1.1.1.1] and Google Public DNS [UDP 8.8.8.8]". **Won N of N tests** shows as segments (a test counts as won when the first pick was tied with the best the device could use). Under it, how much faster or slower than your network's DNS the pick was on average and in every test, for example "−9 ms compared with your network's DNS on average, and between −7 and −11 ms in every test". When you add the servers a device uses now (Settings, Devices), the card can say **Keep what it uses now**.
- notes on warm-cache tests, the provider, and the tests not counted.
- **Test by test:** a grid of resolvers against the counted tests (P for peak, O for off-peak, * for a warm cache). Green cells were tied with the best, gray ranked but slower, red not ranked. The number is the rank.
- how often each resolver was tied with the best.

Quick, Overnight and Custom tests, tests stopped early, and imported 1.2.0 tests do not count toward a decision. You can still compare them.

A good plan for one network: run a Standard test one evening at peak and one the next morning, then repeat on another day. Leave at least 6 hours after a test before the next one on the same network, so the router's cache has emptied.

### Import results from Resolvent 1.2.0

**Import 1.2.0 results** (under the list of tests, or under "Choose another test" in a narrow window) opens a folder picker. Choose the folder that holds the 1.2.0 run folders (each run folder has `run.json` and `raw.jsonl`), or a single run folder. Resolvent copies them to `Documents\Resolvent\imported` and analyzes them again with the 2.0 rules. The originals are not changed, and imported tests can only be viewed. A note says how many tests were imported and why any were skipped (for example "already imported").

## 7. Settings

Settings has six sections, chosen at the top. Every form is checked as you type: a field with a problem turns red and says why, and the Save button stays off until everything is right. Resolvent checks again before it writes anything. Your changes go to the settings folder (section 8), and **Put back** buttons return a part to how it came.

**Resolvers.** Every resolver, built in or yours, with its protocols and filtering. **Find a resolver** filters the list.

- **Show the servers** lists a resolver's servers, one per line, as the editor shows them.
- **Hide** leaves a resolver out of the Test page and out of tests. **Show** brings it back. This network's DNS cannot be hidden, because it is the line to beat.
- **Make a copy** starts a resolver of your own from a built-in one. To change a built-in resolver, change your copy, so earlier tests of the built-in one stay comparable.
- **Add a resolver** opens the editor:
  1. **Name** and **Company or operator.** Give your resolvers of one company the same operator, because addresses of one operator are checked together for a shared cache.
  2. **Servers, one per line**, written the way AdGuard Home and most DNS tools take them. **Show the examples** lists every form, and clicking one adds it:

     | Line | Means |
     | --- | --- |
     | `94.140.14.140` | Plain DNS over UDP and TCP, port 53. Every plain DNS server takes both (RFC 7766). |
     | `2a10:50c0::1:ff` | The same for IPv6 |
     | `94.140.14.140:5353` or `[2a10:50c0::1:ff]:5353` | Another port. An IPv6 address with a port goes in brackets. |
     | `udp://94.140.14.140`, `tcp://...` | Plain DNS over UDP only, or TCP only |
     | `tls://dns.adguard-dns.com` | DNS over TLS (DoT), port 853 |
     | `https://dns.adguard-dns.com/dns-query` | DNS over HTTPS (DoH), port 443. The path is part of the address. |
     | `h3://dns.adguard-dns.com/dns-query` | DoH over HTTP/3 only (DoH3) |
     | `quic://dns.adguard-dns.com` | DNS over QUIC (DoQ), port 853 |
     | `sdns://...` | A DNS stamp for plain DNS, DoT, DoH or DoQ. DNSCrypt and relay stamps are not tested. |
     | `# a note` | Ignored, like blank lines |

     Each line is explained under the box, or marked in red with the reason, for example a routing rule such as `[/example.local/]1.2.3.4` (it sends some names to a server, it is not a server), two servers on one line, a bad port, or encrypted DNS written with an address only (`tls://1.1.1.1`: encrypted DNS needs the server's name, to check its certificate). A name instead of an address is looked up when a test starts.
  3. **Which protocols should I add?** Only the ones the server offers. **Check what this server supports** sends one lookup over each of the six protocols to the server you wrote and shows which answered, and how fast. **Add the protocols that answered** adds a line for each.
  4. **Fixed addresses for server names** (optional): a name and its addresses on one line, for example `dns.quad9.net 9.9.9.9 149.112.112.112`. A test then connects to those addresses instead of looking the name up, as the built-in resolvers do.
  5. **Filtering:** none, malware, family, or ads.
- Your own resolvers have **Change** and **Remove**. If you changed a built-in resolver in the settings file, **Undo my change** restores the built-in one.

**Names.** The lists of names a test looks up. **Edit** opens a list: one name per line. A pasted site address keeps only its name (`https://www.example.com/page` becomes `www.example.com`), capitals and a trailing dot are fixed, and names in other scripts are written for DNS. Lines that are not names are marked in red, and repeats are noted. **Clean up** rewrites the box as it will be saved. **Use in every test** puts a list in every test (otherwise only when picked), and **Names that resolvers route** marks names whose answers depend on where you ask from. Names that got no address from any resolver in your last five tests are marked, and **Take out the names that got no address** removes them. **Add a list** makes a list of your own. **Put back the built-in list** or **Remove the list** undoes your version.

**Websites.** The website files a test times over HTTPS at the address each resolver gave (up to 40, each starting with https://, **Light** for a small request only), and the zones used for names no cache holds (up to 20 domains, with what a missing name returns there: no such name, or no records).

**Devices.** The devices the verdicts are written for: the protocols each can use, how many servers it takes, how many different companies among them, whether it asks one server at a time or all at once, the filtering it may get, and **the servers it uses now**, picked from the resolver list. With the current servers known, Decide can tell you to keep them.

**Limits and scoring.**

- **Speed limits**, for home internet and for mobile data and hotspots: lookups per second in total, to one resolver address, for names no cache holds, and connections per second to the answer addresses. Each can go down as far as a test can still finish (0.5 per second in total, 0.1 to one address), and up by at most 20% over the approved values (home: 12 in total and 2.4 to one address, mobile: 6 and 1.2), so a test never loads a resolver or your network much more than agreed. One address can never get more than the total. Lower limits make a test take longer.
- **Custom** test length: names per round, repeat asks, names no cache holds, lookups on a new connection, rounds and the minutes between them, the lists of names, and whether to check answers and time websites. **Add Custom to the Test page** saves it. **Remove Custom** takes it off the Test page. Its tests stay on the Results page.
- **Scoring:** the share of the score from names people visit, the lowest share of correct answers to be ranked, what a failed lookup costs, and the fewest timed lookups to be ranked. When you change them, every test is judged again by the new values the next time you open it, so all tests are ranked by the same rules. Changing the devices does the same.

**Look and files.** **Theme:** Automatic follows the Windows light or dark mode. Light and Dark keep one look. **Open the Windows color settings** opens Settings > Personalization > Colors. Buttons open the results folder and the settings folder (section 8).

## 8. Where Resolvent keeps your files

| What | Where |
| --- | --- |
| Test results, one folder per test | `Documents\Resolvent\runs` |
| Imported 1.2.0 tests | `Documents\Resolvent\imported` |
| Your settings, resolvers, names, and named networks | `%APPDATA%\Resolvent` |
| Window size and theme | `%APPDATA%\Resolvent\window.json` |
| Errors from the test engine (this start and the one before) | `%APPDATA%\Resolvent\engine.log` and `engine.old.log` |

Each test folder holds:

| File | Contents |
| --- | --- |
| `run.json` | What was tested and how: settings, plan, network, safety checks, and the outcome |
| `raw.jsonl` | One line per DNS query |
| `probes.jsonl` | Answer-address probes, router pings, app lag, traffic, and events |
| `summary.json` | The analysis: scores, ranges, ranking, device picks, and local conditions |
| `results.csv` | One row per resolver address and protocol, for spreadsheets |
| `summary.txt` | The results as plain text |
| `report.html` | The results as one page for a browser |

The settings folder holds only your changes. The built-in lists ship inside the app, so an update can improve them without overwriting your changes.

## 9. Running a test from PowerShell

The installed app can run a test without the window. It runs the same checks first, and it refuses to start on the locked network or when something decrypts HTTPS.

```powershell
$exe = "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe"
Start-Process $exe -ArgumentList '--test','--profile','standard','--out',"$HOME\rv-test.json",'--log',"$HOME\rv-test.log" -Wait
Get-Content "$HOME\rv-test.log"
```

| Option | Values |
| --- | --- |
| `--profile` | `quick`, `standard`, `thorough`, `overnight` |
| `--resolvers` | `default`, `all`, or resolver ids separated by commas, for example `cloudflare,google` |
| `--protocols` | `udp`, `tcp`, `dot`, `doh`, `doh3`, `doq`, separated by commas |
| `--family` | `auto`, `ipv4`, `ipv6`, `both` |
| `--budget` | `household` or `mobile` (the lighter pace) |

Exit code 0 means the test finished, 1 means it failed, and 3 means a check refused it (no network, the locked network, or HTTPS interception). Results go to `Documents\Resolvent\runs`, like tests from the window.

## 10. When something goes wrong

| What you see | What to do |
| --- | --- |
| "Resolvent could not start" | Close Resolvent and open it again. If it happens again, send the message on the panel. |
| The Wi-Fi card asks for location access | Optional. Use **Open Location settings** and turn on **Let desktop apps access your location**. |
| A red box in safety check 1 names a certificate issuer | Your antivirus or network decrypts HTTPS. Turn off its HTTPS or encrypted web scanning, then click **Check again**. |
| A protocol shows as blocked by this network | Your router or network refuses it. That is not a fault, and it does not count against any resolver. |
| Every resolver looks slow | Check the Wi-Fi signal, close apps that use the network (Task Manager, Network column), and test again. The router ping in the results shows whether the connection itself was steady. |
| The network shows as locked | Only the Converge network with the Flint 2 router is locked. Its DNS is tested with the Linux tool. |
| An added resolver is refused | The dialog says which field is wrong. Encrypted protocols need the server name from the resolver's documentation. |

## 11. Privacy

Resolvent has no account, no telemetry, and no update check. Besides the DNS queries to the resolvers you pick, it sends only these:

- When it reads the network: a DNS query to OpenDNS that returns your public address, a DNS query to Team Cymru (through 1.1.1.1) for the name of your internet provider, and a DNS query to 1.1.1.1 for the name of the nearest Cloudflare site.
- Before a test: a TLS handshake with 1.1.1.1, 8.8.8.8, and 9.9.9.9 to check that nothing decrypts HTTPS, and DoH lookups through Cloudflare or Google for the addresses of encrypted resolvers that are listed by name.
- During a test: one ping a second to your router, HTTPS connections to the addresses that resolvers return (to see which answer is nearest), and Team Cymru lookups for the owners of those addresses.

## 12. Planned for later releases

These are not in 2.0.0. Each is described, with what has to be settled first, in `docs/future-releases.md` in the repository:

- Testing on the Converge and Flint 2 network (testing is turned off there in 2.0.0).
- One installer for Windows and Linux, where choosing Linux asks for the OpenWrt password to decide which Linux version to install.

## About

Resolvent is made by Vince Andrei B. Retutal. Email: varetutalisawesome@gmail.com. Discord: `_vret`. Copyright © 2026 Vince Retutal.
