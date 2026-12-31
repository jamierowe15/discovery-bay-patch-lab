# <a href="../README.md"><img src="../docs/img/head-map.svg" width="40" align="center" alt="Back"></a> How the lab fits together

Four workflows run on GitHub's machines. Each leaves its evidence on its run page.

```mermaid
flowchart TB
  subgraph lab[Patching lab workflow]
    direction LR
    scan[Collect packages<br>and advisories] --> engine[Analyse and compare<br>with dnf]
    engine --> change[Change record]
    change --> patch[Ansible patch cycle]
    patch --> report[Reports and tickets]
    vm[Virtual machine:<br>kernel and reboot]
  end
  repos[(AlmaLinux public<br>repositories)] --> scan
  repos --> patch
  redhat[(Red Hat<br>security data)] --> report
  cisa[(CISA list of<br>exploited flaws)] --> engine
  subgraph fleet[Six servers]
    dev[Dev: 8, 9, 10] --> prod[Production: 8, 9, 10]
  end
  patch --> dev
  report --> site[Website workflow]
  subgraph platforms[Platform tracks]
    sat[Foreman with Katello] --> satclient[Registered server]
    awx[AWX] --> awxhosts[Two servers over SSH]
  end
```

## Where to read the code

| Step | File | Worth a look |
| --- | --- | --- |
| Start old servers | [fleet-up.sh](../scripts/fleet-up.sh) | Takes the oldest image that still exists |
| Collect | [collect role](../roles/collect/tasks/main.yml) | Uses the same advisory files dnf uses |
| Compare versions | [evr.py](../patchlab/evr.py) | rpm's own ordering rules, rebuilt in Python |
| Analyse | [engine.py](../patchlab/engine.py) | How superseded advisories are recognised |
| Decide what is urgent | [risk.py](../patchlab/risk.py) | An accepted risk ends on its own |
| Approve | [change.py](../patchlab/change.py) | A change cannot skip a state |
| Patch | [patch-cycle.yml](../playbooks/patch-cycle.yml) | Dev first, then production one at a time |
| Compare health | [postcheck role](../roles/postcheck/tasks/main.yml) | Fails if the server is worse than before |
| Break things | [drills.sh](../scripts/drills.sh) | Every fault is proved, fixed, and proved fixed |
| Kernel | [kernel-lab.sh](../scripts/kernel-lab.sh) | Fallback to the old kernel |
| Satellite track | [satellite-lab.sh](../scripts/satellite-lab.sh) | Content view to registered server |
| Automation Platform track | [configure.py](../aap/configure.py) | A workflow that waits for approval |

## Why it is built this way

- **AlmaLinux instead of RHEL.** The first version used Red Hat's free UBI images. Their repositories list no advisories, so dnf reported nothing to fix while 139 updates were waiting. AlmaLinux matches RHEL and publishes its advisories.
- **Containers for the fleet, a virtual machine for the kernel.** Containers start in seconds but share the host's kernel, so only a virtual machine can show a reboot.
- **A practice repository for the drills.** Real repositories change every day. Packages with known faults give each drill one right answer.
- **An own analysis next to dnf's.** dnf lists what is waiting, but not what is superseded. Comparing both catches mistakes in either.

---

[Front page](../README.md) · [Take the tour](tour/scan.md) · [Monthly procedure](SOP-monthly-patching.md)

<!-- SPDX-FileCopyrightText: 2026 Jamie Rowe -->
<!-- SPDX-License-Identifier: MIT -->
