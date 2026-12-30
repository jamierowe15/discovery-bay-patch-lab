# KB-04: dnf and the scanner disagree

**Symptom:** dnf says `Nothing to do`, but the scanner still lists the server as vulnerable.

| Cause | How to tell | What to do |
| --- | --- | --- |
| An `exclude` or version lock hides the update | `dnf --disableexcludes=all check-update`, `dnf versionlock list` | Remove it, or record why it stays |
| The scanner compares upstream versions | `rpm -q --changelog PACKAGE \| grep CVE` names the CVE | False positive. Red Hat puts fixes into the version it already ships. Attach the changelog |
| The new kernel is installed but not running | `uname -r` is older than `rpm -q kernel-core` | Reboot |
| A program still uses the old library | `needs-restarting` lists it | Restart that service |
| The content view is older than the advisory | The advisory is missing from `dnf updateinfo` | Publish and promote a new version |
| The scan is older than the patching | Compare the times | Scan again |

**Practised in:** drill `exclude` in [drills.sh](../../scripts/drills.sh)

<!-- SPDX-License-Identifier: MIT -->
