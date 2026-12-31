# The router test

How Resolvent tests the owner's Converge network behind the Flint 2 (OpenWrt, AdGuard Home, SmartDNS). The section is called **My router** in the app. Resolvent 1.2.0 for Linux did this first, and this page lists everything taken from it, what was missing, and what is new.

## Using it

**Open it.** Press the version number in **About** 7 times and enter the PIN. **My router** then stands in the sidebar until Resolvent closes. The section can be opened on any network, but it connects only to the saved router.

**Set it up, once on each PC:**

1. The address is 192.168.254.1. **Read the key** asks the device there for its SSH key and sends nothing else.
2. Compare the fingerprints with the table below, then tick the box.
3. Enter the SSH password, and the user and password of AdGuard Home. **Remember the passwords** puts them into Windows Credential Manager or the keyring of the desktop. Without it, they stay until Resolvent closes.

The setup belongs to one user account on one PC. Resolvent does not read the SSH settings, aliases or keys of the PC. An update or a new installation keeps the setup, so after the PIN the page of the router opens at once. On another PC, the setup comes first. If the password store of a PC does not work, the passwords stay until Resolvent closes, and **Enter passwords again** in **Access** takes them the next time. On a PC of someone else, leave **Remember the passwords** off, or use **Lock and forget** at the end.

**Test.** The page has the same choices as the Test page, with lists and settings of their own. What the router blocks is gray, with the reason. The strip shows the next 24 hours: the test waits during a change of the speed limit, a restart or the power cut of the modem, and goes on afterwards. Change the time of the power cut there when the smart plug changes.

**Results.** The network is called "My router" in Results, Compare and Decide. A test gives two answers for the router: how fast its own tiers are, and which servers SmartDNS should have. For the second, the app takes the measured times of each lookup and works out how fast SmartDNS would be with these servers, with each one replaced, with one more and with one fewer.

**Lock and forget** in **Access** deletes the passwords, the key and the setup. Lists and tests stay.

The section opens with 7 presses on "Version 3.0.0" in About, the line under the name Resolvent. The version at the bottom of the sidebar does nothing. Each press answers with a ring of light, and from the third press on, small drops count them. A press counts anywhere within about 20 px of the text and also when the pointer slides. More than 3 seconds without a press start the count again.

Two reminders exist while the section is closed and no test runs. Light runs over the version number every few seconds while About is open. On the other pages, a small drop of glass appears beside About 20 seconds after the start and then every 3 minutes, for 8 seconds.

## The network

Read from the router on 31 December 2026 at 14:20.

| Part | Value |
| --- | --- |
| Router | GL.iNet GL-MT6000 (Flint 2), OpenWrt 24.10.8, address 192.168.254.1 |
| SSH | dropbear 2024.86, port 22, login as root with a password |
| Host keys | ed25519 `SHA256:PCCNUkvZ90ZzjISGhsGnO0g3wqC8ZLGVGtB+BDP+Woc`, RSA `SHA256:/gIVOUgwmLQQogAI17PHsqnYmpn49VPA2eNGzMQS7kk` |
| AdGuard Home | 0.107.78, DNS on port 53, web interface on port 8080 without TLS. 5 wrong passwords lock it for 15 minutes |
| SmartDNS | Package 1.2026.08.05, DNS on port 5335, 7 upstreams over DoH, asks all of them at once |
| dnsmasq | 2.93, DNS on port 54, only for `.lan` names. Two processes |
| Speed limits | 250/200 Mbps from 18:01, 340/300 Mbps from 23:01 (cron) |
| Reboot | 05:05 on the 1st and 15th, when the router has been up for more than an hour (cron) |
| Watchdog | Every 3 minutes. Sets `/tmp/wan_outage` while the internet is down, and restarts SmartDNS and AdGuard Home after it |
| Modem | A smart plug cuts its power every day at 4:30. It comes back at about 4:38, and on some days not before 8:00. The router's schedule does not show this |

| Upstream | Address | Name for TLS | Path |
| --- | --- | --- | --- |
| AliDNS | 223.5.5.5 | dns.alidns.com | /dns-query |
| Google | 8.8.4.4 | dns.google | /dns-query |
| Cloudflare | 1.0.0.1 | cloudflare-dns.com | /dns-query |
| Quad9 with ECS | 9.9.9.11 | dns11.quad9.net | /dns-query |
| Control D | 76.76.2.11 | freedns.controld.com | /p0 |
| AdGuard, unfiltered | 94.140.14.140 | unfiltered.adguard-dns.com | /dns-query |
| OpenDNS Sandbox | 208.67.220.2 | sandbox.opendns.com | /dns-query |

The first six have the address in `ip` and the name in `host_name`. OpenDNS Sandbox has the name in `ip` and the address in `addition_arg` (`-host-ip`). The app reads both forms.

## What the network does to a test

| Path | What happens | What the test does |
| --- | --- | --- |
| UDP and TCP port 53 to a public server | The router answers itself (DNAT to AdGuard Home) | Not measured. The router's own tiers are measured in their place |
| DoT and DoQ (port 853), DoH3 (UDP port 443) | Refused by the firewall | Gray, with the reason |
| DoH (TCP port 443) | Goes out directly | Measured by address, with the right TLS name, over one connection that stays open, as SmartDNS uses it |
| AAAA and HTTPS lookups | Answered by the router without asking an upstream | Left out. The test sends A lookups |
| Names of DoH servers | Some are blocked by AdGuard Home | Never looked up through the router |

AdGuard Home filters most devices. Names it blocks are shown as blocked. They count neither as failures nor toward speed. Nothing in the test turns the filter off, and nothing changes the router.

## What the app does on the router

Only these commands, all of which read. They are fixed texts in `src/resolvent/router/`.

| When | Read |
| --- | --- |
| At setup and before each test | Version, SmartDNS settings, cron schedule, ports, AdGuard Home's settings that matter for the test |
| Every 60 seconds during a test | Uptime, outage flag, process numbers of AdGuard Home, SmartDNS and dnsmasq, clock, speed limit |
| After a test | AdGuard Home's query log for the names of this test, through its web interface |

## Guards

| Event | Before a test | During a test |
| --- | --- | --- |
| Outage flag set | The test does not start | Waits until the internet is back and stable |
| Router started less than 10 minutes ago | The test does not start | A reboot is waited for like an outage. The test goes on 10 minutes after the start |
| Speed switch or reboot in the schedule | The page shows whether the test would cross it | Pauses from 3 minutes before to 5 minutes after (reboot: 5 before, 15 after) |
| Modem power cut (editable, 4:28 to 4:40 at first) | Shown like the schedule | Pauses |
| A service restarted, or the speed limit changed | | Pauses for 60 seconds and leaves that minute out |
| VPN carries the traffic | The test does not start | The test stops, because the network changed |

## Taken from 1.2.0

- Host key first, then the password. A different key at the same address means that nothing is sent.
- One wrong password for AdGuard Home ends the attempts of that test.
- The race: which upstream answers first for each name, what each one adds, and every swap.
- The decision across tests at peak and off-peak times.
- Query log times of AdGuard Home for uncached names.
- A note when the last test on this network ended less than 6 hours ago, because SmartDNS keeps names for 6 hours.

## New in 3.0.0

- Everything 2.1.0 measures better: the same uncached zones for every server, bursts, resent lookups, spikes and pauses of the PC set aside, noticeable differences.
- Upstreams, ports and schedule come from the router.
- The modem's power cut has a protected time.
- Lost lookups are asked again after an internet loss.
- One upstream more and one fewer are simulated.
- The test runs on Windows and Linux.
