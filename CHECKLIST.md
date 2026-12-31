# <a href="README.md"><img src="docs/img/head-list.svg" width="40" align="center" alt="Back"></a> Checklist

Every line is tested on each run. The run page of the workflow shows the result and what was seen.

| Skill | How the lab does it | Tested by |
| --- | --- | --- |
| Create, coordinate and close change requests | Seven states from New to Closed. Patching is refused unless the change is in Implement. Copied to a GitHub issue, and to ServiceNow when its secrets are set | `core.change_lifecycle` |
| Work vulnerability tickets with advisories, CVEs and installed packages | Up to 12 tickets with cause, CVSS score and matching RHSA from Red Hat's security data, builds before and after, and result | `core.tickets` `core.found_vulnerabilities` `core.crosscheck_before` |
| Patch by hand | One urgent advisory, typed command by command, transcript kept | `core.manual_patch` |
| Patch by automation | Ansible: dev first, then production one server at a time | `core.patch_cycle` |
| Validate before and after | Application, services, ports, failed units, disk, repositories, dependencies | `core.drill_gate` `core.crosscheck_after` |
| Kernel patching | Real virtual machine: patch, reboot, fall back, return | `kernel.patched` `kernel.healthy` `kernel.fallback` |
| Outstanding, superseded and remediated advisories on versions 8, 9 and 10 | Own analysis, compared with dnf's answer on every server | `core.fleet` `core.superseded` `core.compliance` |
| Known exploited flaws first | CISA's catalog of exploited vulnerabilities is matched to every server. These get the shortest deadline and the first tickets | `core.known_exploited` |
| Risk that has to be accepted | [exceptions.json](exceptions.json): owner, reason and an end date. An expired entry stops counting on its own | `Tests and style checks` job |
| Repository problems | Wrong address, missing signing key | `core.drill_repository` `core.drill_gpgkey` |
| Dependency problems | A vendor agent that insists on the vulnerable library | `core.drill_dependency` |
| Failed or hidden updates | A forgotten exclude, and a bad update rolled back | `core.drill_exclude` `core.drill_rollback` |
| Satellite: content and registration | Foreman with Katello: product, repositories, content view, lifecycle, activation key | `satellite.installed` `satellite.content` `satellite.registered` |
| Satellite: missing advisories, reports, compliance | Waiting advisories for a registered server, errata report, count after patching | `satellite.errata` `satellite.report` `satellite.patched` |
| Server registration problems | Server deleted in Satellite, then cleaned and registered again | `satellite.registration_drill` |
| Automation Platform | AWX: project, inventory, credential, survey, monthly schedule, approval, patch job | `aap.installed` `aap.configured` `aap.workflow` |
| Git for playbooks | Playbooks, tests and style checks run on every push | `Tests and style checks` job |
| Procedures and knowledge articles | [Monthly patching SOP](docs/SOP-monthly-patching.md) and [nine articles](docs/kb/README.md) | Read them |
| Reports and presentations | Dashboard, Excel workbook and PowerPoint review, built from the scan | `core.reports` |

## What this lab does not show

- **Red Hat Satellite and Automation Platform themselves.** They need paid subscriptions. This uses Foreman with Katello and AWX, the open-source projects they are built from. The ideas and most commands are the same.
- **RHEL itself.** The servers run AlmaLinux 8, 9 and 10, which are built to match RHEL. Red Hat's free container repositories carry updates but no advisories, so there would be nothing to analyse. AlmaLinux publishes its own advisories, named ALSA instead of RHSA, and each ticket looks up the matching Red Hat advisory.
- **Physical or production servers.** The fleet runs in containers. The kernel work uses a virtual machine.
- **Working with real application owners.** The approval steps are automated here.

---

[Front page](README.md) · [Take the tour](docs/tour/scan.md)

<!-- SPDX-FileCopyrightText: 2026 Jamie Rowe -->
<!-- SPDX-License-Identifier: MIT -->
