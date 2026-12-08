# Checking a build on your PC

Use this page when you receive a new Resolvent installer during development. It takes about 10 minutes. The user manual is [docs/MANUAL.md](MANUAL.md).

## Before you start

- Use a Windows 11 PC on a network that Resolvent may test: the PLDT network with the Deco, another home network, or a phone hotspot.
- On the Converge network with the Flint 2 router, the test refuses to start. That refusal is correct, so you can use that network to check the lock, but not to check a test.
- If your antivirus decrypts HTTPS (some call this "encrypted web scan" or "HTTPS scanning"), the test refuses to start until you turn that off.

## 1. Install

1. Run `Resolvent-2.0.0-win-x64-setup.exe`.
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
- A line starting with `Best single server:` names the fastest resolver and the ones tied with it.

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
2. Open Resolvent from the Start menu. Good: a panel with the logo says "Reading your network" for a few seconds, then the Test page appears. If Windows asks about location, allow it.
3. Look at the taskbar. Good: the Resolvent icon (not a blank or generic icon) shows while the app is open, and again after you pin it, close it, and open it from the pin.

### 4.2 The Test page

1. Current network card. Good: the path shows This PC (Wi-Fi), the router 192.168.254.1 with the Deco's hardware address, PLDT as the provider, and This network's DNS 94.140.14.49, 94.140.14.59.
2. On the IdeaPad (DNS typed into Windows), a card says "You typed DNS servers into Windows" with 8.8.4.4, 1.1.1.1 in use and 94.140.14.49, 94.140.14.59 handed out. On GELOL that card does not show.
3. Wi-Fi signal card. Good: signal, band, channel, and Wi-Fi standard.
4. Click **Edit this network**, name it "PLDT Deco", and click **Save**. Good: the card shows the new name. Close Resolvent, open it again, and the name is still there.
5. Press Tab repeatedly. Good: a blue ring moves from control to control, and the page scrolls to keep it in view.

### 4.3 The locked network (Converge Wi-Fi or cable)

1. Switch the PC to the Converge network while Resolvent is open. Good: within a few seconds the network card changes by itself, the router shows the Flint 2's hardware address, a message says testing is turned off, and **Start the test** stays off.
2. Switch back to the PLDT Wi-Fi. Good: the PLDT Deco name returns, and **Start the test** works again.

### 4.4 Window sizes and Windows settings

1. Snap the window to each Snap layout zone (hover over the maximize button), including a quarter of the screen. Good: nothing is cut off or overlaps, and every page scrolls when it needs to.
2. Drag the window to its smallest size. Good: it stops at a small size, and the sidebar shows icons only.
3. Settings > Accessibility > Text size: move it to 150% and click Apply, with Resolvent open. Good: Resolvent's text grows within a second, with nothing cut off. Move it back afterwards.
4. Settings > Personalization > Colors: switch Transparency effects off and on, with Resolvent open. Good: with it on, the window background (the sidebar and the space around the cards) has a soft tint of your wallpaper's colors, the title bar has the same tint, and both shift a little as you drag the window across the wallpaper. Click another window: the tint turns into a plain color until you click Resolvent again. With transparency off, the background is a plain color.
5. With transparency effects on, maximize the window, restore it, and maximize it again. Good: no box or strip of another shade anywhere, including in the sidebar.
6. In Resolvent's Settings, try Automatic, Light, and Dark. Good: the whole window and the title bar follow.

### 4.5 A test through the window (about 6 minutes, PLDT Wi-Fi)

1. On the Test page, choose **Quick**, keep the default resolvers and protocols, and click **Start the test**.
2. Safety check 1 is red and names Bitdefender. In Bitdefender, open Protection, click Settings in the Online Threat Prevention panel, and turn off **Encrypted web scan**. Click **Check again**. Good: no red box about decrypted HTTPS. Tick the box and click **Continue**.
3. Tick and continue through checks 2 to 4. Good: each Continue stays off until you tick its box.
4. While the test runs, switch to another window. Good: Resolvent's taskbar button shows a green progress bar, and it flashes when the test ends.
5. Turn **Encrypted web scan** on again.
6. While it runs. Good: a radar dial with tick marks fills as the test goes, with "m:ss of m:ss" and the minutes left in the middle, and four tiles beside it (Lookups, Failed, Time set aside, Pace).
7. Click **Open the results**. Good, from the top: the **Best for this network** card with the radar behind it, two bars (the best against your network's DNS), a green line such as "−5 ms per everyday lookup compared with your network's DNS (13% faster)", and the evidence segments. Then the headline, the device cards (try **Same company**), the ranking (try the protocol filter and the sorting, then click a row: the Details card shows its score split in three colors), the two line charts (hover one: a crosshair and the values show), Steady or jumpy, the best of each protocol, the name-by-name grid (hover a cell), the table (click **Show the table**, sort a column, then **Copy as a table** and paste into Excel), and the notes. The window title names the test.
8. Click **Open the report**. Good: the same cards in your browser, with the radar, the charts and the grid, and "Made with Resolvent 2.0.0 by Vince Retutal" at the bottom. Click **DoH** above the ranking: only DoH rows stay. Press Ctrl+P. Good: every details section is open, no row is split between pages, and the colors show in the preview.
9. Click **Compare**, then **Pick the tests Decide counts**. Good: a "Before you compare" card naming one network and the provider, a line chart from test to test, peak against off-peak bars, and the table with rank changes such as "#3 → #1". A test run within 6 hours of the one before is marked warm.
10. Click **Decide**. Good: the three tiles, a **Next** line, one decision card per device with "Won N of N tests" segments and a line comparing with your network's DNS, and the **Test by test** grid (green, gray, red cells with ranks). The list of how often each resolver tied with the best runs from the most ties to the fewest.

### 4.6 Settings and import

1. Settings > **Resolvers** > **Add a resolver**. Type `tls://1.1.1.1` in the servers box. Good: the line turns red and says encrypted DNS needs the server's name, and **Add** stays off. Click **Show the examples**, then click `94.140.14.140`: it is added and explained as plain DNS over UDP and TCP. Replace the box with `9.9.9.9`, give the name "Test", and click **Check what this server supports**. Good: within 10 seconds UDP and TCP answer, and the encrypted ones say they need the name. Change the line to `tls://dns.quad9.net` and check again. Good: DoT answers. Click **Add**. Good: it appears in the list as yours, and on the Test page.
2. On a built-in resolver, click **Show the servers**, then **Make a copy**. Good: the editor opens with its lines and fixed addresses. Cancel.
3. **Hide** a resolver, then **Show** it. Good: it leaves and returns on the Test page.
4. **Names**: **Edit** a list, add a line `not a name!` and a line `https://Example.ORG/page`. Good: the first is red and **Save the list** is off, the second is accepted as example.org. Remove the bad line, click **Clean up**, then **Cancel**.
5. **Limits and scoring**: type 13 in "Lookups per second in total" (home). Good: red, "Allowed: 0.5 to 12", and Save stays off. Type 0.5: allowed. Click **Undo my edits**. In **Custom**, set Rounds to 30. Good: red. Set it to 2 and click **Add Custom to the Test page**. Good: the Test page shows a Custom row under the four lengths. Click **Remove Custom** afterwards.
6. **Devices**: **Edit** "TP-Link Deco XE75 Pro", pick a server it uses now (for example Cloudflare UDP 1.1.1.1), and **Save the devices**. Good: Decide's Deco card now speaks of keeping or changing what it uses. **Put back the built-in devices** afterwards.
7. Results > **Import 1.2.0 results** (under the list of tests): choose the folder with your 13 runs. Good: "Imported 13 tests", and they appear in the list and in Compare.

## 5. Where the results are

Each test writes a folder in `Documents\Resolvent\runs`. `report.html` opens in a browser, `summary.txt` is plain text, and `results.csv` opens in Excel.

## 6. Uninstall (optional)

Settings, Apps, Installed apps, Resolvent, Uninstall. Your results in `Documents\Resolvent` stay.
