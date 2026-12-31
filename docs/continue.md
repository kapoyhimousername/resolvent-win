# Where the work stands

For whoever continues, a person or a language model. Read `AGENTS.md` first, then this page.

**Now:** version 3.0.0, stage 1 (shared base for Windows and Linux). Branch `dev`. The last release is 2.1.0 on `main`.

## Stages of 3.0.0

| Stage | Content | State |
| --- | --- | --- |
| 1 | Shared base, network checks, internet loss, font and icons (A01 to A14) | In progress |
| 2 | Layout, scrolling, graphics (B01 to B07) | Open |
| 3 | Domain lists and resolvers (C01 to C07) | Open |
| 4 | My router (D01 to D18) | Open |
| 5 | RPM, tar.gz, build checks | Open |
| 6 | Full checks, documents, test builds. Then the resolver list goes to the owner | Open |

**Stop before the release.** The owner checks the resolver list (`docs/resolver-sources.md`) and approves it or sends a changed version. Only after that is `dev` merged into `main`. He makes the tag and the release.

## Rules for this work

- Every request is in `docs/requirements-tracker.md`, section 3.0.0. Change its status in the same commit as the code.
- The PIN, passwords and the certificate never enter the repository, a commit message or a test.
- The owner tests on Fedora Workstation 44 (GNOME, Wayland) and on two Windows 11 PCs.
