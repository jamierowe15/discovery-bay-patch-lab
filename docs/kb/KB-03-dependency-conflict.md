# KB-03: Dependency conflict

**Symptom:** `package A requires B = 1.0, but none of the providers can be installed`

**Check**

1. Read the first `Problem:` line. It names the package that is holding things back.
2. `rpm -q --whatrequires LIBRARY` and `rpm -q --requires PACKAGE` confirm it.
3. `dnf repoquery --available PACKAGE` shows whether a newer version exists, perhaps in a repository that is switched off.

**Fix:** update the blocking package in the same transaction. If the vendor has no newer version, ask them, patch everything else, and record an exception for that one advisory.

**Take care with** `--allowerasing`, because it may remove the blocking application, and `--nobest`, because it may quietly leave the old library in place.

**Practised in:** drill `dependency` in [drills.sh](../../scripts/drills.sh)

<!-- SPDX-License-Identifier: MIT -->
