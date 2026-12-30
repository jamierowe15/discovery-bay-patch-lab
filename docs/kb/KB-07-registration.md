# <a href="README.md"><img src="../../docs/img/head-kb.svg" width="40" align="center" alt="Back"></a> KB-07: Registration is stale

**Symptom:** `Unit ... has been deleted`, `This system is not yet registered`, or Satellite repositories missing

**Check**

1. `subscription-manager identity`
2. `subscription-manager config --list` should name the right Satellite.
3. `curl -v https://SATELLITE/rhsm/status` tests network and certificate together.
4. `date`. A wrong clock makes certificates look invalid.

**Fix**

1. `subscription-manager clean`
2. `subscription-manager register --org=ORG --activationkey=KEY`
3. `subscription-manager repos --list-enabled`, then `dnf makecache`

A cloned virtual machine often shares its identity with the original. Run `clean` and register the clone.

**Practised in:** the last step of [satellite-lab.sh](../../scripts/satellite-lab.sh)

---

[Back: KB-06](KB-06-rollback.md) · [Knowledge base](README.md) · [Front page](../../README.md) · [Next: KB-08](KB-08-superseded.md)

<!-- SPDX-License-Identifier: MIT -->
