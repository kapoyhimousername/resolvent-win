# Checking a build on your PC

Use this page when you receive a new Resolvent installer during development. It takes about 10 minutes. The full user manual comes with the window in Stage 2.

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

## 4. Where the results are

Each test writes a folder in `Documents\Resolvent\runs`. `summary.txt` is the easiest to read, and `results.csv` opens in Excel.

## 5. Uninstall (optional)

Settings, Apps, Installed apps, Resolvent, Uninstall. Your results in `Documents\Resolvent` stay.
