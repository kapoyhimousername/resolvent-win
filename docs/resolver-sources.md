# Resolver sources

Where every address of the built-in catalog (`src/resolvent/defaults/resolvers.toml`) comes from, and what the last check found. `tests/test_lists.py` fails when a resolver of the catalog is missing here.

## How an entry gets into the catalog

1. The provider publishes the address on its own page, or in the DNS records of its own hostname.
2. `tools/verify_resolvers.py` asks it over every protocol. An entry needs the right answer for `example.com` and "does not exist" for a random name, in one of 3 tries.
3. The network that announces the address belongs to the provider (Team Cymru IP to ASN).

The workflow **Check the built-in lists** runs the tool on a GitHub computer in the United States whenever a list changes. That computer has no IPv6. The IPv6 addresses come from the provider's page or its AAAA records, and their networks were compared. They get their real test on a line with IPv6. An address that does not answer there shows as failed in the results and costs no other server anything.

A server that answers from the United States may be slow or closed elsewhere. Resolvent finds that out on your own line.

## Public resolvers

Checked on 31 December 2026. "ok" counts the IPv4 addresses that answered.

| Id | Name | Source | Result over IPv4 | IPv6 |
| --- | --- | --- | --- | --- |
| `cloudflare` | Cloudflare | [developers.cloudflare.com](https://developers.cloudflare.com/1.1.1.1/setup/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2 | listed |
| `cloudflare-security` | Cloudflare for Families (malware) | [developers.cloudflare.com](https://developers.cloudflare.com/1.1.1.1/setup/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2 | listed |
| `cloudflare-alt` | Cloudflare alternate addresses | Addresses of the Zero Trust Gateway of Cloudflare, tried on the owner's lines in November 2026 | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2 | none |
| `google` | Google Public DNS | [developers.google.com](https://developers.google.com/speed/public-dns/docs/using) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2 | listed |
| `quad9-ecs` | Quad9 with ECS | [quad9.net](https://quad9.net/service/service-addresses-and-features/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `quad9` | Quad9 | [quad9.net](https://quad9.net/service/service-addresses-and-features/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `quad9-unfiltered` | Quad9 unfiltered | [quad9.net](https://quad9.net/service/service-addresses-and-features/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `quad9-unfiltered-ecs` | Quad9 unfiltered with ECS | [quad9.net](https://quad9.net/service/service-addresses-and-features/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `alidns` | AliDNS | [www.alidns.com](https://www.alidns.com/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `adguard-unfiltered` | AdGuard DNS unfiltered | [adguard-dns.io](https://adguard-dns.io/en/public-dns.html) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `adguard` | AdGuard DNS (blocks ads) | [adguard-dns.io](https://adguard-dns.io/en/public-dns.html) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `dnspod` | Tencent DNSPod | [www.dnspod.cn](https://www.dnspod.cn/products/publicdns) | UDP 4/4, TCP 4/4, DoT 2/2, DoH 2/2 | listed |
| `opendns` | OpenDNS (Cisco) | [support.opendns.com](https://support.opendns.com/hc/en-us/articles/360038086532) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 1/1 | listed |
| `opendns-sandbox` | OpenDNS Sandbox (unfiltered) | [support.opendns.com](https://support.opendns.com/hc/en-us/articles/360038086532) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 1/1 | listed |
| `controld` | Control D free (unfiltered) | [controld.com](https://controld.com/free-dns) | UDP 2/2, TCP 2/2, DoT 1/1, DoH 1/1, DoH3 1/1, DoQ 1/1 | listed |
| `dnssb` | DNS.SB | [dns.sb](https://dns.sb/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 1/1, DoH3 1/1 | listed |
| `nextdns` | NextDNS (no profile) | [help.nextdns.io](https://help.nextdns.io/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2, DoQ 2/2 | listed |
| `dns360` | 360 Secure DNS | [sdns.360.net](https://sdns.360.net/dnsPublic.html) | UDP 3/3, TCP 3/3, DoT 3/3, DoH 3/3 | none |
| `he` | Hurricane Electric | [dns.he.net](https://dns.he.net/) | UDP 1/1, TCP 1/1, DoT 1/1, DoH 1/1, DoH3 1/1, DoQ 1/1 | listed |
| `twnic` | TWNIC Quad101 | [101.101.101.101](https://101.101.101.101/index_en.html) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2 | listed |
| `gcore` | Gcore | [gcore.com](https://gcore.com/public-dns) | UDP 2/2, TCP 2/2 | listed |
| `level3` | Lumen (Level3) | Known for decades, without a page of the provider | UDP 2/2, TCP 2/2 | none |
| `verisign` | UltraDNS Public | [vercara.digicert.com](https://vercara.digicert.com/ultra-dns-public) | UDP 2/2, TCP 2/2 | listed |
| `ultradns` | UltraDNS (older addresses) | Names of the servers: rdns1 and rdns2.ultradns.net. The provider now names the addresses of `verisign` instead | UDP 2/2, TCP 2/2 | listed |
| `iij` | IIJ Public DNS | [public.dns.iij.jp](https://public.dns.iij.jp/) | DoT 2/2, DoH 2/2, DoH3 2/2 | listed |
| `cleanbrowsing-security` | CleanBrowsing (security) | [cleanbrowsing.org](https://cleanbrowsing.org/filters/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2, DoH3 2/2 | listed |
| `dns4eu-unfiltered` | DNS4EU unfiltered | [www.joindns4.eu](https://www.joindns4.eu/for-public) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2 | listed |
| `dns4eu` | DNS4EU (security) | [www.joindns4.eu](https://www.joindns4.eu/for-public) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2 | listed |
| `dns114` | 114DNS | [www.114dns.com](https://www.114dns.com/) | UDP 2/2, TCP 2/2 | none |
| `bytedance` | Volcano Engine Public DNS | [www.volcengine.com](https://www.volcengine.com/docs/6758) | UDP 2/2, TCP 2/2 | none |
| `cira` | CIRA Canadian Shield (private) | [www.cira.ca](https://www.cira.ca/en/canadian-shield/configure/summary-cira-canadian-shield-dns-resolver-addresses/) | UDP 2/2, TCP 2/2, DoT 2/2, DoH 2/2 | listed |

## Resolvers of this network and of internet providers

| Id | Source |
| --- | --- |
| `network-default` | The addresses that the network itself hands out. Resolvent reads them before each test |
| `pldt-isp`, `smart-isp`, `globe-isp`, `converge-isp` | From the lists of version 1.2.0 and of the tool before it. They often answer only their own customers, so the check from GitHub leaves them out |

## Tried and left out

| Provider | Reason |
| --- | --- |
| OneDNS | From abroad only UDP answered. TCP, DoT and DoH did not |
| 360 Secure DNS, address 140.207.198.6 | No answer over any protocol |
| Mullvad | The public service ended in 2026 |
| Yandex, CZ.NIC, SWITCH, Wikimedia, OpenBLD, RethinkDNS, Comodo | Far from the Philippines, or poor in the owner's tests of version 1.2.0 |
| Services run by one person | They can end any day |

`tools/resolver_candidates.toml` keeps the ones worth another try.
