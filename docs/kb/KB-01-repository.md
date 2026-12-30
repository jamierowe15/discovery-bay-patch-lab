# <a href="README.md"><img src="../../docs/img/head-kb.svg" width="40" align="center" alt="Back"></a> KB-01: Repository does not answer

**Symptom:** `Failed to download metadata for repo` and `Cannot download repomd.xml`

**Check, in this order**

1. `dnf repolist -v` shows which repository and which address.
2. `curl -I ADDRESS/repodata/repomd.xml`. A 404 means the address is wrong. No answer means network, DNS or proxy. 403 means the subscription certificate.
3. `df -h /var`. A full disk also breaks metadata downloads.

**Fix:** correct `baseurl` in `/etc/yum.repos.d/`, then `dnf clean all && dnf makecache`. On a server managed by Satellite, do not edit `redhat.repo`. It is rewritten from the subscription, so fix the content view or the registration instead.

**Practised in:** drill `repository` in [drills.sh](../../scripts/drills.sh)

---

[Knowledge base](README.md) · [Front page](../../README.md) · [Next: KB-02](KB-02-gpg-key.md)

<!-- SPDX-License-Identifier: MIT -->
