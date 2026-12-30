# SPDX-License-Identifier: MIT
"""Results of every automatic check, and the checklist built from them."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def record(evidence, name, passed, detail):
    path = Path(evidence) / "checks.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"check": name, "passed": bool(passed), "detail": detail}) + "\n")
    print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")


def read(evidence):
    results = {}
    for path in sorted(Path(evidence).rglob("checks.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            results[entry["check"]] = entry
    return results


def checklist(evidence, track):
    """Return (markdown, number of problems). A check that never ran counts as a problem."""
    skills = json.loads((ROOT / "checklist.json").read_text(encoding="utf-8"))
    results = read(evidence)
    rows, problems, seen = [], 0, set()
    for skill in skills:
        for check in skill["checks"]:
            if check.split(".")[0] not in track:
                continue
            seen.add(check)
            entry = results.get(check)
            state = "✅ Pass" if entry and entry["passed"] else ("❌ Fail" if entry else "❌ Did not run")
            problems += not (entry and entry["passed"])
            detail = (entry["detail"] if entry else "").replace("|", "/")
            rows.append(f"| {skill['skill']} | `{check}` | {state} | {detail} |")
    for name, entry in results.items():
        if name not in seen:
            problems += not entry["passed"]
            rows.append(f"| Other | `{name}` | {'✅ Pass' if entry['passed'] else '❌ Fail'} | {entry['detail']} |")
    text = f"## Checklist: {len(rows) - problems} of {len(rows)} checks passed\n\n" \
           "| Skill | Check | Result | What was seen |\n| --- | --- | --- | --- |\n" + "\n".join(rows) + "\n"
    return text, problems
