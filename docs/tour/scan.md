<!-- SPDX-License-Identifier: MIT -->

<a href="../../patchlab/engine.py"><img src="../img/scan.svg" width="112" alt="Read the analysis"></a>

# Scan

Every server is asked two things: what is installed, and which security advisories its repositories know about. Each advisory is then sorted into **outstanding**, **superseded**, **remediated** or **unavailable**. The answer is compared with dnf's own list, so a mistake in either one shows up.

## Open it

- [Read the analysis](../../patchlab/engine.py)
- [How superseded advisories work](../kb/KB-08-superseded.md)
- [See the latest results](https://jamierowe15.github.io/discovery-bay-patch-lab/dashboard.html)

---

[Front page](../../README.md) · [Next: Change](change.md)
