# Checking a build on your PCs

Use this page when a new build of Resolvent is ready to try, before its release. It names what a build server cannot check: your networks, your router, your desktops and your eyes. The user manual is [MANUAL.md](MANUAL.md).

Write down every step that looks different, with a picture, and send them together.

| Part | Where | Time |
| --- | --- | --- |
| 1. Fedora | ThinkBook | 10 minutes |
| 2. Windows | One Windows 11 PC, then the second one for steps 1 and 2 | 15 minutes |
| 3. A test | Any PC on the PLDT network | 15 minutes |
| 4. Internet loss | The same PC | 15 minutes, of which 12 are waiting |
| 5. IPv6 | A PC on the phone hotspot with Globe Postpaid | 10 minutes |
| 6. My router | A PC on the Converge network | 25 minutes |

## 1. Fedora

1. If Resolvent 1.2.0 is still installed, remove its program. Its settings and reports stay:

   ```
   rm ~/.local/share/applications/resolvent.desktop ~/.local/bin/resolvent
   rm -r ~/.local/share/resolvent
   ```

2. Install the package in the folder with the RPM:

   ```
   sudo dnf install ./resolvent-3.0.0-1.noarch.rpm
   ```

   Good: `Complete!`. Bad: an error about a missing package. Send the whole output.

   If an earlier build of the same version is installed, `install` keeps it. Use this instead:

   ```
   sudo dnf reinstall ./resolvent-3.0.0-1.noarch.rpm
   ```
3. Run the self-test:

   ```
   resolvent --version
   resolvent --self-test --out ~/rv-selftest.json
   grep -E '"(name|status|passed)"' ~/rv-selftest.json
   ```

   Good: `Resolvent 3.0.0` with the build that you were given in brackets, no `"fail"`, and `"passed": true` at the end. Three checks say `"skip"`, because they exist only on Windows.
4. Open Resolvent from the app overview. Good: the overview, the dock and Alt+Tab show the Resolvent logo. Bad: a plain or gray icon.
5. In GNOME Settings, switch between Light and Dark with Resolvent open. Good: the window follows within a second.
6. Drag the window to a quarter of the screen and back. Good: nothing is cut off, and at a small width the panel with **Start test** becomes a bar at the bottom.

## 2. Windows

1. Run `Resolvent-3.0.0-win-x64-setup.exe`. A test build has no signature, so Windows warns: click **More info**, then **Run anyway**. Good: it installs over 2.1.0, and your tests and network names are still there.
2. Start it from the last page of the installer. Good: the taskbar shows the Resolvent icon at once, and again after you pin it, close it and open it from the pin.
   The last line of **About** names the build. It has to be the one that you were given.
3. In PowerShell, run the self-test:

   ```powershell
   $exe = "$env:LOCALAPPDATA\Programs\Resolvent\Resolvent.exe"
   Start-Process $exe -ArgumentList '--self-test','--out',"$HOME\rv-selftest.json" -Wait
   Get-Content "$HOME\rv-selftest.json" | Select-String '"name"|"status"|"passed"'
   ```

   Good: every status is `"pass"`, and `"passed": true` at the end. The check `router_parts` also shows that Windows Credential Manager works.
4. Settings > Accessibility > Text size: move it to 150% and click Apply, with Resolvent open. Good: the text grows within a second, and nothing is cut off. Move it back.
5. Settings > Accessibility > Visual effects: turn Animation effects off. Good: pages only fade. Turn it on again.

## 3. A test on the PLDT network

1. Network card. Good: the router 192.168.254.1 with the Deco's hardware address, PLDT as the internet provider, and Automatic DNS 94.140.14.49, 94.140.14.59.
2. Open each line of the Test page once. Good: it opens in place, and the line shows what is chosen. The mouse wheel scrolls the page wherever the pointer is.
3. Choose **Standard**, keep the rest, and click **Start test**. Confirm the 4 safety checks. On a PC with Bitdefender, turn off **Encrypted web scan** first and on again after the test.
4. While it runs, switch to another window. Good: the taskbar button shows the progress. On GNOME, a notification comes at the end.
5. Click **View results**. Good: the name of the test and the views **Overview**, **Charts** and **All numbers** stay at the top while you scroll.
6. Click **Open report**. Good: one page in the browser that looks like the window, with a sidebar, the same 3 views and "Resolvent 3.0.0" at the bottom.
7. Click **Decide**. Good: earlier tests are listed as not counted ("pre-3.0.0"), and it asks for new ones.

## 4. Internet loss

1. Start a **Standard** test on the PLDT network.
2. After a minute, unplug the cable between the Deco and the modem (or switch the modem off). Good: within about 20 seconds, the page says that it waits for the internet. The PC stays connected to the Wi-Fi.
3. Wait 10 minutes. Good: a red dialog appears over the blurred window and shows the time. **Close** closes it, and the test keeps waiting.
4. Plug the cable in again. Good: the test goes on by itself within about a minute. At the end, no server has a pile of failed lookups from the outage.

Unplugging for less than 10 minutes tests everything except the dialog.

## 5. IPv6

1. Connect a PC to the phone's hotspot with Globe Postpaid, which has IPv6 on the phone.
2. Open Resolvent and look at **Internet protocol**. Two results are possible, and both are correct when they match the network:
   - IPv6 can be chosen: the hotspot passes IPv6 on. Run a **Quick** test with **IPv4 and IPv6**, all resolvers and all protocols, and send the test folder. It is the first real check of the IPv6 addresses in the list.
   - IPv6 is gray: the hotspot gives this PC only IPv4. In November 2026, the iPhone's hotspot gave Windows IPv6 in 2 of 3 tries with Globe, and none with DITO. Turn the hotspot off and on once and try again.

## 6. My router

[router-test.md](router-test.md) describes the section and its setup. On the Converge network:

1. Before you open the section, look at the normal Test page. Good: nothing is gray because of the router. A test would leave out UDP, TCP, DoT, DoH3 and DoQ with their reasons.
2. Open **About** and press "Version 3.0.0" under the name 7 times. Good: each press gives a ring of light, and small drops count from the third one on. The dialog for the PIN opens. Enter a wrong PIN first. Good: the drops shake, and the section stays closed. Then enter the right one.
3. Set up the router. Good: the page shows the 2 fingerprints of `router-test.md`. Compare them before you go on.
4. Good after **Save and connect**: "The router is ready. SmartDNS uses 7 servers.", the speed limits, and the next 24 hours with the modem's power cut.
5. Look at the normal Test page again. Good: it is gray and leads to My router.
6. Run a **Quick** test there, and later a **Standard** one.
7. Close Resolvent and open it again. Good: My router is gone from the sidebar. After 7 presses and the PIN, everything is as it was, and no password is asked.
8. On the PLDT network, open the section. Good: it says that this PC is not on the router's network, and it sends nothing to the Deco.

## Where the results are

Each test writes a folder in `Resolvent/runs` in your documents folder. For a fault, send the whole folder of the test. `engine.log` in the settings folder helps when a test did not start. It contains no passwords.
