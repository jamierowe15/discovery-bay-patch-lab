# KB-08: Superseded advisories

| State | Meaning | Action |
| --- | --- | --- |
| Outstanding | The installed build is older than the fixed build | Patch |
| Superseded | It still applies, but a newer advisory updates the same packages | Install the newer one. It contains this fix too |
| Remediated | The installed build is the fixed build or newer | Attach proof and close |
| Unavailable | It applies, but no enabled repository offers the fix | Fix the repository or content view, or record an exception |

**Example:** the server has build 1. Advisory A fixes build 2, advisory B fixes build 3. A is superseded by B. Installing B moves both to remediated.

Until something is installed, a superseded Critical advisory still means the server is exposed, so it still counts against compliance.

**How it is decided:** [engine.py](../../patchlab/engine.py). **Check it with dnf:** `dnf updateinfo list --updates`

<!-- SPDX-License-Identifier: MIT -->
