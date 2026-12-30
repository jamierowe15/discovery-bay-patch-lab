<!-- SPDX-License-Identifier: MIT -->

<a href="../../playbooks/patch-cycle.yml"><img src="../img/patch.svg" width="112" alt="Read the playbook"></a>

# Patch

Dev goes first. Production starts only when every dev server passed, and then goes one server at a time. Services, ports, dependencies and the application are compared before and after. If a server is worse than it was, everything stops.

## Open it

- [Read the playbook](../../playbooks/patch-cycle.yml)
- [The monthly procedure](../SOP-monthly-patching.md)
- [Try it in the browser](https://jamierowe15.github.io/discovery-bay-patch-lab/)

---

[Back: Change](change.md) · [Front page](../../README.md) · [Next: Drills](drills.md)
