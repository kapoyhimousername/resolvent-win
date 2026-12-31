# The router test

How Resolvent tests the owner's Converge network behind the Flint 2 (OpenWrt, AdGuard Home, SmartDNS). The section is called **My router** in the app. Resolvent 1.2.0 for Linux did this first, and this page lists everything taken from it, what was missing, and what is new.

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
