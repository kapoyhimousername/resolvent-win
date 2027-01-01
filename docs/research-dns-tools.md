# Research on other DNS test tools

State of 2 January 2027. This document compares Resolvent 3.0.0 with other tools and says which of their strengths fit. The release plan in it is a proposal. The owner has not decided on it yet.

## What was read

| Tool | Version | How it was read |
| --- | --- | --- |
| GRC DNS Benchmark v2 | Release 5, 24 April 2026 | The program itself, its built-in help, 20 pages of its website, its public server statistics, and 12 topics of its user forum |
| DNSbench (Esl1h) | 0.2.1 | Documents on method, scoring and use |
| dnstat, dnspyre, dnsdiag | Sources of October to December 2026 | Documents |
| dnsperf and resperf, flamethrower, q, doggo, dnslookup, dnsproxy | Current sources | Documents |
| namebench, dnsperftest, DoHSpeedTest | Sources | Documents. namebench is no longer maintained |
| DNS Benchmark+ for iPhone and Mac | 3.0.2, 11 December 2026 | Its App Store page |
| dnscheck.tools, DNS Jumper, Control D speed test, dnschecker.org | Websites | Their pages |

GRC's program is paid software. Nothing of it is in this repository: no file, text, server list or code.

## A fault in Resolvent found on the way

GRC's program compares many servers with one and uses the usual 95% limit for each. With many servers, some differences pass that limit by chance. The same question was then put to Resolvent, and its rule has the same weakness.

`scoring.tied` compares each server with the fastest one. The fastest one was picked because its number is the lowest, and with many servers the lowest number is partly luck. There is a second cause. A server without a resent or failed lookup gets no uncertainty for them at all (`judge` skips the draw when the count is 0), although the next test may well have one.

The app's own `judge` and `tied` were run on made-up tests in the size of a Standard test: 262 names, 30 uncached lookups, 40 repeats, and the margin of 3 ms or 5%. The table shows how many of the servers that are as fast as the fastest get called slower in one test.

| Resent and failed lookups | 2 servers | 14 servers | 28 servers |
| --- | --- | --- | --- |
| None (encrypted DNS) | 2.5% | 15% | 19% |
| 0.8% and 0.2% | 2.5% | 32% | 45% |
| 1.5% and 0.4% | 3.3% | 21% | 38% |
| 3% and 0.4% | 2.5% | 21% | 32% |

Each cell rests on 24 to 60 made-up tests, so it can be off by several points. `METHOD.md` gives "1 of 11" for two servers. That figure is right for two and was never checked for more.

**Effect.** Scores do not change. The list of servers that are tied with the fastest is too short. Decide needs a server to be tied in 3 of 4 tests. When a good server is missed in 32% of the tests, it fails that rule in 38% of the cases. When it is missed in 5%, it fails in 1.4%. The fault can therefore leave out a good server or end in "none is recommended". Servers that are 25 ms slower are recognized either way.

**Fix tried.** Two changes together bring the wrong calls down to 9% or less in every case above:

1. One joint range for all comparisons at once, from the same 400 draws (statistics calls this "multiple comparisons with the best").
2. A count of 0 gets the uncertainty that its number of lookups allows.

The cost is a longer list of ties. Of the servers that are 10 ms slower, one test at 1.5% resent lookups finds 46% instead of 74%. Of those that are 25 ms slower, it still finds at least 99%, except at 3% resent lookups, where it finds 85% instead of 96%.

**Still to check:** real tests of the owner, split into halves as in 2.1.0, and the rule for swaps in `race.py`, which also picks the best of many options.

## DNS Benchmark v2

### What it does well

| Strength | In Resolvent 3.0.0 | Verdict |
| --- | --- | --- |
| Ends with conclusions in sentences and with actions: a dead server, only one server, a slow router | Main results, a verdict for each device, and Decide. A dead or single server of the network is only in the list "Not ranked" | Adapt: one finding about the network's own DNS |
| Keeps any server at the top, and opens a copy of the page beside the live one. Both serve to compare two servers | Every server is compared with the fastest and with Automatic DNS. Two others cannot be compared | Adapt: compare any two servers, with the 95% range |
| Shows facts about a server: validates DNSSEC, redirects missing names, blocks private addresses, owner | Redirected names and the provider. The rest is missing | Adapt as information, outside the score |
| Leaves out far slower servers before the test, so the run is short | Every server gets the full test. A failing one is stopped | Possible, useful only with long lists |
| Runs without a window and writes a log, for tests at set times | Terminal command with exit codes. Nothing starts a test at a set time | Adapt: plan the tests that a recommendation needs |
| Live bars, sorted while the test runs | Live list of median times, and the dial | Present |
| Stops when the internet is lost, and can go on later | Waits up to 4 hours, goes on by itself, and asks the lost lookups again | Present, and further |
| Asks before the run what to test, how long, and how fast | Test page with times for each length | Present |
| Saves tables as CSV, text and pictures | CSV, text, copy for spreadsheets, and a report | Present |
| Own lists of servers and domains | Both, with a check of every line | Present |
| One file of 234 KB without an installer | Installer, RPM and tar.gz | Not possible with Qt and six protocols |
| Scans 4,909 servers for the nearest 50 | No scan | Leave out (below) |

### What it does worse

| Point | Evidence |
| --- | --- |
| It measures a router or Pi-hole without its cache | Its lookups carry the DNSSEC flag (DO) by default. dnsmasq with DNSSEC off does not answer those from its cache. In a check with dnsmasq 2.91 and an upstream of 30 ms, 10 repeated lookups took 31.4 ms each with the flag and 0.4 ms each with Resolvent's lookups. A forum user found the cause in 2026 |
| Different conclusions from run to run | A forum topic asks why every run ends differently. The maker answers that the default number of lookups is a compromise between time and consistency. In 40 simulated runs of its rule, 100 servers of equal speed gave up to 22 "significantly faster" ones. With a small difference from run to run (1.5 ms per server), the median was 19 |
| It compares with the slowest server of the system only | Its help says so. The text then reads like a judgment of all of them |
| Averages only | No median, no slowest 10% or 1% |
| Every kind of lookup counts one third | A third of the score is names that do not exist under `.com`. Devices rarely ask for those |
| Domain list of 2009 | Friendster, Myspace and Photobucket are still in it |
| No DoQ, DoH3 or TCP, and no Linux version | The maker put DoQ off. HTTP/3 was taken out again |
| It does not look at the answers | A server that sends you to a distant copy of a website is not recognized |

### Why the scan for nearby servers does not fit

- The list names servers by address alone. Nobody vouches for who runs them or what they record. GRC says this itself.
- GRC publishes how often each server was among the 200 fastest of a user. Of the 4,909, 2,770 (56%) got there in less than 1% of the scans. The top of the list holds Google, OpenDNS, NTT, Lumen and Hurricane Electric, which a person can add by hand.
- Lists from the internet were declined on 31 December 2026 (`decisions.md`).
- The scan takes about 15 to 40 minutes and sends the 200 fastest back to GRC by default. Resolvent sends nothing about a user.

## Other tools

| Idea | Tool | Verdict |
| --- | --- | --- |
| The network distance of the answers | DNSbench calls it the metric nobody else measures. DNS Benchmark+ has it too | Present. DNSbench measures it with a connection to port 443 from the same run, as Resolvent does |
| DNSSEC check with a control question, asked three times | DNSbench | Adopt this form. One large provider answered 9 of 10 times one way and once the other |
| The place that answers (`id.server`, NSID) | dnsdiag, q, DNS Benchmark+ | Adopt. It explains why a server is slow, for example when Singapore answers instead of Manila |
| Whether a server passes on part of the user's address (ECS) | DNS Benchmark+, DNSbench | Adopt as a fact. The list states it by hand for 7 resolvers today |
| The server's own reason for an error (Extended DNS Errors, RFC 8914) | dnsdiag, dnspyre | Adopt. The answer already has room for it, so no lookup is added |
| A dead server costs 5 lookups instead of the full number | DNSbench | Present in another form: pause, then stop |
| History of one server over time | DNSbench, DNS Benchmark+ | Present in Compare |
| Repeat every N minutes with an alarm | DNSbench | Leave out. That is monitoring, and the router already has its own watchdog |
| Weights for privacy or blocking in the score | DNSbench, DNS Benchmark+ | Leave out. Such a score mixes a measurement with an opinion |
| Blocking of ads measured by a list of names | DNS Benchmark+ | Leave out. The filter tags and the count of blocked lookups cover it |
| Load tests with thousands of lookups a second | dnsperf, resperf, flamethrower, dnspyre | Leave out. They are for a person's own servers |
| Changes the DNS settings of the PC | DNS Jumper | Leave out. Resolvent only measures |
| DNSCrypt and ODoH | q, doggo, DNS Benchmark+ | Leave out. None of the devices in the list uses them |
| Tests in a browser | Control D, dnschecker.org, DoHSpeedTest | Leave out. A browser can only use DoH |

Four studies on encrypted DNS (Hounsel et al. 2020 and 2021, Kosek et al. 2023, Bielefeld et al. 2026) were checked by their abstracts. They agree with the method: reused connections remove most of the cost of encryption, and DoQ and DoH3 perform alike. Nothing in them calls for a change.

## Proposed release 3.1.0

Every point applies to Windows and Linux. The order is the order of the work.

| No. | Point | Size | Risk |
| --- | --- | --- | --- |
| 1 | Rule for ties with many servers (above) | Medium | Changes verdicts of old tests, scores stay |
| 2 | The two fixes of `future-releases.md`, sections 4 and 5 | Small | Low |
| 3 | Plan the remaining tests: the app starts them at peak and off-peak hours while it is open | Large | The PC has to stay awake, and the safety checks need a rule |
| 4 | Facts about each server: the place that answers, DNSSEC, ECS | Medium | Needs test names of other people's domains |
| 5 | Compare any two servers with their 95% range | Small | Low |
| 6 | One finding about the network's own DNS: a server that does not answer, or only one server | Small | Low |
| 7 | The server's own reason for an error | Small | Low |
| 8 | A test that Resolvent's lookups never carry the DNSSEC flag, and a note in the manual that made-up names can set off an intrusion filter (reported for UniFi) | Small | None |

**Left for later:** an early stop for far slower servers. It matters only with "Select all" (UDP and DoH on IPv4: 60 servers and 20 minutes for Standard, 126 servers and 44 minutes for Thorough). In a simulation with a made-up mix of 40 servers, half could stop after 30% of the lookups, and none of the fast ones was lost. The default of 14 resolvers gains little.

**Left out:** a check whether a server blocks private addresses (DNS rebinding). Routers do this, OpenWrt by default. Few public servers do.

## Questions for the owner

1. The scope: all eight points, or fewer?
2. Planned tests: is it enough that the safety checks are confirmed once when the plan is made, and that the app checks again for decrypted HTTPS and a VPN before each test?
3. Planned tests: only for the Test page, or for My router too?
4. Are the test folders of 3.0.0 available to check point 1 on real data?
