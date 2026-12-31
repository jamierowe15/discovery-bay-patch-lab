# <a href="README.md"><img src="../../docs/img/head-kb.svg" width="40" align="center" alt="Back"></a> KB-09: What to fix first, and what to do without a fix

**Symptom:** hundreds of advisories are waiting, or one is urgent and `dnf` offers no fixed build

**What to fix first:** severity says how bad a flaw could be. It does not say whether anyone uses it. CISA, the United States cyber security agency, keeps a [catalog of vulnerabilities known to be exploited](https://www.cisa.gov/known-exploited-vulnerabilities-catalog). Those come first here, even when they are only rated Moderate.

| Finding | Deadline in this lab |
| --- | --- |
| Known to be exploited | 7 days |
| Critical | 15 days |
| Important | 30 days |
| Moderate | 90 days |
| Low | 180 days |

**When there is no fix:** the server is **not** compliant, because it can still be attacked. Reduce the risk first: switch the service off, close the port, or change the setting the advisory names. If the risk has to stay for a while, someone with the authority signs for it in [exceptions.json](../../exceptions.json):

```json
[
  {
    "advisory": "ALSA-2026:0001",
    "servers": ["dbay-prod-*"],
    "reason": "No fixed build yet. The service is switched off and the port is closed",
    "owner": "Name of the person who accepts the risk",
    "approved": "2026-12-30",
    "expires": "2027-01-30"
  }
]
```

An entry without an owner, a reason or an end date stops the run. After the end date it no longer counts, so the server turns red again and somebody has to look.

**Practised in:** [test_risk.py](../../tests/test_risk.py), and on six servers in each run

---

[Back: KB-08](KB-08-superseded.md) · [Knowledge base](README.md) · [Front page](../../README.md)

<!-- SPDX-FileCopyrightText: 2026 Jamie Rowe -->
<!-- SPDX-License-Identifier: MIT -->
