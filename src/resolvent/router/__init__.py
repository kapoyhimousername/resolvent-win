"""My router: the hidden section that tests the owner's network behind his OpenWrt router (docs/router-test.md).

gate.py      the PIN that opens the section, checked against a salted scrypt hash
vault.py     the passwords (Windows Credential Manager or the Linux keyring) and the setup file
link.py      one SSH connection with a pinned host key, and AdGuard Home's web interface. Everything only reads
facts.py     what the router's own settings say: upstreams, ports, schedule
schedule.py  the cron schedule and the modem's power cut
overlay.py   the test catalog of this network, built from the facts
guard.py     watches the router during a test and lets the test wait
section.py   the commands of the engine for the section
"""
