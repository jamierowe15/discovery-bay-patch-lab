<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/"><img src="docs/img/banner.svg" alt="Discovery Bay Patch Lab. Find it, patch it, prove it." width="100%"></a>

<p align="center">
<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/lab.yml"><img src="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/lab.yml/badge.svg" alt="Patching lab status"></a>
<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/satellite.yml"><img src="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/satellite.yml/badge.svg" alt="Satellite track status"></a>
<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/aap.yml"><img src="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/aap.yml/badge.svg" alt="Automation Platform track status"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1b6b2f" alt="MIT license"></a>
</p>

Six out-of-date servers on AlmaLinux 8, 9 and 10, which are built to match RHEL. This lab scans them for missing security advisories, raises a change, patches them with Ansible, checks that nothing broke, and reports the result. It runs entirely on GitHub.

<p align="center">
<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/"><img src="docs/img/play.svg" height="52" alt="Play the patching challenge"></a>
<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/dashboard.html"><img src="docs/img/dashboard.svg" height="52" alt="Open the dashboard"></a>
<a href="CHECKLIST.md"><img src="docs/img/checklist.svg" height="52" alt="See the checklist"></a>
</p>

<p align="center">
<a href="docs/tour/scan.md"><img src="docs/img/scan.svg" width="96" alt="Scan: the advisory analysis"></a>
<a href="docs/tour/change.md"><img src="docs/img/change.svg" width="96" alt="Change: the change record"></a>
<a href="docs/tour/patch.md"><img src="docs/img/patch.svg" width="96" alt="Patch: the Ansible playbook"></a>
<a href="docs/tour/drills.md"><img src="docs/img/drills.svg" width="96" alt="Drills: six faults, broken and repaired"></a>
<a href="docs/tour/kernel.md"><img src="docs/img/kernel.svg" width="96" alt="Kernel: patch, reboot and fallback"></a>
<a href="docs/tour/satellite.md"><img src="docs/img/satellite.svg" width="96" alt="Satellite: Foreman with Katello"></a>
<a href="docs/tour/automation.md"><img src="docs/img/aap.svg" width="96" alt="Automation: the AWX workflow"></a>
<a href="docs/tour/reports.md"><img src="docs/img/report.svg" width="96" alt="Reports: the dashboard"></a>
</p>

## Watch a broken update get fixed

<a href="scripts/drills.sh"><img src="docs/img/terminal.svg" width="100%" alt="Terminal: a dependency conflict is found, traced to a vendor agent, and fixed"></a>

This error is on purpose: a vendor agent refuses to let a vulnerable library go. Watch to the end to see it fixed. This is a shortened transcript. [Read how it is solved](docs/kb/KB-03-dependency-conflict.md).

<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/#desk"><img src="docs/img/waves.svg" width="100%" alt=""></a>

## How a patching cycle runs

```mermaid
flowchart LR
  A[Scan six servers] --> B[Raise change]
  B --> C{Approved?}
  C -- no --> B
  C -- yes --> D[Patch dev]
  D --> E{Healthy?}
  E -- no --> R[Stop and roll back]
  E -- yes --> F[Patch production<br>one at a time]
  F --> G{Healthy?}
  G -- no --> R
  G -- yes --> H[Scan again]
  H --> I[Report and close]
```

The servers start from old AlmaLinux images and are patched from its public repositories, so the advisories and CVEs are real. Each ticket also looks up the matching Red Hat advisory (RHSA).

[Take the tour](docs/tour/scan.md), or [see how all the parts fit together](docs/ARCHITECTURE.md).

<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/#desk"><img src="docs/img/waves.svg" width="100%" alt=""></a>

## Could you solve these?

<details>
<summary><b>dnf says "Nothing to do", but the scanner still shows a Critical advisory. Why?</b></summary>
<br>

Often a forgotten `exclude` line. It hides the update from dnf, but not from the scanner. `dnf --disableexcludes=all check-update` shows it. [Five more causes](docs/kb/KB-04-scanner-disagrees.md)
</details>

<details>
<summary><b>The kernel was patched last night. Is the server safe?</b></summary>
<br>

Only if it was rebooted. Compare `uname -r` with `rpm -q kernel-core`. [What if it then misbehaves?](docs/kb/KB-05-kernel-fallback.md)
</details>

<details>
<summary><b>The scanner wants openssl 3.0.8. The server has 3.0.7, fully patched. Who is right?</b></summary>
<br>

Probably the server. Red Hat puts fixes into the version it already ships, so the release number changes and the version does not. Check with `rpm -q --changelog openssl-libs | grep CVE`. [More](docs/kb/KB-04-scanner-disagrees.md)
</details>

<details>
<summary><b>Which is newer: 1.0~rc1 or 1.0? And 1.9 or 1.10?</b></summary>
<br>

`1.0` and `1.10`. A tilde marks a pre-release, and numbers are compared as numbers. [Play the version duel](https://jamierowe15.github.io/discovery-bay-patch-lab/#duel)
</details>

<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/#desk"><img src="docs/img/waves.svg" width="100%" alt=""></a>

## What is in it

| Part | What happens |
| --- | --- |
| **Advisory analysis** | Sorts each advisory into outstanding, superseded, remediated or unavailable. The answer is compared with dnf's own on every server |
| **Patching** | One advisory by hand, then the fleet with Ansible. Any failed health check stops the run |
| **Six drills** | Wrong repository address, missing signing key, dependency conflict, forgotten exclude, bad update, and proof that the safety check works. Each is broken, diagnosed and fixed |
| **Kernel** | A virtual machine is patched, rebooted into the new kernel, sent back to the old one, and returned |
| **Satellite track** | Foreman with Katello: content views, lifecycle, activation key, advisories per server, a registration repair |
| **Automation Platform track** | AWX: inventory, credentials, survey, schedule, and a workflow that waits for approval before it patches |
| **Website** | A playable patching cycle, a ticket desk and a version duel |
| **Reports** | Web dashboard, Excel workbook and PowerPoint review, all built from the scan |

The [checklist](CHECKLIST.md) lists every skill, how it is tested, and what this lab does not show.

## Run it

Open **Actions**, choose a workflow, and press **Run workflow**. The Satellite track needs a public repository, because GitHub gives those the larger machines.

To copy changes to a ServiceNow developer instance, add the repository secrets `SNOW_INSTANCE`, `SNOW_USER` and `SNOW_PASSWORD`. Without them, the change lives in a file and a GitHub issue.

On a Linux machine with Docker:

```bash
pip install -r requirements.txt
sudo apt-get install -y rpm createrepo-c zstd
scripts/run-lab.sh      # results appear in evidence/
scripts/fleet-down.sh   # removes the servers
```

## Find your way around

| Folder | Contents |
| --- | --- |
| [`playbooks`](playbooks) and [`roles`](roles) | Ansible: collect, pre-check, patch, post-check |
| [`patchlab`](patchlab) | Python: advisory analysis, change records, tickets, reports |
| [`scripts`](scripts) | One script for each part of the lab |
| [`practice`](practice) | A small signed package repository with faults built in |
| [`satellite`](satellite) and [`aap`](aap) | Setup for the two platform tracks |
| [`docs`](docs/ARCHITECTURE.md) | Architecture, [procedure](docs/SOP-monthly-patching.md) and [knowledge base](docs/kb/README.md) |
| [`site`](site) | The website |

## Contribute

Met a patching fault that is not here? [Suggest a drill](CONTRIBUTING.md).

## License

[MIT](LICENSE). Use it, change it, learn from it.

<!-- SPDX-License-Identifier: MIT -->
