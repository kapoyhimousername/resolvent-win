# How Resolvent measures and scores

This document is for whoever changes the measurement. It states each rule, where it is in the code, and the evidence for it. The manual explains the same method for users.

## The question a test answers

A device sends its lookups to one server for weeks. The score estimates what one of those everyday lookups costs the device, in milliseconds. A recommendation needs four such tests, two at peak hours and two off-peak, on at least two days.

## What a test sends

| Rule | Value | Code |
| --- | --- | --- |
| Every server gets the same names | Common domains, repeats, and uncached zones are drawn once per test | `plan.py` |
| Order | Random over all servers, so a slow minute hits all of them | `plan.py`, `runner.py` |
| Bursts | Half of the common domains go in groups of 8, at most 16 groups per server and round. The groups are the same for every server | `BURST_SIZE`, `BURST_SHARE`, `BURST_MAX` |
| Speed | 20 lookups a second in total, 2 per server, 1 per uncached zone. Mobile data: 5, 1 and 0.5 | `defaults/resolvent.toml` |
| Lost UDP packets | A second packet after 1 second, as Windows does | `transports.py` |
| Connections | DoT, DoH, DoH3 and DoQ keep one connection open. Separate lookups measure a new connection | `transports.py` |
| Timing | From sending the question to having the answer. DoH is timed at the HTTP request itself | `transports.py` |

A burst goes over the per-second limit for a moment. The limiter then goes into debt and the server rests, so the average stays at the limit (`pacing.py`).

## What is set aside

These moments count for no server, so none is blamed for the local network:

- the router's ping was three times its usual time and at least 30 ms above it
- the PC slept or the app itself ran late
- UDP lookups to at least 4 DNS providers, and at least a third of those sent, got no answer within 2 seconds. This rule does not apply when it would remove more than 30% of a test (`analyze.shared_loss`)
- most servers failed at once

A domain that no server can resolve is removed for all of them.

## Shared caches of one provider

The addresses and protocols of one provider can answer from one cache. The second lookup of a name is then faster, and a provider with many addresses in the test would look faster than one with a single address. So the test compares the lookups of common names that were a provider's first with its later ones. When the first ones took longer by more than 1 ms in the median, and the 95% range of that difference lies above zero, the difference is added to the later lookups (`analyze.py`). Each side needs 20 lookups.

The range comes from 20,000 draws (`stats.median_gap_ci`). Up to 31 December 2026 there were 300. In a real test on that day, the lookups of Google that came later were 3.4 ms faster, and 2.1% of the draws were at or below zero, which is under the limit of 2.5%. The 300 draws put the lower end at -0.35 ms and made no correction, so the score of Google was 2 ms too low. The second calculation (`tests/recount.py`) found it. Ties between servers rest on 400 draws and are stable: with other random numbers, at most 1 of 22 servers changed.

## What is checked before a test

`netcheck.examine()` asks for about 4 seconds, all at once.

| Check | How | Result |
| --- | --- | --- |
| All of port 53 is redirected | A lookup to 3 addresses that are reserved for documentation, 2 packets each. No server can exist there | Any answer means a redirect. UDP and TCP to public servers are left out |
| Only known servers are redirected | 1.1.1.1, 9.9.9.9, 8.8.8.8 and 94.140.14.140 are asked for the name of their server (`id.server`, class CHAOS) | At least 3 answers that are all the same mean a redirect |
| A protocol is blocked | Each chosen protocol is tried with 2 or 3 well-known servers | No answer from any of them, while the internet works, means that the network blocks it |
| IPv6 | A real lookup to 3 servers when the network is read | IPv6 can be chosen only when one of them answers |

IPv4 and IPv6 are checked apart.

The second check compares the answers with each other, because nobody promises their form. On 31 December 2026, a GitHub computer got `msp01` from Cloudflare, `res721.dfw` from Quad9, an error from Google and "no such name" from AdGuard. An earlier draft expected other forms, called a clean line redirected, and was caught by the build check. `tools/check_network.py` prints the raw answers of a line.

## When the internet drops out

`runner.py` checks every 15 seconds, and at once when most servers fail. The test then waits. It goes on after the connection was stable for a moment, asks every lookup again that was lost around the outage, and opens the encrypted connections anew. Each server therefore gets the same lookups as without the outage. The limits are 4 hours for one wait, and 3 tries for a lookup. The hour in which each lookup was answered is kept, so a test that slid from off-peak into peak hours counts for the hours in which most of it ran.

## The score

`scoring.judge()` adds five parts. The first docstring in `scoring.py` has the formulas.

1. **Lookup time.** 80% common domains and 20% uncached. The slowest 1% is capped at the server's own 99th percentile.
2. **New connections.** The share in `connection_share` (0.2) times the extra time of a lookup that opens an encrypted connection first.
3. **Resent lookups.** The share of UDP lookups that needed the second packet, times the 1 second before it. The cap in part 1 would hide this, so it is removed there and counted here.
4. **Distant answers.** The mean extra connection time to this server's answers, times 3. It needs 5 measured answers. A server with fewer gets the median of the others.
5. **Failed lookups.** The share of failed lookups, times 1,000 ms.

## Comparing two servers

One bootstrap with 400 draws serves all servers. Each draw picks the same names for every server. A server is tied with the fastest when the lower end of the 95% range of their difference is at or below zero, or when the difference is under 3 ms or 5%.

A name that one server failed to answer is filled in with the typical time of that name plus the server's usual distance from the typical time. Without this, a server could look faster by failing on slow names.

## Evidence

**Comparing by name (2.1.0).** Eight Thorough tests of one home network were split into halves in four ways each. The old rule compared ranges that were computed for each server alone.

| | Old rule | New rule |
| --- | --- | --- |
| Servers tied with the fastest, on average | 20.3 | 8.6 |
| Agreement of the two halves' rankings (rank correlation) | 0.72 | 0.78 |
| Servers one half calls slower and the other half does not confirm | 11.2% | 6.9% |

**20 lookups a second (2.1.0).** GitHub's Windows runners asked 18 servers over UDP and DoH, at 10 and at 20 lookups a second in turn, about 36,000 lookups in total.

| | 10 a second | 20 a second |
| --- | --- | --- |
| Median difference in lookup time per server | reference | −0.01 ms single, −0.06 ms in bursts |
| UDP lookups sent again | 0.45% | 0.52% |

Failures came in clusters from single providers and favored neither speed. This test ran in a data center. A slow home line can behave differently, and the mobile limits stay at 5 a second for that reason.

**Uncached zones (2.1.0).** In the same eight home tests, the slowest zone took 2.1 to 3.4 times as long as the fastest. Before 2.1.0 the zones were assigned in turn. Servers got different ones, and that moved scores without any difference between the servers.

**Resent packets.** In these tests, 0.8% to 5.5% of UDP lookups needed the second packet. At 2%, the wait adds 20 ms to the mean. That is more than the difference between most good servers.

**Connection share.** Zhu et al. (IEEE Symposium on Security and Privacy, 2015) found that 60% to 80% of client lookups reuse a connection with an idle timeout of 60 seconds. Lookups in a burst share one connection. The value 0.2 is the low end of the new connections in that range. It is a judgment, and a setting.

**Failed lookups.** Windows asks the next DNS server after 1 second (Microsoft, "DNS client resolution timeouts").

**The app's own share of the time.** On a two-core machine, a lookup in a burst waits about 1 ms longer over UDP and DoT, and 2 to 4 ms longer over DoH, because the app encrypts and reads the answers one after another. The effect is the same for every server of one protocol.

**The domain lists (3.0.0).** 95 names joined the 167 that were on. None was removed or moved.

| Step | Source |
| --- | --- |
| Websites | The Chrome ranking (CrUX) of November 2026 for the Philippines and 10 Asian countries gave the candidates. Each chosen website is in the Philippine top 1,000 or, for `asia-popular`, in the top 1,000 of at least 3 other Asian countries. Two are exceptions, `www.airasia.com` and `www.mobilelegends.com`. They are in the Philippine top 5,000. The exact name was taken from the ranking, for example `clearance.nbi.gov.ph` |
| Servers of phone apps | Cisco's Umbrella list of 31 December 2026 ranks the names that devices look up, apps included. Names were taken from there for the apps that the lists already covered, and for GCash, Maya, BPI, TikTok, Viber, Spotify, YouTube, Discord, X and Apple |
| Left out | Websites that copy films or books, names that change every few weeks, and single universities |
| Check | `tools/verify_domains.py` looks up every name with 4 resolvers. On 31 December 2026, 301 of 302 had an address. The one without is `conduit.com` in the old list `legacy`, which is off |

A Standard test at home grew from an estimated 6.0 to 8.2 minutes, and a Thorough one from 11.5 to 15.5. Bursts still take half of the names, so a server now gets up to 16 of them instead of 10.

**A second calculation (3.0.0).** `tests/recount.py` computes the results of a test again from its raw records. It was written from this document and shares no code with the app. On 31 December 2026, it compared 4,086 numbers of 9 tests and found no difference. `tests/test_truth.py` runs it in every build, on tests against made-up servers whose delays and faults are known.

**How sure a range is (3.0.0).** Two servers with a known difference were simulated 150 times for each of 5 differences, with 150 names, 1.5% resent and 0.4% failed lookups. The 95% range held the true difference in 91% to 96% of the simulations. Two equal servers were called tied in 91%. One test can therefore see a difference that is not there in about 1 of 11 cases, which is a reason why a recommendation needs 4 tests.

## Known limits

- One PC on one line. The results hold for that network.
- The public servers are measured from the PC. A router with its own cache answers repeated lookups itself, whichever server it uses.
- The domain lists are chosen by hand. They do not record what a household looks up. The rankings behind them come from Chrome and from companies that use Umbrella.
- Two servers of one DNS provider may share a cache. The analysis measures this and corrects it when it is beyond the margin of error.
- The range of a difference holds for one pair of servers. In simulations with 14 and 28 equal servers, 15% to 45% of them were called slower than the fastest. Scores are not affected. Found on 2 January 2027 (`docs/research-dns-tools.md`), planned in `docs/future-releases.md`, section 6.

## Changing the method

Compare the old and new rule on the same raw data (`raw.jsonl` keeps every lookup, and `analyze.py` can score old tests again). Add a row to the evidence above. Raise `METHOD` in `plan.py` when old and new tests no longer agree.
