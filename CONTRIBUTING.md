# <a href="README.md"><img src="docs/img/head-contribute.svg" width="40" align="center" alt="Back"></a> Contributing

Ideas for a new drill are especially welcome. A good drill is a fault you have met in real life.

1. Fork the repository and make a branch.
2. Run the checks: `pip install -r requirements-dev.txt && pytest && ansible-lint --offline && yamllint -s .`
3. For a new drill, add it to [drills.sh](scripts/drills.sh) with a symptom, a diagnosis, a fix and a proof. Then add its article to the [knowledge base](docs/kb/README.md).
4. Open a pull request that says what you changed and how you tested it.

---

[Front page](README.md) · [Knowledge base](docs/kb/README.md)

<!-- SPDX-License-Identifier: MIT -->
