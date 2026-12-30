# <a href="README.md"><img src="../../docs/img/head-kb.svg" width="40" align="center" alt="Back"></a> KB-05: Boot the previous kernel

RHEL keeps the last three kernels, so the old one is still there.

1. List them: `grubby --info=ALL | grep -E '^(index|kernel)'`
2. Choose the previous one: `grubby --set-default /boot/vmlinuz-VERSION`
3. `systemctl reboot`, then check with `uname -r`.
4. When the cause is fixed, set the new kernel as default and reboot again.

If the server does not start at all, pick the older kernel in the GRUB menu from the console.

The server is vulnerable again on the old kernel, so keep the ticket open and set a date.

**Practised in:** [kernel-lab.sh](../../scripts/kernel-lab.sh)

---

[Back: KB-04](KB-04-scanner-disagrees.md) · [Knowledge base](README.md) · [Front page](../../README.md) · [Next: KB-06](KB-06-rollback.md)

<!-- SPDX-License-Identifier: MIT -->
