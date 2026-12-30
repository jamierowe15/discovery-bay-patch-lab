# <a href="README.md"><img src="../../docs/img/head-kb.svg" width="40" align="center" alt="Back"></a> KB-06: Roll back an update

1. `dnf history list` shows the transactions. `dnf history info ID` shows exactly what one changed.
2. `dnf history undo ID` reverses one transaction. `dnf history rollback ID` returns to the state right after that transaction.
3. Restart the application and run the post-check.

**It only works if the old packages are still in a repository.** For large updates, the snapshot taken before patching is the safer way back. For kernels, use [KB-05](KB-05-kernel-fallback.md).

**Practised in:** drills `rollback` and `gate` in [drills.sh](../../scripts/drills.sh)

---

[Back: KB-05](KB-05-kernel-fallback.md) · [Knowledge base](README.md) · [Front page](../../README.md) · [Next: KB-07](KB-07-registration.md)

<!-- SPDX-License-Identifier: MIT -->
