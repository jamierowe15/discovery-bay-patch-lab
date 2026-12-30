"""Vulnerability tickets: what is wrong, how it was investigated, how it ended."""
import json
import urllib.error
import urllib.request

from .engine import SEVERITY_ORDER

API = "https://access.redhat.com/hydra/rest/securitydata/cve/{}.json"


def red_hat_says(cve):
    """CVSS score and state from the Red Hat Security Data API. Empty when it cannot be reached."""
    if not cve.startswith("CVE-2"):
        return {}
    try:
        with urllib.request.urlopen(API.format(cve), timeout=20) as reply:
            data = json.load(reply)
    except (urllib.error.URLError, ValueError, OSError):
        return {}
    score = data.get("cvss3") or data.get("cvss4") or {}
    return {"score": score.get("cvss3_base_score") or score.get("cvss4_base_score"),
            "vector": score.get("cvss3_scoring_vector") or score.get("cvss4_scoring_vector"),
            "severity": data.get("threat_severity"),
            "summary": ((data.get("bugzilla") or {}).get("description") or "").strip()}


def choose(before, limit=12):
    """Most severe first, with both waiting kinds represented so superseded ones are explained too."""
    groups = {}
    for finding in before:
        if finding.advisory.kind == "security" and finding.status in ("outstanding", "superseded"):
            groups.setdefault(finding.advisory.id, []).append(finding)
    ranked = sorted(groups.values(), key=lambda g: (SEVERITY_ORDER[g[0].advisory.severity], -len(g),
                                                    g[0].advisory.issued))
    superseded = [g for g in ranked if all(f.status == "superseded" for f in g)][:limit // 3]
    outstanding = [g for g in ranked if any(f.status == "outstanding" for f in g)][:limit - len(superseded)]
    return outstanding + superseded


def write(folder, before, after, change_number):
    folder.mkdir(parents=True, exist_ok=True)
    after_status = {(f.host, f.advisory.id): f for f in after}
    index = []
    for number, group in enumerate(choose(before), 1):
        advisory = group[0].advisory
        ticket = f"VULN-{number:04d}"
        superseded = all(f.status == "superseded" for f in group)
        rows, fixed = [], True
        for finding in group:
            current = after_status.get((finding.host, advisory.id))
            done = current is None or current.status == "remediated"
            fixed &= done
            old, new = finding.packages[0]
            built = str(current.packages[0][0].evr) if current else "package removed"
            rows.append(f"| {finding.host} | {new.name} | {old.evr} | {new.evr} | {built} | {'fixed' if done else 'open'} |")
        state = "Resolved" if fixed else "Open"
        cves = []
        for cve in advisory.cves[:5]:
            info = red_hat_says(cve)
            score = f", CVSS {info['score']}" if info.get("score") else ""
            summary = f": {info['summary']}" if info.get("summary") else ""
            cves.append(f"- {cve}{score}{summary}")
        if len(advisory.cves) > 5:
            cves.append(f"- and {len(advisory.cves) - 5} more, listed in the advisory")
        reason = (f"Superseded. {group[0].superseded_by} updates the same packages to a newer build, so installing "
                  "that one delivers this fix as well. Nothing extra to install."
                  if superseded else
                  "Confirmed. The installed build is older than the fixed build. Red Hat puts fixes into the version "
                  "it already ships, so the release number after the dash is what counts, not the upstream version.")
        source = f"[{advisory.id}]({advisory.url})" if advisory.url else advisory.id
        (folder / f"{ticket}.md").write_text(
            f"# {ticket}: {advisory.title}\n\n**State:** {state}  \n**Severity:** {advisory.severity}  \n"
            f"**Advisory:** {source}, issued {advisory.issued:%Y-%m-%d}  \n**Change:** {change_number}\n\n"
            f"## CVEs\n" + ("\n".join(cves) or "- none listed") +
            f"\n\n## Investigation\n{reason}\n\n## Servers\n"
            "| Server | Package | Installed before | Fixed in | Installed now | Result |\n"
            "| --- | --- | --- | --- | --- | --- |\n" + "\n".join(rows) + "\n", encoding="utf-8")
        index.append({"ticket": ticket, "advisory": advisory.id, "severity": advisory.severity, "servers": len(group),
                      "kind": "superseded" if superseded else "confirmed", "state": state})
    lines = "\n".join(f"| [{i['ticket']}]({i['ticket']}.md) | {i['advisory']} | {i['severity']} | {i['servers']} | "
                      f"{i['kind']} | {i['state']} |" for i in index)
    (folder / "README.md").write_text("# Vulnerability tickets\n\n| Ticket | Advisory | Severity | Servers | Finding | "
                                      f"State |\n| --- | --- | --- | --- | --- | --- |\n{lines}\n", encoding="utf-8")
    return index
