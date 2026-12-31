# <a href="../README.md"><img src="../docs/img/head-list.svg" width="40" align="center" alt="Back"></a> SOP: monthly Linux patching

**For:** the person doing the patching. **Covers:** RHEL and AlmaLinux 8, 9 and 10. **Time:** about two hours for six servers.

## Before the window

1. Fetch the list of exploited flaws: `python -m patchlab exploited`
2. Scan: `ansible-playbook playbooks/collect.yml -e stage=before -e evidence_dir=$PWD/evidence`
3. Read the result: `python -m patchlab assess before`. Note what is known to be exploited, then Critical and Important. No fix? [Accept the risk with an end date](kb/KB-09-risk.md).
4. Raise a change. It needs a reason, risk, steps, test plan, backout plan, server list and window.
5. Tell the application owners when their servers restart, and get their agreement.
6. Confirm a snapshot or backup exists for every production server.

## In the window

1. Move the change to **Implement**. The playbook refuses to start in any other state.
2. Run `ansible-playbook playbooks/patch-cycle.yml -e change_file=$PWD/evidence/change.json`
3. Watch dev finish. If a dev server fails, production does not start.
4. Production is patched one server at a time. If one fails, the run stops there.

| Check | Before | After |
| --- | --- | --- |
| Application answers 200 | Required | Required |
| Space in `/var` | At least 1 GB | |
| Another dnf or rpm running | Must not be | |
| Repositories answer | Required | |
| Services and ports | Recorded | None missing |
| Failed units and dependency problems | Recorded | None new |

## If something fails

1. Stop. Do not patch the next server.
2. Find the fault in the [knowledge base](kb/README.md).
3. If it is not fixed within 30 minutes, back out: `dnf history undo last`, restart the application, run the checks again.
4. If a server misbehaves on a new kernel, [boot the previous one](kb/KB-05-kernel-fallback.md).
5. Write what happened in the change.

## After the window

1. Scan again with `-e stage=after` and run `python -m patchlab report`.
2. Compare with the first scan. Nothing urgent should be open.
3. Send the summary to the application owners and close the change.

---

[Front page](../README.md) · [Knowledge base](kb/README.md) · [How the lab fits together](ARCHITECTURE.md)

<!-- SPDX-FileCopyrightText: 2026 Jamie Rowe -->
<!-- SPDX-License-Identifier: MIT -->
