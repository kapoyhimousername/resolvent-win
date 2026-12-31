# Resolvent 3.0 user manual

Resolvent measures DNS resolvers from the network your PC is on, and recommends which DNS servers to set on your router, phones, and PCs. This manual follows the order you use the app in: install it, open it, set up a test, pass the safety checks, read the results, and get a recommendation.

This manual describes Resolvent 3.0.0 for Windows 11 and Linux. Section 13 lists what changed from 2.1.0. Where the two systems differ, the text says so. "The settings folder" is `%APPDATA%\Resolvent` on Windows and `~/.config/resolvent-app` on Linux. "The results folder" is `Documents\Resolvent` on Windows and `~/Documents/Resolvent` on Linux.

A few words have one meaning each in the app and in this manual:

| Word | Meaning |
| --- | --- |
| Resolver | A named entry in Resolvent's list, such as Quad9. One resolver can have several addresses and protocols. |
| Server | One address tested with one protocol, shown as the resolver name, the address, and the protocol, for example "Cloudflare 1.1.1.1 (DoT)". This is what you type into a device. |
| DNS provider | The organization that runs a resolver, such as Cloudflare, Google, or Quad9. |
| Internet provider | Your internet service provider (ISP), such as PLDT, Globe, or Converge. |
| Network number (ASN) | The number that identifies one of your internet provider's networks. One internet provider can use several. |
| Automatic DNS | The DNS servers your router gives devices when they connect. Devices use these unless you set others. Every test compares the other servers with it. |
| Manual DNS | DNS servers set by hand on this PC or on a device. |
| Lookup | One DNS question, such as "what is the address of example.com?" |
| Domain | A website address that a test looks up, such as example.com. |
| Cached lookup, uncached lookup | A cached lookup is answered from the resolver's memory of a recent answer. An uncached lookup is for a made-up domain that no cache holds, so the resolver must ask other name servers. |
| Excluded time | Moments removed from every server's timing alike: the router was slow, the PC paused, packets to several DNS providers were lost at once, or most servers failed at once. |
| Redirected DNS | A router, an internet provider or an app answers every unencrypted lookup itself, whatever server the lookup was sent to. |
| Burst | 8 lookups sent to one server at the same moment, as when a page opens. |
| Router ping | The time your router takes to answer a ping, measured once a second during a test. |
| 95% range | The range the score most likely falls in. |
| Tied with the fastest | The test cannot tell the server from the fastest one, because the 95% range of their difference includes zero. A server less than 3 ms or 5% slower is also tied. That difference is too small to notice. |

## 1. Install Resolvent

### Windows 11 (64-bit)

1. Download `Resolvent-3.0.0-win-x64-setup.exe` from the [Releases page](https://github.com/kapoyhimousername/resolvent-win/releases) and run it. It replaces an older version and keeps your tests and settings.
2. Vince Retutal signs Resolvent with a self-signed certificate. Windows does not know the publisher until this certificate is trusted. If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.
3. The installer asks who Resolvent is for. Keep **Only for me** unless other Windows accounts on this PC need it. "Only for me" needs no administrator rights.
4. Keep **Trust the publisher certificate on this PC** ticked. Windows then knows that Resolvent comes from Vince Retutal and has not been changed. For an install only for you, Windows asks you to confirm the certificate. To check later, open `Resolvent.exe`'s **Properties** > **Digital Signatures**, select **Vince Retutal**, and select **Details**: it says "This digital signature is OK."
5. Finish the installer. Resolvent appears in the Start menu as **Resolvent**.

To remove Resolvent, open Settings > Apps > Installed apps, find **Resolvent**, and choose **Uninstall**. The results folder and the settings folder stay on the PC. Delete them yourself if you want them gone.

### Fedora 44 and later

1. Download `resolvent-3.0.0-1.noarch.rpm` from the [Releases page](https://github.com/kapoyhimousername/resolvent-win/releases).
2. Open a terminal in the download folder and run:

   ```
   sudo dnf install ./resolvent-3.0.0-1.noarch.rpm
   ```

   Fedora installs the packages that Resolvent needs with it. If a test build of the same version is installed, use `sudo dnf reinstall` with the same file, because `install` keeps what is there.
3. Resolvent appears in the app overview as **Resolvent**, with its own icon in the dock.

**If Resolvent 1.2.0 is installed**, both appear under the same name. The old one has a plain network icon. These commands remove its program and keep its settings and reports:

```
rm ~/.local/share/applications/resolvent.desktop ~/.local/bin/resolvent
rm -r ~/.local/share/resolvent
```

Version 3.0.0 keeps its own settings in another folder, so nothing of 1.2.0 is overwritten. Import the old tests as described in section 6.

To remove Resolvent, run `sudo dnf remove resolvent`.

### Other Linux systems (64-bit)

1. Download `Resolvent-3.0.0-linux-x86_64.tar.gz` and unpack it in the place where it should stay, for example your home folder.
2. Run `./install.sh` in the unpacked folder. It adds the menu entry and the command `resolvent` for your user, without root.

To remove it, run `./install.sh --remove` and delete the folder.

## 2. First start

When Resolvent opens, it detects your network before anything else. A panel in the middle of the window says "Detecting your network", with a small radar scope that sweeps while it works. Under the title, the panel shows each step:

1. "Starting the test engine…" (a second Resolvent process, with no window)
2. "Loading the resolver list…"
3. "Detecting the router, DNS servers and internet provider… This takes about 5 seconds." This step also finds the nearest Cloudflare data center.

If the panel says "Resolvent could not start", the message under it gives the reason and the scope turns red. Close Resolvent and open it again. If it happens again, send the message.

**Location access.** Since Windows 11 24H2, Windows shares Wi-Fi details (signal, channel, band) only with apps that may use your location. The first time Resolvent reads them, Windows may ask. Linux has no such setting. Allowing it is optional. The details help explain unusual results, but they never change a score. If location access is off, the Wi-Fi card on the Test page has an **Open location settings** button. There, turn on **Let desktop apps access your location**.

**Appearance.** Resolvent follows the light or dark mode, the display scaling and the text size of the system (Windows: Settings > Accessibility > Text size, GNOME: Large text). It brings its own fonts and icons, so it looks the same on both systems. Each part of a page sits on a glass card with a soft shadow, a light top edge, and a thin rim. Every page except Settings has one feature card, with a stronger rim and a tint of the accent color. The feature cards are these:

| Page | Feature card |
| --- | --- |
| Test | Test length and choices |
| Test in progress | The progress gauge |
| Results, One test | Fastest server |
| Results, Compare | Scores across tests |
| Results, Decide | The first network |
| About | The logo |

On Windows with transparency effects on (Settings > Personalization > Colors), the window background is Mica. This is a soft tint in the colors of your desktop wallpaper, and it shifts as you move the window. It turns into a plain color while another window is active, while transparency effects are off, and while Battery Saver is on. The cards are then solid too. Linux gives no app the wallpaper behind it, so the background is plain there and the light behind the cards stays.

**Animations.** Resolvent follows Animation effects in the accessibility settings of Windows or GNOME.

- With it on, a page fades in and rises slightly when you open it, the cards of a new result enter one after another, numbers count up, bars and rings grow to their values, charts draw from left to right, and the radar scopes sweep while the app is working.
- With it off, only short fades and color changes remain. Nothing moves, scales, counts up, or loops.
- Battery Saver stops the looping animations, such as the radar sweep, and keeps the rest. Loops also pause while another window is active.

Resolvent notices a change to these settings while it is open.

## 3. Test page

The Test page sets up one test. The cards on the left hold the choices, and the panel at the right shows what they add up to and starts the test. In a narrow window, the panel becomes a bar that floats at the bottom. A **?** button explains a card, and most controls explain themselves when you hover over them.

### Network

The first card names the network, shows whether it has IPv4 only or IPv4 and IPv6, and shows the nearest Cloudflare data center (roughly where your internet traffic leaves the country). Under it, a diagram shows the path a lookup takes:

- **This PC** and its connection (Wi-Fi, Cable, or Mobile data)
- **Router**, with its IP address and its hardware (MAC) address
- **Internet provider**, identified from your public IP address and its network number (ASN)
- **Automatic DNS**, the servers your router gives devices

Hover over a box for what it means.

- **Detect again** reads the connection again. Resolvent also notices by itself when the system reports a change, for example when you switch Wi-Fi networks.
- **Edit network** opens a dialog with 3 settings:

  | Setting | What it does |
  | --- | --- |
  | Name | How this network appears in results and comparisons, for example "PLDT Deco" |
  | Type | "Home or office" (standard lookup speed) or "Mobile data" (lower lookup speed). Mobile data tests send fewer lookups per second, and the card shows how much data the selected test uses. A phone hotspot or a mobile data adapter is set to Mobile data automatically. |
  | Peak hours | The hours when this network's internet provider is busiest. The default is 7 PM to 11 PM. **Starts at** and **Ends at** each have **-** and **+** buttons that move the hour by 1. A test that runs mostly inside these hours counts as a peak test (section 6). |

Resolvent identifies a network by its router's hardware (MAC) address. A name you give is kept the next time you connect, even when your internet provider changes your public IP address. For a phone hotspot or a mobile data adapter, the internet provider is part of the identity too. Tests through one phone with a Globe SIM and with a Smart SIM are therefore 2 networks. When the router's MAC address cannot be read, Resolvent uses the router's IP address, the DNS servers the network gives out, and the internet provider together. It never goes by the router's address alone: 2 networks can use the same address (for example 192.168.254.1 on both the PLDT Deco and the Converge Flint 2) and still stay apart.

When this PC has DNS servers of its own, the card says so and names them. Resolvent sends each lookup directly to the server being tested, so they change no result. Automatic DNS is tested with the servers that your router gives devices, because your phones use those. For example, on a Deco that gives out AdGuard DNS (94.140.14.49 and 94.140.14.59), Automatic DNS means those 2 servers, even on a PC where 8.8.4.4 and 1.1.1.1 are set by hand. If the router's servers cannot be read, Automatic DNS is tested with the servers this PC uses. **Network settings** opens the settings of the system.

### Test length

Each tile shows the estimated time for the resolvers and protocols you selected. Hover over a tile for its description.

| Length | What it does | Counts toward a recommendation |
| --- | --- | --- |
| Quick | 70 common domains per server. Early results in a few minutes. | No |
| Standard | Every common domain, uncached lookups, answer distance, and website timing. The test for most uses. | Yes |
| Thorough | Like Standard, with more lookups and every address of each resolver over UDP, DNS over TLS (DoT), and DNS over HTTPS (DoH). Use it when Standard results are close. | Yes |
| Overnight | 8 short rounds, 1 every 60 minutes, to see how each server changes through the night | No |

With the 14 default resolvers over UDP and DoH on IPv4, Quick takes about 3 minutes, Standard about 9, and Thorough about 18. The tiles show the estimate for your own selection.

Half of the common domains are looked up in bursts of 8, and the rest one at a time. Every server gets the same domains, the same bursts and the same zones for uncached lookups.

These 4 lengths never change within a version. Tests of one length can always be compared. Under them is **Custom**, a length you set yourself in Settings (section 7). Custom tests appear in Results and can be compared. They do not count toward a recommendation, because their length can change from test to test. **Set up Custom test** (or **Edit Custom test**) opens Settings > Limits and scoring.

Under the tiles, every choice has one line that says what is selected now. Click a line to open it.

### Protocols

Select the ways of asking DNS that you want to compare:

| Protocol | Port | Used by |
| --- | --- | --- |
| UDP | 53 | Unencrypted DNS. Routers and most devices use it by default. |
| TCP | 53 | Unencrypted DNS. Devices fall back to it for large answers. |
| DoT, DNS over TLS | TCP 853 | Android's Private DNS |
| DoH, DNS over HTTPS | TCP 443 | Browsers, iPhones, and Windows 11 |
| DoH3, DNS over HTTP/3 | UDP 443 | Some apps. Some networks block it. |
| DoQ, DNS over QUIC | UDP 853 | Some apps and routers. Some networks block it. |

Before a test starts, Resolvent checks what this network lets through. It takes about 4 seconds.

| What it finds | What happens |
| --- | --- |
| A protocol is refused or silently dropped | The protocol is not tested. The list of servers that were not tested gives the reason, for example "This network does not let through DoQ on UDP port 853." It counts against no resolver. |
| Unencrypted DNS is redirected | UDP and TCP to public servers are not tested, because they would measure whatever answers in their place. The message says that the cause can be on the network or on this PC, for example a DNS app. Encrypted protocols are tested, and so is Automatic DNS. |
| Nothing answers over any protocol | The test does not start: "The internet cannot be reached from this PC." |

### Internet protocol

IPv4 only (recommended for most networks), IPv6 only, or both. Testing both shows whether one is faster on this network and takes about twice as long. Resolvent sends real lookups over IPv6 when it reads the network. The IPv6 choices are gray when no answer comes back. An IPv6 address alone does not mean that IPv6 works.

### Resolvers

The line says how many resolvers are selected. The list shows every resolver Resolvent knows, with its protocols. Click a resolver to add it to the test or remove it. **Find a resolver** filters the list. **Select defaults** selects Automatic DNS and 13 widely used public resolvers, **Select all** selects every resolver in the list, and **Clear selection** clears it. Tags mark resolvers that filter ("Blocks malware", "Family filter", "Blocks ads"), and Automatic DNS has the tag "Comparison point". Hover over a resolver for notes about it. `docs/resolver-sources.md` names the source of every address.

Keep Automatic DNS selected. Every other server is compared with it. Without it, the results cannot say how much faster or slower a server is than the DNS your network uses now. If the network gives out a server that is also a selected resolver (a router set to give out 1.1.1.1, for example), that server is tested once, under the resolver's name.

To add your own resolvers or hide ones you never use, see section 7.

### Domain lists

This line shows the lists that are on. Every list that is on is used in every built-in test. **Edit lists** opens them in Settings (section 7).

### Wi-Fi

On Wi-Fi, this line shows the signal strength (as a percentage, with dBm when known), the band, the channel, and the Wi-Fi standard. Above 70% is a strong signal. Below 40% can make results vary from minute to minute. A weak signal or a crowded channel makes every server slower at random moments. Move closer to the router or use a cable for the test. The details are saved with each test.

### Before you test

Downloads, streaming, and updates use the same connection as the test. They make every server look slower at random moments. Before you start:

- Keep the PC awake and plugged in. **Power and sleep** opens the page where you set sleep to Never while plugged in (needed for Overnight tests).
- Pause downloads and updates. **Windows Update** opens the page with **Pause updates**. On Linux, the button is **Software updates**.
- Close apps that stream or sync files. **Task Manager** (Linux: **System monitor**) shows which apps use the connection.
- The other buttons open the matching network settings.

None of these buttons changes anything by itself. When you start, Resolvent also checks for antivirus web protection, VPNs, ad blockers, and DNS apps (section 4).

### The panel at the right

It shows the estimated time, the number of resolvers and servers, the protocols, the number of lookups, and the data the test uses. **Start test** opens the safety checks. When it is off, the line above it says why, for example that no resolver is selected.

## 4. Safety checks

Before every test, Resolvent asks you to confirm 4 things, one at a time ("Safety check 1 of 4" and so on). Each check has its own confirmation box, and **Continue** stays off until you select it. Each check shows what Resolvent found running on this PC ("Running on this PC: …"), or "None found. Resolvent cannot detect every app, so check this yourself." **Cancel** closes the checks without starting the test.

| Check | Why | Confirmation | Button |
| --- | --- | --- | --- |
| 1. Turn off antivirus web protection (shown in red) | Web protection can open each encrypted connection to inspect it. That adds delay to DNS over HTTPS, TLS, and QUIC, and can change which servers look fastest. Turn it off for the length of the test, then turn it back on. | Web protection is off, or my antivirus has none | Open Windows Security (Windows) |
| 2. Disconnect from any VPN | A VPN sends DNS and all other traffic through another network, so the results would measure the VPN's network instead of this one. | No VPN is connected | Open VPN settings |
| 3. Pause ad blockers and network filters | Ad blockers and filters that work on the whole PC can answer or block lookups before they reach a server. Browser extensions do not affect the test. | No ad blocker or filter is running on this PC | Open Installed apps |
| 4. Close DNS apps | A DNS app or a DNS server on this PC can answer lookups in place of the servers being tested. | No DNS app is running | Open Installed apps |

On Linux, the buttons open the system monitor and the network settings, because the lists of installed apps differ between systems.

With Bitdefender on Windows, turn off web protection this way: open Bitdefender, click **Protection**, click **Settings** in the Online Threat Prevention panel, and turn off **Encrypted web scan**. Turn it on again after the test.

In check 1, Resolvent also checks the certificates of 1.1.1.1, 8.8.8.8, and 9.9.9.9. If something on the PC or network decrypts HTTPS, a red box says "HTTPS connections are being decrypted on this PC or network" and names the certificate's issuer. **Continue** stays off until that stops. **Check again** looks again for running security apps and HTTPS decryption after you change the setting.

After the 4th check, **Start test** begins the test.

## 5. Test in progress

While a test runs, the **Test** item in the sidebar shows it. The radar scope in the sidebar sweeps for as long as the test runs.

The top card shows the network name and what the test is doing, for example "Sending lookups to every server in random order." The counts are in the Lookups tile. After the lookups, it says it is timing connections to the website addresses each server returned, then identifying the networks of those addresses.

- **The gauge** is a radar dial with the time so far against the expected length, for example "6:12 of 15:00", and the minutes left, for example "About 9 min left". The arc and the tick marks fill as the test goes. The dots on the dial are the fastest servers so far, and a dot nearer the center is faster.
- **4 tiles** beside the gauge:

  | Tile | Shows |
  | --- | --- |
  | Lookups | Lookups sent so far, out of about the number planned. The planned number can drop when a server is stopped for failing. |
  | Failed | Lookups with no answer or an error, and their share of all lookups |
  | Excluded time | Seconds when the PC paused or most servers failed at once, with the router ping under it. Lookups from that time count for no server. Router delays are excluded too, when the test is analyzed. |
  | Pace | Lookups per second, kept under the limits in Settings > Limits and scoring, and how many servers are in the test |

- **Median lookup time so far** lists each server's median lookup time on connections that were already open. The final score also counts slow, resent and failed lookups, new connections, and the distance of the answers. The final ranking can differ.
- **Test events** lists pauses, blocked protocols, and slow moments, newest first. Every event is also saved in the test folder.

Resolvent asks the servers in random order at a steady pace. It pings your router once a second. When the router ping jumps (for example when the microwave disturbs the Wi-Fi), the lookups from that moment are excluded for every server alike. The same happens when UDP lookups to at least 4 DNS providers go unanswered within 2 seconds, because such a loss happens on your own connection. A server with too many errors within 30 seconds is paused for 60 seconds. The usual cause is a limit of its DNS provider. A server paused 3 times is stopped. When most servers fail at once, the problem is the network. Every server is then paused for 30 seconds, and that time is excluded.

**When the internet drops out**, the test waits and says so. When the connection has been stable for a moment, it goes on by itself and asks the lost lookups again, so an outage costs no server anything. After 10 minutes without internet, a red dialog appears over the window with the time so far. It stops nothing. You can close it, and it leaves by itself when the internet is back. After 4 hours, the test ends and keeps what it has measured.

**Stop test** ends the test at once. The results cover what was measured until then, and a stopped test does not count toward a recommendation. A test also ends early when this PC joins another network or when Resolvent is closed. Losing the same network for a while, for example when the router restarts, only pauses it. The results then begin with the reason, for example "The test ended early because you stopped it."

When the test ends, the card says "Test finished" and shows the main findings, with **View results** and **New test**. If you were working in another window, Resolvent's taskbar button flashes on Windows, and Linux shows a notification. While a test runs, the taskbar button also shows its progress. On Linux, docks that know this signal do too (KDE, Dash to Dock). **Turn web protection back on if you turned it off for this test.**

## 6. Results

The Results page has 3 views: **One test**, **Compare**, and **Decide**.

### One test

On the left (or at the top on a narrow window) is the **Tests** card with the list of your tests, newest first. Each test shows its network, then its date, length, and time of day (peak or off-peak). Click one to see it. On a narrow window, **Choose another test** opens the list.

The name of the test and 3 views stay at the top while you scroll:

| View | Cards |
| --- | --- |
| Overview | Fastest server, Main results, Servers for each device, Score by server with the details of one server |
| Charts | Lookup times during the test, Consistency, Fastest server for each protocol, Lookup time by domain |
| All numbers | All servers, Not ranked, Notes on this result |

**Fastest server.** The feature card names the fastest server. If it is Automatic DNS, the eyebrow says "Fastest server, Automatic DNS".

- A large number says how much faster or slower the fastest server is per lookup than Automatic DNS, for example "11 ms faster per lookup than Automatic DNS (14%)". 2 bars compare their scores on one scale.
- If Automatic DNS was not in the test, the card says the scores cannot be compared with the DNS this network uses now.
- **Evidence** is a ring with 1 segment for each of the tests a recommendation needs (4, or more when there are more counted tests). The filled segments are the counted tests on this network in which this server was tied with the fastest. The note beside it gives the count and what is still needed, for example "Tied with the fastest in 2 of 2 tests so far. Run a Standard test outside peak hours (7 PM to 11 PM) on a different day from the tests so far." On a Custom test, a note says that Custom tests do not count toward a recommendation.
- Tags mark "Router cache may be warm" (explained below), the internet provider, and the length and time of day. The cache tag means that the test started within 6 hours after the previous one on this network. The router may still hold answers from it, and Automatic DNS then looks faster than usual. Hover over the time-of-day tag for the network's peak hours.
- A radar scope beside the card places the 10 fastest servers by speed, with faster servers nearer the center. Each server keeps the same direction on the scope in every test.
- **Open report** opens the test as one page in your browser (below). **Open test folder** opens the test's files (section 8).

**Main results.** The fastest server and its score, the servers tied with it, and how many servers failed the reliability checks.

**Servers for each device.** One section per device in Settings > Devices. Each device gets only servers it can use: the protocols it supports, how many servers it takes, and the filtering allowed. The verdict names the servers, and the lines under it give each one's role (Preferred DNS, Alternate DNS), score, typical lookup time (common and uncached domains weighted together), and the slowest 10% of lookups of common domains. When a device takes 2 or more servers, 2 choices are offered:

| Choice | Servers |
| --- | --- |
| Different DNS providers (the default) | Servers from 2 DNS providers, so an outage at one provider does not stop DNS on the device |
| Same DNS provider | All servers from the DNS provider that ranked best. Website answers stay consistent, but an outage at that provider stops all of them. |

When you entered the servers a device uses now, the verdict says whether to keep them or change some, and why. A brief slowdown can affect one test. Change DNS settings only when a recommendation in Decide says so.

**Score by server.** This card is the ranking. The score is the time one everyday lookup costs a device that uses only this server, in milliseconds. A lower score is better. It is the sum of 5 parts:

| Part | What it is |
| --- | --- |
| Lookup time | The mean time of a lookup. Common domains count for 80% and uncached domains for 20%. The slowest 1% of lookups are capped. |
| New connections | Encrypted DNS only. The extra time of a lookup that has to open a connection first, times the share of such lookups (20% by default). |
| Resent lookups | UDP only. The share of lookups that got no answer to the first packet, times the 1 second before the second one. |
| Distant answers | The mean extra time to connect to this server's answers, compared with the nearest address any server gave for the same domain. It counts 3 times. |
| Failed lookups | The share of lookups that failed, times 1,000 ms. |

The weights are in Settings > Limits and scoring. In each row, the shaded bar is the 95% range, the vertical mark is the score, and the thin line marks Automatic DNS. Servers in bold are tied with the fastest. The list starts with 25 servers, and **Show all** opens the rest. A server many times slower than the others has a bar that runs to the edge. Its number is beside it.

**How servers are compared.** Every server is asked the same domains, and a domain with slow name servers is slow for all of them. Resolvent therefore compares two servers domain by domain. The part that all servers share cancels out, and a difference of a few milliseconds shows even when single lookups vary by hundreds. A domain that a server failed to answer is filled in with a typical value for that server. A failure therefore never makes the lookup time look better.

**How the score relates to real use.** The score is built to predict how long a device waits:

- Windows and browsers keep recent answers for a while. The lookups that still reach a DNS server are mostly for common domains, which the server has cached. Fewer are for rare ones. Common domains therefore weigh 80%.
- A browser that opens a page sends several lookups at the same moment. Half of the common domains are therefore looked up 8 at a time. A server that answers in turn, loses packets under a burst, or limits lookups shows it in its score.
- When a UDP packet is lost, Windows sends the lookup again after 1 second. In 8 Thorough tests on a home Wi-Fi network, 0.8% to 5.5% of UDP lookups needed this. A wait of 1 second in 1 of 50 lookups costs 20 ms per lookup on average. That is more than the difference between most good servers.
- Devices and servers close idle encrypted connections, and the next lookup then waits for a new one. A study of DNS traffic found that 60% to 80% of the lookups of clients reuse a connection when idle ones close after 60 seconds ([Zhu et al., 2015](https://www.ieee-security.org/TC/SP2015/papers-archived/6949a171.pdf)). Lookups in a burst share one connection. The score counts the extra time for 20% of encrypted lookups. The share is a setting, because a phone that looks up little needs more new connections than a router that serves a household.
- When a server does not answer, Windows waits 1 second before it asks the next DNS server ([Microsoft: DNS client resolution timeouts](https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/dns-client-resolution-timeouts)). One failure in a hundred therefore costs more than most speed differences between good servers, and the failed lookup cost counts it that way.
- An answer that points to a farther copy of a website costs extra on every round trip to it. A page fetch needs at least 3 round trips (connect, encrypt, request), and the lookup happens once. The distant answer cost therefore counts 3 times.
- A page waits for only a few lookups in a row, and most run at the same time as other work. A few milliseconds per lookup are not felt. Servers less than 3 ms or 5% slower than the fastest are tied with it, and no change of servers is suggested for a smaller gain. Published measurements agree that lookup time alone does not decide how fast pages load. Princeton researchers found that encrypted DNS is slower per lookup and can still load pages as fast as unencrypted DNS, or faster, on good networks ([Hounsel et al., 2020](https://arxiv.org/abs/1907.08089)).
- A server's speed changes through the day and from day to day. A recommendation therefore needs 4 tests: 2 at peak hours and 2 off-peak, on at least 2 days.
- When Automatic DNS keeps up with the fastest, Decide says that a change would make no noticeable difference.
- When Automatic DNS is your router, its own cache answers many lookups, and its cached time shows in Details. A router keeps that cache whichever server you set in it. The public servers in the list are measured without the router. Behind a router with a cache, they feel a little faster than their score.

Filter by protocol (All, UDP, DoT, DoH, and so on) and sort **By score**, **By name**, or **By protocol**. Select a row to see its details.

**Details.** For the selected server: its score split into its parts as one bar, then every other number. These are the score with its 95% range, the median, slowest 10%, and slowest 1% lookups of common domains, cached lookups, uncached domains, the time until a burst of 8 lookups is answered, the first lookup on a new connection, resent lookups, the share answered correctly, failures by kind, lookups blocked by filtering, reconnections, lookups set aside during router delays or packet loss, distant answers, website response over HTTPS, and any shared cache correction. Times are medians (the middle value) unless they say otherwise.

**Lookup times during the test.** A line chart of the 3 fastest servers and Automatic DNS, with the router ping on its own chart below. Each point is the median lookup time in one interval. Shaded intervals were excluded for every server alike. Hover over a chart for the values at that moment. A note under the charts says what was excluded and why, for example "Router ping was usually 2 ms. 3 router delays were excluded for every server alike."

**Consistency.** For each of the 10 fastest servers, lookups of common domains on one scale: the dot is the median, the bar reaches the slowest 10%, and the thin line reaches the slowest 1%. Shorter means more consistent.

**Fastest server for each protocol.** What each kind of device can get, because a router may support only unencrypted DNS and a phone only DoT or DoH. Encrypted protocols are marked with a lock. Under it, **Website response at each server's answer** gives the time to the first byte over HTTPS from the website address each of the fastest servers returned.

**Lookup time by domain.** A grid of domains against the 5 fastest servers and Automatic DNS ("Auto"). Each cell is the median lookup time in milliseconds. Darker cells are slower than the fastest server for that domain. The full color needs at least twice the time of the fastest server. A single value a little above 1,000 ms is usually one lost packet. Hover over a cell for the numbers. The grid starts with 25 domains. **Show N more domains** adds up to 50 at a time, and **Show first 25 only** goes back.

**All servers.** Every server and its main numbers. **Show table** opens it. Click a column title to sort by it, and click it again to reverse the order. The box above the table filters by server name or address. **Copy table** puts every row on the clipboard as tab-separated text with more columns than shown (the address, both ends of the 95% range, the slowest 10% of common domains, cached lookups, new connections, and why a server was not ranked). It pastes into separate cells in Excel or Google Sheets.

**Not ranked (N).** Servers that could not be ranked, each with the reason. A server is ranked only when it answered at least 98% of lookups correctly (the limit is in Settings), gave enough timed answers, and did not give addresses for domains that do not exist.

**Notes on this result.** This card has up to 4 parts.

- **Domains with no answer** lists domains for which no server returned an address. They were excluded from every score, and Settings > Domains marks them so you can remove them.
- **Shared caches** applies to DNS providers with 2 or more servers in the test. It says how much faster or slower a domain was answered after another of the same DNS provider's servers had asked it. When that is faster beyond the margin of error and by more than 1 ms, the difference is added back to the later lookups. Every DNS provider is then timed without a shared cache.
- **Excluded time** says what was excluded from every server's timing and why.
- **Events during the test** lists the first 20 events, with the minute of the test each happened in.

While a test is shown, the window's title names it, for example "PLDT Deco, 3 Dec 20:15 - Resolvent".

**The report.** **Open report** opens `report.html` from the test folder in your browser. It is one file that works offline and can be sent as it is. It holds everything the window shows and more:

- the ranking with every bar split into the parts of the score, and how far each server is behind the fastest
- a table of lookup times by kind: IPv4, IPv6 and HTTPS records, cached, uncached, a burst of 8, and a new connection
- every domain of the test, with the domains that differ most between servers first
- a table with every number of every server, which sorts by any column
- how the test was measured: its speed limits, lists, weights, router ping and events

The report is laid out like the window. **Overview**, **Charts** and **All numbers** are 3 views, and the sidebar jumps to a section in any of them. In a narrow window and on a phone, a bar at the top takes the place of the sidebar. It becomes a small button while you scroll down, and the button opens the list of sections. The round button switches between light and dark. On a phone, wide tables and charts scroll sideways. Without scripts, the page shows all three views below each other. Printing does the same and opens every details section.

A test from an earlier version gets a report in the current look when you open it in Results, because Resolvent then judges it by the current rules. Files you copied elsewhere stay as they are.

### Compare

The **Tests to compare** card lists every test. Select 2 or more, or click **Select counted tests** to select the completed Standard and Thorough tests on the network of the newest test, the tests a recommendation uses. **Clear selection** clears it.

- The **Networks** card says whether the tests are from one network ("One network: PLDT Deco") or several. Philippine internet providers often move a line between their own network numbers and public addresses. One home can show a different number from test to test and still be one network. The card notes such a change and tests where the router cache may be warm. It also notes the tests that do not count toward a recommendation (Quick, Overnight, Custom, imported, stopped early, or from an older version). They can still be compared.
- **Scores across tests** is a line chart of the 4 servers ranked highest across the selected tests, and Automatic DNS, with the oldest test on the left.
- **Peak and off-peak scores** gives each server's average score at peak hours and off-peak, side by side. It appears when the selection has both kinds of test.
- **Score by server** has one row per server and one column per test. Each cell shows the score and rank, highlighted when tied with the fastest in that test. A dash means the server was not in that test. "Not ranked" shows the reason when you hover over it. The server name ends with the rank change from the first test to the last, for example "#3 → #1". With many tests, the table scrolls sideways.

### Decide

A brief slowdown can affect one test. Resolvent recommends a DNS change for a network only after 4 Standard or Thorough tests on it:

- 2 tests at peak hours,
- 2 tests off-peak,
- on at least 2 different days.

A test counts as a peak test when most of it ran inside the network's peak hours. A test that starts at 6:50 PM and runs until 7:40 PM is a peak test with the default peak hours. Quick, Overnight, and Custom tests, tests that ended early, and tests imported from Resolvent 1.2.0 do not count toward a recommendation. Tests from versions before 3.0.0 do not count either, because 3.0.0 looks up more domains (section 13). You can still compare them.

A server is recommended for the network when it was in every counted test, was ranked in all of them, and was tied with the fastest in at least 3 of every 4 of them.

For each network, Decide shows a card with:

- 3 tiles, **Peak hours**, **Off-peak**, and **Days**, each with a ring and a count such as "1 test, 2 needed".
- The verdict, for example "No recommendation yet. Tests still needed: 1 more off-peak, 1 on a different day." When the tests are enough, it names the fastest servers across them. When no server was tied with the fastest in 3 of every 4 tests, it recommends no change.
- The test to run next, for example "Run a Standard test outside peak hours (7 PM to 11 PM) on a different day from the tests so far."
- **A decision for each device.** Each device is judged on its own counted tests. A device added later needs its own 2 peak tests, 2 off-peak tests, and 2 days. The verdict is one of these:

  | Verdict | When |
  | --- | --- |
  | No recommendation yet | The device does not have enough counted tests. The verdict says what was picked or suggested so far. |
  | Use … | No current servers are entered, and the first pick was tied with the fastest server this device could use in at least 3 of every 4 tests. |
  | Change to … | Current servers are entered, and a change was suggested in at least 3 of every 4 tests. It names the servers those tests suggested most often. |
  | Keep the servers it uses now | Current servers are entered, and a change was suggested in fewer than 3 of every 4 tests. |
  | Keep the DNS servers this device uses now | No current servers are entered, and no servers were tied with the fastest in 3 of every 4 tests. |
  | No server this device can use was reliable enough to rank | Nothing the device can use was ranked in these tests. |

  The verdict gives the count, for example "Use Cloudflare 1.1.1.1 (UDP) and Google Public DNS 8.8.8.8 (UDP), in that order. The first was tied with the fastest in 4 of 4 tests." Under it, a row of dots shows the same count, one dot per test, with a line that says what the dots count and how many a recommendation needs, for example "Tests where the first server tied with the fastest: 3 of 4 needed" (or "Tests that suggested a change: …" when current servers are entered). Another line compares the first pick with Automatic DNS, for example "Cloudflare 1.1.1.1 (UDP) compared with Automatic DNS: −9 ms per lookup on average, from −11 to −7 ms across tests." A "Use" or "Change" verdict has an accent stripe on its left edge. Without current servers, the card reminds you that entering them in Settings > Devices gives a keep or change answer.
- Notes on tests where the router cache may be warm (they still count), the internet provider, and the tests not counted.
- **Results by test.** A grid of servers against the counted tests, oldest first. P marks a peak test, O an off-peak test, and * a test where the router cache may have been warm. Green means tied with the fastest, gray ranked but slower, and red with NR not ranked. The number is the rank, and a dash means the server was not in that test. Hover over a cell for the score.
- **Tied with the fastest, by server.** How many of the counted tests each server was tied with the fastest in, most first, for up to 12 servers.

When no test counts yet, Decide says "No tests count toward a recommendation yet", with **Go to Test page**.

A good plan for one network is to run a Standard test one evening at peak hours and one the next morning, then repeat on another day. Leave at least 6 hours after a test before the next one on the same network, so the router's cache has emptied.

### Import results from Resolvent 1.2.0

**Import 1.2.0 results** (under the list of tests, or beside **Choose another test** on a narrow window) opens a folder picker. Choose the folder that holds the 1.2.0 run folders (each run folder has `run.json` and `raw.jsonl`), or a single run folder. Resolvent copies them to the folder `imported` in the results folder and analyzes them again with the current rules, which takes a few seconds per test. The original files are not changed. Imported tests appear in the list as "Imported from 1.2.0" and can only be viewed and compared. A note says how many tests were imported and why any were skipped, for example "already imported".

## 7. Settings

Settings has 6 sections, chosen at the top: **Resolvers**, **Domains**, **Websites**, **Devices**, **Limits and scoring**, and **Appearance and files**. Every form is checked as you type. A field with a problem turns red and says what to enter, and the save button stays off until every field is right. Resolvent checks again before it writes anything. A green "Saved." confirms a change. Your changes go to the settings folder (section 8). **Discard changes** returns to the saved values, and the **Restore** buttons return a part to how it came.

### Resolvers

The **Resolver list** shows every resolver, built in or added by you, with its DNS provider, its protocols, and its filtering. **Search resolvers** filters the list by name or DNS provider.

- **Show servers** lists a resolver's servers, one per line, as the editor shows them.
- **Hide** removes a resolver from the Test page and from tests. **Show** brings it back. Automatic DNS cannot be hidden, because every test compares the other servers with it.
- **Copy** starts a new resolver from a built-in one, with "(my copy)" added to its name. To change a built-in resolver, edit your copy. Earlier tests of the built-in one then stay comparable.
- Your own resolvers have **Edit** and **Remove**. A built-in resolver changed in the settings file has **Edit** and **Restore built-in**, which replaces your changes with the built-in version.
- **Add resolver** opens the editor:
  1. **Name** and **DNS provider.** Give resolvers from the same DNS provider the same DNS provider name, because Resolvent checks their servers together to detect a shared cache.
  2. **Servers (one per line)**, written the way AdGuard Home and most DNS tools take them. **Show examples** lists every accepted format, and clicking one adds it to the list:

     | Line | Means |
     | --- | --- |
     | `94.140.14.140` | Unencrypted DNS over UDP and TCP on port 53. Every unencrypted DNS server must support both (RFC 7766), so an address alone tests both. |
     | `2a10:50c0::1:ff` | The same, for an IPv6 address |
     | `94.140.14.140:5353` | Unencrypted DNS on another port |
     | `[2a10:50c0::1:ff]:5353` | An IPv6 address with a port goes in square brackets |
     | `udp://94.140.14.140`, `tcp://...` | Unencrypted DNS over UDP only, or TCP only |
     | `tls://dns.adguard-dns.com` | DNS over TLS (DoT) on port 853 |
     | `https://dns.adguard-dns.com/dns-query` | DNS over HTTPS (DoH) on port 443. Copy the full URL, including the path, exactly as the DNS provider publishes it. |
     | `h3://dns.adguard-dns.com/dns-query` | DNS over HTTPS on HTTP/3 only (DoH3) |
     | `quic://dns.adguard-dns.com` | DNS over QUIC (DoQ) on port 853 |
     | `sdns://...` | A DNS stamp for unencrypted DNS, DoT, DoH, or DoQ, as used in dnscrypt-proxy lists. DNSCrypt and relay stamps cannot be tested. |
     | `# a note` | A note. Blank lines are ignored too. |

     Each line is explained under the box, or marked in red with the reason. Examples of lines that are refused: a routing rule such as `[/example.local/]1.2.3.4` (it sends some domains to a server, so it is not a server to test), 2 servers on one line, a bad port, and encrypted DNS written with an address only, such as `tls://1.1.1.1` (encrypted DNS checks the server's certificate against its hostname, so write the hostname). A hostname is looked up when a test starts. Under the box, "Protocols to test" lists what the lines add up to.
  3. **Which protocols should I add?** Only the protocols the server supports, and the address alone does not show which those are. **Check supported protocols** sends 1 lookup over each of the 6 protocols to the first server in the list, and shows which answered and how fast ("Answered in N ms"), which are not available, and which were not checked (encrypted protocols need a hostname). It takes up to 10 seconds. A protocol counts as supported when the server resolves the lookup (NOERROR, or NXDOMAIN). A REFUSED or SERVFAIL answer means the server does not resolve lookups for this PC. It is shown as not available. **Add protocols that answered** adds a line for each protocol that answered and is not in the list yet.
  4. **Bootstrap addresses (optional).** IP addresses to use for an encrypted server's hostname. The test then does not depend on another DNS lookup first. Write the hostname, then its addresses, as the built-in resolvers do, for example `dns.quad9.net 9.9.9.9 149.112.112.112`.
  5. **Filtering.** Choose None, Blocks malware, Family filter, or Blocks ads.

  **Add resolver** (or **Save**) stays off until the resolver has a name and at least 1 server, and every line is right. A new resolver never replaces another resolver: if its name gives the same ID as an existing one, a number is added to the new resolver's ID. Automatic DNS cannot be replaced.

### Domains

The **Domain lists** are the domains a test looks up. The built-in lists cover websites, apps, and games commonly used in the Philippines and worldwide:

| List | Contents | Domains |
| --- | --- | --- |
| `cdn` | Content delivery networks and static files | 36 |
| `ph-local` | Philippine websites: news, internet providers, banks, e-wallets, government and shopping | 35 |
| `ph-services` | Philippine services: government offices, banks, couriers, airlines, food and jobs | 18 |
| `ph-popular` | Websites from other countries that people in the Philippines open more than most | 16 |
| `asia-popular` | Popular in Southeast and East Asia | 14 |
| `app-backends` | The servers that phone apps contact | 39 |
| `global` | Popular websites and apps worldwide | 51 |
| `work` | Email, office apps and meetings | 6 |
| `gaming` | Game stores, launchers and chat | 16 |
| `switch2` | Nintendo Switch 2 services | 10 |
| `adult-misc` | Adult and torrent websites | 11 |
| `gambling` | Online casino and betting websites | 10 |
| `legacy` | Top websites from 2008. Off by default | 40 |

A test never opens these websites. It only looks up their addresses, and connects to some of them to see how near they are. `docs/METHOD.md` tells how the names were picked.
 Each list shows how many domains it has, whether it is in built-in tests or Custom tests only, and where it comes from.

**Edit** opens a list, and **Add list** makes a new one, with these fields:

| Field | What it does |
| --- | --- |
| List ID (new lists only) | Identifies the list in settings files and test results. Lowercase letters, numbers, and hyphens, up to 40. |
| Description | Names the list in Settings and in the Custom test |
| Use in built-in tests | Quick, Standard, Thorough, and Overnight tests look up every list that has this on. Off means only a Custom test that selects the list uses it. At least 1 list must stay in built-in tests. |
| Location-dependent answers | Checks which website server each answer points to. Turn it on for websites served from content delivery networks, which is most large sites. |
| Domains (one per line) | Up to 2,000 domains |

In the domains box, a pasted website address keeps only its domain (`https://www.example.com/page` becomes `www.example.com`), capitals and a trailing dot are fixed, and domains in other scripts are written in the form DNS uses. Lines that are not domains (a wildcard, an IP address) are marked in red with the reason, and repeats are noted.

**Clean up** rewrites the box as it will be saved. **Save list** saves it for tests from now on. Domains that got no address from any server in your last 5 tests are marked, and **Remove domains with no answer** removes them. **Remove list** deletes a list you added, and **Restore built-in list** removes your version of a built-in list. A list the Custom test uses cannot be removed until you take it out of the Custom test.

### Websites

**Websites timed over HTTPS.** A server can answer lookups quickly but send you to a distant website server. Every page from that website is then slower. After the lookups, Standard and Thorough tests connect to each website at the address each server returned and time the first byte over HTTPS. Each entry is the address of one file. Every test times the same download. Up to 40 addresses, each starting with https://. **Small file** marks the addresses that a Custom test set to small files only times.

**Zones for uncached lookups.** A test asks for a random, made-up domain under each of these domains. The server must then ask the domain's own name servers. Use domains whose name servers answer quickly and reliably. For each zone, choose what a made-up domain returns: **No such name** (NXDOMAIN) for most domains, or **No records** (NODATA) for domains that answer every name. Up to 20 zones, and at least 1.

**Save websites and zones** saves both. **Restore built-in lists** deletes your websites and zones.

### Devices

The devices a recommendation is written for. Results recommend DNS servers for each device, chosen from the servers that device can use. **Edit** opens a device, and **Add device** adds one, with these fields:

| Field | What it does |
| --- | --- |
| Name | Names the device in results |
| Supported protocols | The protocols the device can use |
| Number of DNS servers | How many DNS server fields the device has, from 1 to 8. Windows and most routers have 2. |
| Different DNS providers | The least number of DNS providers among its servers. 2 keeps DNS working when one DNS provider has an outage. |
| Server use | One at a time asks the first server, and the next only when it fails, as Windows and most phones do. All at once asks every server and uses the first answer, as AdGuard Home and some routers can. The servers of an All at once device are judged together. |
| Allowed filtering | No filtering, Blocks malware, Family filter, or Blocks ads. Servers with a selected kind of filtering can be recommended for the device. |
| Current DNS servers | The servers the device uses now, picked from the resolver list and labeled like results, for example "Cloudflare 1.1.1.1 (DoT)" |

For current DNS servers, only servers that match the device's protocols are offered, and no more than its number of DNS servers can be added. To add a server that is not listed, add it in Settings > Resolvers first. With current servers given, a recommendation says whether to keep or change them.

**Save devices** saves the list. At least 1 device must stay. **Restore built-in devices** deletes your device list.

### Limits and scoring

**Guidance on each number.** Every number setting in this section shows, beside its name:

- an advice tag: **Best left as is**, **Worth adjusting**, or **Change with care**. Hover over it for specific advice, such as "Keep the default unless a DNS provider keeps pausing."
- an impact tag: **Low impact**, **Medium impact**, or **High impact**, by how much the setting changes the results or the test length.

Under the field, it says the range allowed, what the setting controls, and the value it starts from: the default for speed limits and scoring, the Standard test's value for Custom. 2 lines say what a higher value does and what a lower value does, including the cost of each.

**Speed limits.** 2 cards, **Home and office internet** and **Mobile data and hotspots**. The mobile limits apply to networks set as Mobile data.

| Limit | Home default | Mobile default | Lowest |
| --- | --- | --- | --- |
| Total lookups per second | 20 | 5 | 0.5 |
| Lookups per second per server | 2 | 1 | 0.1 |
| Uncached lookups per second per zone | 1 | 0.5 | 0.1 |
| Connection checks per second | 6 | 2 | 0.5 |

Each limit can go down as far as a test can still finish, and up to at most 20% above the default (home: 24 lookups per second in total and 2.4 per server, mobile: 6 and 1.2). A test therefore never loads a DNS provider or your network much more than the default values allow. The limit per server can never be higher than the total. Lower limits are gentler on the servers and on other people using the network, but tests take longer. **Save limits** saves them, and **Restore default limits** goes back to the default values.

**Custom test.** A test length of your own. Its values start from the Standard test.

| Setting | Range |
| --- | --- |
| Common domains per round (0 uses every domain in the lists) | 0 to 2,000 |
| Cached lookups per server | 0 to 200 |
| Uncached lookups per server | 0 to 100 |
| Lookups on new connections per server | 0 to 20 |
| Rounds | 1 to 24 |
| Minutes between rounds (shown with more than 1 round) | 10 to 240 |

Under them, select the **Domain lists** to look up (with none selected, the lists in the built-in tests are used), and choose **Check answer distance**, **Time websites**, and **Small files only**. **Show Custom on Test page** saves the values and adds Custom under the 4 fixed lengths. After that, the button is **Save Custom**. **Remove Custom** removes Custom from the Test page. Custom tests stay on the Results page.

**Scoring rules.**

| Setting | Default | Range |
| --- | --- | --- |
| Weight of common domains (the rest of the score comes from uncached domains) | 0.8 | 0.5 to 1.0 |
| Minimum share of correct answers | 0.98 | 0.90 to 0.999 |
| Smallest noticeable difference (also 5% of the score) | 3 ms | 0 to 20 ms |
| Weight of answer distance | 3 | 1 to 5 |
| Share of lookups on new connections (encrypted DNS) | 0.2 | 0 to 1 |
| Cost of a failed lookup | 1,000 ms | 100 to 5,000 ms |
| Minimum lookups to rank | 20 | 10 to 100 |

When you change scoring, each test is scored again with the new values the next time it is opened. All tests are then ranked by the same rules. Saving the devices does the same. The default values suit a household. Change them only with a clear reason. **Restore default scoring** goes back to them.

**Editing the settings file by hand.** In your own `resolvent.toml`, only the 4 speed limits above can be changed for each budget, and only within the same limits as in the window. Other budget values (timeouts, intervals between new connections and website checks, and the pause rules) keep their tested values, and a file that changes them is refused with the reason.

### Appearance and files

The **Theme** card has Automatic, Light, and Dark. Automatic matches the light or dark mode of the system, and changes with it. Light and Dark stay fixed. On Windows, **Open Windows color settings** opens Settings > Personalization > Colors, where light or dark mode and transparency effects are set.

The **Motion** card has **Follow Windows** or **Follow Linux** (the default), **Full**, and **Reduced**. The first uses Animation effects in the accessibility settings of the system, and the card says whether it is on. Full keeps every animation, and Reduced keeps only short fades. With Battery Saver on, the moving loops (the radar sweep, the light behind the cards, and the live tiles) stop.

In the **Files and folders** card, **Open results folder** and **Open settings folder** open the folders in section 8.

## 8. Files and folders

| What | Windows | Linux |
| --- | --- | --- |
| Test results, one folder per test | `Documents\Resolvent\runs` | `~/Documents/Resolvent/runs` |
| Imported 1.2.0 tests | `Documents\Resolvent\imported` | `~/Documents/Resolvent/imported` |
| Your settings, added resolvers, domain lists, and network names | `%APPDATA%\Resolvent` | `~/.config/resolvent-app` |
| Window size and theme | `window.json` in the settings folder | The same |
| Errors from the test engine (this start and the one before) | `engine.log` and `engine.old.log` in the settings folder | The same |

Each test folder holds:

| File | Contents |
| --- | --- |
| `run.json` | What was tested and how: settings, plan, network, safety checks, and the outcome |
| `raw.jsonl` | One line per lookup |
| `probes.jsonl` | Answer address checks, router pings, app lag, traffic, and events |
| `summary.json` | The analysis: scores, ranges, ranking, device picks, and local conditions |
| `results.csv` | One row per server, for spreadsheets |
| `summary.txt` | The results as plain text |
| `report.html` | The results as one page for a browser |

The settings folder holds only your changes. The built-in lists ship inside the app. An update can improve them without overwriting your changes. Uninstalling Resolvent keeps both folders.

## 9. Tests from a terminal

The installed app can run a test without the window. It runs the same checks first, and it refuses to start when something decrypts HTTPS. In PowerShell on Windows:

```powershell
$exe = "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe"
Start-Process $exe -ArgumentList '--test','--profile','standard','--out',"$HOME\rv-test.json",'--log',"$HOME\rv-test.log" -Wait
Get-Content "$HOME\rv-test.log"
```

On Linux:

```
resolvent --test --profile standard --out ~/rv-test.json --log ~/rv-test.log
```

| Option | Values |
| --- | --- |
| `--profile` | `quick` (the default), `standard`, `thorough`, `overnight` |
| `--resolvers` | `default`, `all`, or resolver IDs separated by commas, for example `cloudflare,google` |
| `--protocols` | `udp`, `tcp`, `dot`, `doh`, `doh3`, `doq`, separated by commas (default `udp,doh`) |
| `--family` | `auto` (the default: both when the network has IPv4 and IPv6), `ipv4`, `ipv6`, `both` |
| `--budget` | `household` or `mobile` (the lower speed limits). Without it, the network's type decides. |
| `--out` | The file for the short JSON result |
| `--log` | The file for the progress lines |

The log ends with the main findings, starting with a line such as "The fastest server is …". Exit code 0 means the test finished, 1 means it failed, and 3 means that a check refused it, because the network or the internet is missing or something decrypts HTTPS. Results go to the results folder, like tests from the window.

## 10. Troubleshooting

| What you see | What to do |
| --- | --- |
| "Resolvent could not start" | Close Resolvent and open it again. If it happens again, send the message on the panel. |
| The Wi-Fi card says "Wi-Fi details unavailable" | Optional. Use **Open location settings** and turn on **Let desktop apps access your location**. Testing works without it. |
| A red box in safety check 1 says HTTPS connections are being decrypted | Your antivirus or network decrypts HTTPS. Turn off its HTTPS or encrypted web scanning, or leave the VPN or work network that does this, then click **Check again**. |
| A protocol is listed as not tested because this network refuses it or does not let it through | Your router or network blocks it. That is not a fault, and it does not count against any resolver. |
| UDP and TCP are not tested because something answers all unencrypted DNS itself | The router, the internet provider, or an app on this PC redirects DNS. Close DNS apps and test again. If it stays, the router or the provider does it, and only encrypted protocols can be compared. |
| "The internet cannot be reached from this PC" | Check the connection, then start the test again. |
| A red dialog says "No internet for … minutes" during a test | The test waits and goes on by itself. Close the dialog or leave it. |
| The dock on Linux shows a plain network icon | That is version 1.2.0. Section 1 tells how to remove it. |
| Every server looks slow | Check the Wi-Fi signal, close apps that use the network (Task Manager, Network column), and test again. The router ping in the results shows whether the connection itself was steady. |
| **Add resolver** stays off | The editor says why under the form: a name is missing, no server is entered, or lines marked in red need a fix. Encrypted protocols need the server's hostname from the DNS provider's documentation. |

## 11. Privacy

Resolvent has no account, sends no usage data, and does not check for updates. Besides the lookups to the servers you select, it sends only these:

- When it detects the network: a DNS query to OpenDNS that returns your public address, a DNS query to Team Cymru (through 1.1.1.1, or 8.8.8.8 when 1.1.1.1 is slow) for the name of your internet provider, and a DNS query to 1.1.1.1 for the name of the nearest Cloudflare data center.
- Before a test: lookups of `example.com` through 1.1.1.1, 8.8.8.8, 9.9.9.9, 94.140.14.140 and 223.5.5.5 over the protocols you selected, to see what this network lets through. To find redirected DNS, a lookup goes to 3 addresses where no server exists, and 4 DNS providers are asked for the name of their server.
- Before a test: a TLS handshake with 1.1.1.1, 8.8.8.8, and 9.9.9.9 to check that nothing decrypts HTTPS, and DoH lookups through Cloudflare or Google for the addresses of encrypted resolvers that are listed by hostname.
- When it detects the network: one lookup over IPv6 to 3 of these servers, to see whether IPv6 works.
- During a test: one ping a second to your router, a connection to 1.1.1.1, 8.8.8.8 or 9.9.9.9 every 15 seconds to notice an outage, HTTPS connections to the addresses that servers return (to see which answer is nearest), and Team Cymru lookups for the networks of those addresses.

## 12. Planned releases

These are not in 3.0.0. Each is described, with what has to be settled first, in `docs/future-releases.md` in the repository:

- Saving a report as a PDF.
- A version for people outside the Philippines, with domain lists for each region.

## 13. Changes in 3.0.0

**Systems**

- Resolvent runs on Windows 11 and on Linux from the same code. It replaces version 1.2.0 for Linux.
- It is free software under the GNU General Public License, version 3.

**Tests**

- No network is locked any more. Before a test, Resolvent finds redirected DNS and blocked protocols, also when a network drops them without an answer.
- IPv6 is offered only when a real lookup over IPv6 worked.
- A test waits for up to 4 hours when the internet drops out, and asks the lost lookups again.
- 95 more domains: Philippine services, websites popular in the Philippines and in Asia, more servers of phone apps, and gambling websites in a list of their own. A Standard test takes about 9 minutes instead of 6.
- 7 more public resolvers, and more protocols or addresses for 18 others. `docs/resolver-sources.md` lists the source of each.
- Tests from before 3.0.0 are shown and compared. They do not count toward a recommendation, because they looked up fewer domains.

**Window**

- The Test page has one line for each choice, and a panel with the time, the size and the start button that stays in view.
- Results show an overview, the charts or all numbers, with the name of the test fixed at the top.
- Pages scroll more smoothly, and the wheel works everywhere on a page.
- Resolvent has its own fonts and icons.

Section 13 of the manual of each earlier version, and `CHANGELOG.md`, list the older changes.

## About

Resolvent is made by Vince Andrei B. Retutal. Email: varetutalisawesome@gmail.com. Discord: `_vret`. Copyright © 2026 Vince Retutal. The About page in the app also has these, with a link to Resolvent on GitHub. Its last line names the build, for example "Build 8d8ba06 of 31 December 2026". It tells two builds with the same version number apart. `resolvent --version` prints it too.
