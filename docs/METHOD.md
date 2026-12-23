# How Resolvent measures and scores

This document is for whoever changes the measurement. It states each rule, where it is in the code, and the evidence for it. The manual explains the same method for users.

## The question a test answers

A device sends its lookups to one server for weeks. The score estimates what one of those everyday lookups costs the device, in milliseconds. A recommendation needs four such tests, two at peak hours and two off-peak, on at least two days.

## What a test sends

| Rule | Value | Code |
| --- | --- | --- |
| Every server gets the same names | Common domains, repeats, and uncached zones are drawn once per test | `plan.py` |
| Order | Random over all servers, so a slow minute hits all of them | `plan.py`, `runner.py` |
| Bursts | Half of the common domains go in groups of 8, at most 10 groups per server and round. The groups are the same for every server | `BURST_SIZE`, `BURST_SHARE`, `BURST_MAX` |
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

## The score

`scoring.judge()` adds five parts. The first docstring in `scoring.py` has the formulas.

1. **Lookup time.** 80% common domains and 20% uncached. The slowest 1% is capped at the server's own 99th percentile.
2. **New connections.** The share in `connection_share` (0.2) times the extra time of a lookup that opens an encrypted connection first.
3. **Resent lookups.** The share of UDP lookups that needed the second packet, times the 1 second before it. The cap in part 1 would hide this, so it is removed there and counted here.
4. **Distant answers.** The mean extra connection time to this server's answers, times 3.
5. **Failed lookups.** The share of failed lookups, times 1,000 ms.

## Comparing two servers

One bootstrap with 400 draws serves all servers. Each draw picks the same names for every server. A server is tied with the fastest when the lower end of the 95% range of their difference is at or below zero, or when the difference is under 3 ms or 5%.

A name that one server failed to answer is filled in with that server's own typical value scaled by how slow the name is for the others. Without this, a server could look faster by failing on slow names.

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

## Known limits

- One PC on one line. The results hold for that network.
- The public servers are measured from the PC. A router with its own cache answers repeated lookups itself, whichever server it uses.
- The domain lists are chosen by hand. They do not record what a household looks up.
- Two servers of one DNS provider may share a cache. The analysis measures this and corrects it when it is beyond the margin of error.

## Changing the method

Compare the old and new rule on the same raw data (`raw.jsonl` keeps every lookup, and `analyze.py` can score old tests again). Add a row to the evidence above. Raise `METHOD` in `plan.py` when old and new tests no longer agree.
