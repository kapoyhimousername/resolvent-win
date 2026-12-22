# Checking a build on your PC

Use this page when you receive a new Resolvent installer during development. It takes about 10 minutes. The user manual is [docs/MANUAL.md](MANUAL.md).

## Before you start

- Use a Windows 11 PC on a network that Resolvent may test: the PLDT network with the Deco, another home network, or a phone hotspot.
- On the Converge network with the Flint 2 router, the test refuses to start. That refusal is correct, so you can use that network to check the lock, but not to check a test.
- If your antivirus decrypts HTTPS (some call this "encrypted web scan" or "HTTPS scanning"), the test refuses to start until you turn that off.

## 1. Install

1. Run `Resolvent-2.1.0-win-x64-setup.exe`.
2. Until the installer is signed, Windows warns that the publisher is unknown. Click **More info**, then **Run anyway**.
3. Keep **Only for me** selected and finish the installer.

## 2. Run the self-test (under a minute)

Open PowerShell (Start, type `PowerShell`, press Enter) and paste:

```powershell
$exe = "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe"
Start-Process $exe -ArgumentList '--self-test','--out',"$HOME\rv-selftest.json" -Wait
Get-Content "$HOME\rv-selftest.json"
```

A good result:

- The last lines show `"passed": true`.
- Every check shows `"status": "pass"`.
- The `protocols` check lists all six protocols. Each one shows `ok` and a time in milliseconds, or `(blocked by this network)`. A network block is not a fault in the app. The Flint 2, for example, refuses DoT on purpose.

A bad result: `"passed": false`, or any check with `"status": "fail"`. Send the whole output.

## 3. Run a Quick test (5 to 7 minutes)

In the same PowerShell window, paste:

```powershell
Start-Process $exe -ArgumentList '--test','--profile','quick','--out',"$HOME\rv-quick.json",'--log',"$HOME\rv-quick.log" -Wait
Get-Content "$HOME\rv-quick.log"; Get-Content "$HOME\rv-quick.json"
```

The window stays empty while the test runs, and PowerShell returns when the test ends.

A good result:

- The log names the network, lists any security software it found, and shows a progress line every 10 seconds.
- After the DNS queries, the log shows two short phases: checking how near the answers are, and looking up network owners.
- The result ends with `"ok": true`, `"code": 0`, and `"ranked"` above 0.
- A line starting with `The fastest server is` names the fastest server, and the line after it ends with `tied with it, because the difference is within the 95% range or too small to notice.` when other servers are tied with it.

Other results:

| Code | Meaning | What to do |
| --- | --- | --- |
| 3, "Converge network with the Flint 2 router" | The network is locked | Expected on that network. Switch networks to test |
| 3, "HTTPS connections are being decrypted" | Something on the PC or network decrypts HTTPS | Turn off HTTPS scanning in the antivirus, or leave the VPN or work network, and run step 3 again |
| 1 | The test could not run | Send the whole output |

## 4. Check the window (about 30 minutes)

Do these on each PC you will use Resolvent on. Each step says what a good result looks like. Write down any step that looks different, with a screenshot (Windows key + Shift + S), and send them together.

### 4.1 Installer and first start (PLDT Wi-Fi)

1. Run the installer. Good: the first and last pages show the Resolvent logo on a dark panel on the left, and the other pages show the app icon at the top right, both sharp.
2. Open Resolvent from the Start menu. Good: a panel with the logo and a small sweeping radar scope says "Detecting your network" for a few seconds, then the Test page appears. If Windows asks about location, allow it.
3. Look at the taskbar. Good: the Resolvent icon (not a blank or generic icon) shows while the app is open, and again after you pin it, close it, and open it from the pin.

### 4.2 The Test page

1. Network card. Good: the path shows This PC (Wi-Fi), the router 192.168.254.1 with the Deco's hardware address, PLDT as the internet provider, and Automatic DNS 94.140.14.49, 94.140.14.59.
2. On the IdeaPad (DNS typed into Windows), a card titled "Manual DNS servers set in Windows" says this PC uses 8.8.4.4, 1.1.1.1, and that the router gives devices 94.140.14.49, 94.140.14.59, which are tested as Automatic DNS. On GELOL that card does not show.
3. Wi-Fi connection card. Good: signal, band, channel, and Wi-Fi standard.
4. Click **Edit network**, name it "PLDT Deco", and click **Save**. Good: the card shows the new name. Close Resolvent, open it again, and the name is still there.
5. Press Tab repeatedly. Good: a blue ring moves from control to control, and the page scrolls to keep it in view.

### 4.3 The locked network (Converge Wi-Fi or cable)

1. Switch the PC to the Converge network while Resolvent is open. Good: within a few seconds the network card changes by itself, the router shows the Flint 2's hardware address, a message says testing is turned off here, and **Start test** stays off.
2. Switch back to the PLDT Wi-Fi. Good: the PLDT Deco name returns, and **Start test** works again.

### 4.4 Window sizes and Windows settings

1. Snap the window to each Snap layout zone (hover over the maximize button), including a quarter of the screen. Good: nothing is cut off or overlaps, and every page scrolls when it needs to.
2. Drag the window to its smallest size. Good: it stops at a small size, and the sidebar shows icons only.
3. Settings > Accessibility > Text size: move it to 150% and click Apply, with Resolvent open. Good: Resolvent's text grows within a second, with nothing cut off. Move it back afterwards.
4. Settings > Personalization > Colors: switch Transparency effects off and on, with Resolvent open. Good: with it on, the window background (the sidebar and the space around the cards) has a soft tint of your wallpaper's colors, the title bar has the same tint, and both shift a little as you drag the window across the wallpaper. Click another window: the tint turns into a plain color until you click Resolvent again. With transparency off, the background is a plain color.
5. With transparency effects on, maximize the window, restore it, and maximize it again. Good: no box or strip of another shade anywhere, including in the sidebar.
6. In Resolvent's Settings > Appearance and files, try Automatic, Light, and Dark. Good: the whole window and the title bar follow.
7. Look at the Test page, then Results (One test, Compare, Decide) and About. Good: each part of a page sits on a glass card with a soft shadow under it and a light top edge, and each of these screens has one feature card with a stronger rim and an accent tint (Test settings, the fastest server, Scores across tests, the first network in Decide, the logo on About). Settings has no feature card. On a PC that draws with the software renderer, the shadows are missing, which is expected.
8. Switch between pages, and open a test on the Results page. Good: a page fades in and rises slightly, the cards of the test enter one after another, the large number counts up, and the bars, rings, and charts grow into place. Within about a second, everything settles and nothing keeps moving except the radar sweep while a test runs.
9. Settings > Accessibility > Visual effects: turn Animation effects off, with Resolvent open, then repeat step 8. Good: pages and cards only fade, with no rising, counting up, growing, or sweeping. Turn Animation effects on again afterwards.

### 4.5 A test through the window (about 6 minutes, PLDT Wi-Fi)

1. On the Test page, choose **Quick**, keep the default resolvers and protocols, and click **Start test**.
2. Safety check 1 is red and names Bitdefender. In Bitdefender, open Protection, click Settings in the Online Threat Prevention panel, and turn off **Encrypted web scan**. Click **Check again**. Good: no red box about decrypted HTTPS. Select the confirmation box and click **Continue**.
3. Confirm and continue through checks 2 to 4. Good: each **Continue** stays off until you select its confirmation box, and the last button is **Start test**.
4. While the test runs, switch to another window. Good: Resolvent's taskbar button shows a green progress bar, and it flashes when the test ends.
5. Turn **Encrypted web scan** on again.
6. While it runs. Good: a radar dial with tick marks fills and sweeps as the test goes, with "m:ss of m:ss" and "About N min left" in the middle, and 4 tiles beside it (Lookups, Failed, Excluded time, Pace). The radar scope in the sidebar sweeps too.
7. Click **View results**. Good: the cards enter one after another and settle within about a second. From the top: the **Fastest server** card with the radar scope beside it, a large number that counts up with a line such as "5 ms faster per lookup than Automatic DNS (13%)", 2 bars (the fastest server against Automatic DNS), and the **Evidence** ring with its note. Then **Main results**, **Servers for each device** (try **Same DNS provider**), **Score by server** (try the protocol filter and the sorting, then click a row: the **Details** card shows its score split into its parts), **Lookup times during the test** with the router ping chart (hover over one: a crosshair and the values show), **Consistency**, **Fastest server for each protocol**, **Lookup time by domain** (hover over a cell), **All servers** (click **Show table**, sort a column, then **Copy table** and paste into Excel: the values land in separate cells, with more columns than the window shows), and **Not ranked** and **Notes on this result** when they apply. The window title names the test.
8. Click **Open report**. Good: one page in your browser with the fastest server at the top, a floating bar that becomes a small button when you scroll down, and "Resolvent 2.1.0" at the bottom. Click **DoH** above the ranking: only DoH rows stay. Click a column title in the table of all servers: the rows sort. Click the round button in the bar: light and dark change. Press Ctrl+P. Good: every details section is open and the colors show in the preview.
9. Click **Compare**, then **Select counted tests**. Good: a **Networks** card titled "One network: PLDT Deco", **Scores across tests** (a line chart from test to test), **Peak and off-peak scores** bars when both kinds of test are selected, and the **Score by server** table with rank changes such as "#3 → #1". A test that started within 6 hours after the one before is marked "router cache may be warm".
10. Click **Decide**. Good: the 3 tiles (Peak hours, Off-peak, Days) with rings and counts such as "1 test, 2 needed", the verdict, a line with the test to run next, one decision per device whose verdict gives the count (such as "It was tied with the fastest in 2 of 2 tests."), a row of dots with a line such as "Tests where the first server tied with the fastest: 2 of 2 needed", a line comparing the first pick with Automatic DNS, and the **Results by test** grid (green, gray, red cells with ranks). The **Tied with the fastest, by server** list runs from the most ties to the fewest.

### 4.6 Settings and import

1. Settings > **Resolvers** > **Add resolver**. Type `tls://1.1.1.1` in the servers box. Good: the line turns red and asks for the server's hostname instead of 1.1.1.1, and **Add resolver** stays off. Click **Show examples**, then click `94.140.14.140`: it is added and explained as unencrypted DNS over UDP and TCP. Replace the box with `9.9.9.9`, give the name "Test", and click **Check supported protocols**. Good: within 10 seconds UDP and TCP answer, and the encrypted ones say "Not checked" because the server's hostname is needed. Change the line to `tls://dns.quad9.net` and check again. Good: DoT answers. Click **Add resolver**. Good: it appears in the list as "added by you", and on the Test page.
2. On a built-in resolver, click **Show servers**, then **Copy**. Good: the editor opens with its server lines and bootstrap addresses, and the name ends with "(my copy)". Cancel.
3. **Hide** a resolver, then **Show** it. Good: it leaves and returns on the Test page.
4. **Domains**: **Edit** a list, add a line `not a name!` and a line `https://Example.ORG/page`. Good: the first is red and **Save list** is off, the second is accepted as example.org. Remove the bad line, click **Clean up**, then **Cancel**.
5. **Limits and scoring**: under **Home and office internet**, type 25 in "Total lookups per second". Good: red, "Enter a value from 0.5 to 24 per second.", and **Save limits** stays off. Beside the name, the tags "Worth adjusting" and "Medium impact" show, and under the field the default (20 per second) and a Higher and a Lower line. Type 0.5: allowed. Click **Discard changes**. In **Custom test**, set Rounds to 30. Good: red. Set it to 2: "Minutes between rounds" appears. Click **Show Custom on Test page**. Good: the Test page shows a Custom row under the 4 lengths. Click **Remove Custom** afterwards.
6. **Devices**: **Edit** "TP-Link Deco XE75 Pro", choose a server it uses now in "Pick a server it uses" (for example "Cloudflare 1.1.1.1 (UDP)"), click **Add**, and click **Save devices**. Good: the Deco's decision in Decide now counts the tests that suggested a change ("Tests that suggested a change: …") and speaks of keeping or changing the servers it uses now. Click **Restore built-in devices** afterwards.
7. Results > **Import 1.2.0 results** (under the list of tests): choose the folder with your 13 runs. Good: "Imported 13 tests.", and they appear in the list as "Imported from 1.2.0" and in Compare.

## 5. Where the results are

Each test writes a folder in `Documents\Resolvent\runs`. `report.html` opens in a browser, `summary.txt` is plain text, and `results.csv` opens in Excel.

## 6. Uninstall (optional)

Settings, Apps, Installed apps, Resolvent, Uninstall. Your results in `Documents\Resolvent` stay.
