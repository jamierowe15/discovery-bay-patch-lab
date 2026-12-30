# <a href="README.md"><img src="../../docs/img/head-kb.svg" width="40" align="center" alt="Back"></a> KB-02: Package signature refused

**Symptom:** `GPG check FAILED`, `Public key for ... is not installed`, or `Curl error (37)` for a key file

**Check**

1. `grep gpgkey /etc/yum.repos.d/*.repo` and confirm that file exists.
2. `rpm -qa gpg-pubkey --qf '%{summary}\n'` lists the keys the server trusts.
3. `rpm -Kv PACKAGE.rpm` shows which key signed the package.

**Fix:** get the key from the vendor's own site, compare its fingerprint, then `rpm --import KEYFILE`.

**Never** set `gpgcheck=0`. The check is what stops a tampered package from being installed.

**Practised in:** drill `gpgkey` in [drills.sh](../../scripts/drills.sh)

---

[Back: KB-01](KB-01-repository.md) · [Knowledge base](README.md) · [Front page](../../README.md) · [Next: KB-03](KB-03-dependency-conflict.md)

<!-- SPDX-License-Identifier: MIT -->
