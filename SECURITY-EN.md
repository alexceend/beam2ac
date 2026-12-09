# Security policy

beam2ac is a local tool: its server listens only on `127.0.0.1` and sends no data anywhere.

**How to report a vulnerability:** use GitHub's private advisories (*Security* tab → *Report a vulnerability*)
instead of opening a public issue. Include steps to reproduce it and the affected version.

Areas of particular interest: reading or writing files outside `output/`, cross-site requests to the local
interface, and the handling of untrusted zips.
