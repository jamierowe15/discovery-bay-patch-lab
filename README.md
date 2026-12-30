<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/lab.yml"><img src="docs/img/banner.svg" alt="Discovery Bay Patch Lab. Find it, patch it, prove it." width="100%"></a>

<p align="center">
<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/lab.yml"><img src="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/lab.yml/badge.svg" alt="Patching lab status"></a>
<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/satellite.yml"><img src="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/satellite.yml/badge.svg" alt="Satellite track status"></a>
<a href="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/aap.yml"><img src="https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/aap.yml/badge.svg" alt="Automation Platform track status"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1b6b2f" alt="MIT license"></a>
</p>

Six out-of-date servers on RHEL 8, 9 and 10. This lab scans them for missing Red Hat security advisories, raises a change, patches them with Ansible, checks that nothing broke, and reports the result. It runs entirely on GitHub.

**[Open the latest dashboard](https://jamierowe15.github.io/discovery-bay-patch-lab/)** · [Download the slides](https://jamierowe15.github.io/discovery-bay-patch-lab/patching-review.pptx) · [Download the workbook](https://jamierowe15.github.io/discovery-bay-patch-lab/compliance.xlsx) · [See the change requests](https://github.com/jamierowe15/discovery-bay-patch-lab/issues?q=is%3Aissue)

<p align="center">
<a href="patchlab/engine.py"><img src="docs/img/scan.svg" width="96" alt="Scan: the advisory analysis"></a>
<a href="patchlab/change.py"><img src="docs/img/change.svg" width="96" alt="Change: the change record"></a>
<a href="playbooks/patch-cycle.yml"><img src="docs/img/patch.svg" width="96" alt="Patch: the Ansible playbook"></a>
<a href="docs/kb/README.md"><img src="docs/img/drills.svg" width="96" alt="Drills: the knowledge base"></a>
<a href="scripts/kernel-lab.sh"><img src="docs/img/kernel.svg" width="96" alt="Kernel: patch, reboot and fallback"></a>
<a href="scripts/satellite-lab.sh"><img src="docs/img/satellite.svg" width="96" alt="Satellite: Foreman with Katello"></a>
<a href="aap/configure.py"><img src="docs/img/aap.svg" width="96" alt="Automation: the AWX workflow"></a>
<a href="https://jamierowe15.github.io/discovery-bay-patch-lab/"><img src="docs/img/report.svg" width="96" alt="Reports: the dashboard"></a>
</p>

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

The servers start from old Red Hat images and are patched from Red Hat's public repositories, so the advisories and CVEs are real.

## What is in it

| Part | What happens |
| --- | --- |
| **Advisory analysis** | Sorts each advisory into outstanding, superseded, remediated or unavailable. The answer is compared with dnf's own on every server |
| **Patching** | One advisory by hand, then the fleet with Ansible. Any failed health check stops the run |
| **Six drills** | Wrong repository address, missing signing key, dependency conflict, forgotten exclude, bad update, and proof that the safety check works. Each is broken, diagnosed and fixed |
| **Kernel** | A virtual machine is patched, rebooted into the new kernel, sent back to the old one, and returned |
| **Satellite track** | Foreman with Katello: content views, lifecycle, activation key, advisories per server, a registration repair |
| **Automation Platform track** | AWX: inventory, credentials, survey, schedule, and a workflow that waits for approval before it patches |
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
| [`docs`](docs/SOP-monthly-patching.md) | Procedure and [knowledge base](docs/kb/README.md) |

## License

[MIT](LICENSE)
