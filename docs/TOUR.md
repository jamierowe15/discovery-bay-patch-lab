# A tour of the lab

Eight stops, in the order a patching cycle runs. Each says what happens, why it matters, and where to see it.

## Scan

Every server is asked two things: what is installed, and which security advisories its repositories know about. Each advisory is then sorted into **outstanding**, **superseded**, **remediated** or **unavailable**. The answer is compared with dnf's own list, so a mistake in either one shows up.

[Read the analysis](../patchlab/engine.py) · [How superseded advisories work](kb/KB-08-superseded.md) · [See the latest results](https://jamierowe15.github.io/discovery-bay-patch-lab/dashboard.html)

## Change

Nothing is patched without an approved change. The record needs a reason, a risk, steps, a test plan, a way back, a server list and a window before it can be authorized, and it cannot skip a state.

[Real change requests from past runs](https://github.com/jamierowe15/discovery-bay-patch-lab/issues?q=is%3Aissue) · [Read the code](../patchlab/change.py)

## Patch

Dev goes first. Production starts only when every dev server passed, and then goes one server at a time. Services, ports, dependencies and the application are compared before and after. If a server is worse than it was, everything stops.

[Read the playbook](../playbooks/patch-cycle.yml) · [The monthly procedure](SOP-monthly-patching.md) · [Try it in the browser](https://jamierowe15.github.io/discovery-bay-patch-lab/)

## Drills

Six faults, broken on purpose and then repaired: a wrong repository address, a missing signing key, a dependency conflict, a forgotten exclude, a bad update, and a check that the safety stop really stops.

[Knowledge base](kb/README.md) · [Read the drills](../scripts/drills.sh) · [Work the ticket desk](https://jamierowe15.github.io/discovery-bay-patch-lab/#desk)

## Kernel

Containers share the host's kernel, so this part uses a real virtual machine. It is patched, rebooted into the new kernel, sent back to the old one, and returned.

[How to boot the previous kernel](kb/KB-05-kernel-fallback.md) · [Read the script](../scripts/kernel-lab.sh)

## Satellite

Foreman with Katello, the open-source projects behind Red Hat Satellite. Repositories are synced and published, a server is registered, its missing advisories are listed, and it is patched. Then its registration is broken and repaired.

[See the runs](https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/satellite.yml) · [Fixing a stale registration](kb/KB-07-registration.md) · [Read the script](../scripts/satellite-lab.sh)

## Automation

AWX, the open-source project behind the Ansible Automation Platform controller. A workflow checks two servers, waits for approval, and then patches them. It also has a monthly schedule.

[See the runs](https://github.com/jamierowe15/discovery-bay-patch-lab/actions/workflows/aap.yml) · [Read the setup](../aap/configure.py)

## Reports

One scan before and one after become a dashboard, an Excel workbook and a PowerPoint review.

[Dashboard](https://jamierowe15.github.io/discovery-bay-patch-lab/dashboard.html) · [Slides](https://jamierowe15.github.io/discovery-bay-patch-lab/patching-review.pptx) · [Workbook](https://jamierowe15.github.io/discovery-bay-patch-lab/compliance.xlsx)

[Back to the front page](../README.md)

<!-- SPDX-License-Identifier: MIT -->
