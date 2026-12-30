# SPDX-License-Identifier: MIT
"""Change records: a local file that always works, mirrored to a GitHub issue and to ServiceNow when available."""
import base64
import json
import os
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

FLOW = ["New", "Assess", "Authorize", "Scheduled", "Implement", "Review", "Closed"]
REQUIRED = ["justification", "risk_and_impact", "implementation_plan", "test_plan", "backout_plan", "servers", "window"]
SNOW_STATE = {"New": "-5", "Assess": "-4", "Authorize": "-3", "Scheduled": "-2", "Implement": "-1",
              "Review": "0", "Closed": "3"}


def now():
    return datetime.now(timezone.utc)


def open_change(path, title, servers, counts):
    start = now() + timedelta(minutes=5)
    record = {
        "number": "CHG" + now().strftime("%y%m%d%H%M"),
        "title": title,
        "type": "Normal",
        "state": "New",
        "servers": servers,
        "window": f"{start:%Y-%m-%d %H:%M} to {start + timedelta(hours=2):%H:%M} UTC",
        "justification": f"{counts['waiting']} security advisories are waiting across {len(servers)} servers, "
                         f"{counts['critical']} of them Critical and {counts['important']} Important "
                         "(one advisory counts once per server).",
        "risk_and_impact": "Medium. Libraries used by the application are replaced and the application restarts. "
                           "Each server is unavailable for under a minute. Production is done one server at a time.",
        "implementation_plan": ["Pre-check: application answers, disk space, repositories, no running transaction",
                                "Patch the three dev servers", "Post-check dev. Any failure stops the change",
                                "Patch production one server at a time, with a post-check after each"],
        "test_plan": "Same services running, same ports open, no new failed units, no broken dependencies, "
                     "application answers 200. Then scan again and compare with the scan from before.",
        "backout_plan": "dnf history undo last on the affected server, restart the application, run the post-check.",
        "log": [],
        "links": {},
    }
    note(record, "Raised")
    _github_open(record)
    _snow_open(record)
    save(path, record)
    return record


def advance(path, target, message):
    record = load(path)
    expected = FLOW[FLOW.index(record["state"]) + 1] if record["state"] != "Closed" else None
    if target != expected:
        raise SystemExit(f"{record['number']} cannot go from {record['state']} to {target}. Next state: {expected}")
    if target == "Authorize":
        missing = [name for name in REQUIRED if not record.get(name)]
        if missing:
            raise SystemExit(f"{record['number']} cannot be authorized. Missing: {', '.join(missing)}")
    record["state"] = target
    note(record, message)
    _github_note(record, target, message)
    _snow_note(record, target, message)
    save(path, record)
    return record


def abandon(path):
    """Close a change whose work stopped early, whatever state it reached."""
    record = load(path)
    if record["state"] == "Closed":
        return record
    message = f"Not successful: the run stopped while the change was in {record['state']}"
    record["state"] = "Closed"
    note(record, message)
    _github_note(record, "Closed", message)
    if record.get("snow_id"):
        _snow("PATCH", f"change_request/{record['snow_id']}", {"work_notes": message})
    save(path, record)
    return record


def note(record, message):
    record["log"].append({"time": f"{now():%Y-%m-%d %H:%M:%S} UTC", "state": record["state"], "note": message})


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, record):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(to_markdown(record), encoding="utf-8")


def to_markdown(record):
    plan = "\n".join(f"{i}. {step}" for i, step in enumerate(record["implementation_plan"], 1))
    log = "\n".join(f"| {e['time']} | {e['state']} | {e['note']} |" for e in record["log"])
    links = "".join(f"- {name}: {link}\n" for name, link in record["links"].items())
    return (f"# {record['number']}: {record['title']}\n\n"
            f"**State:** {record['state']}  \n**Type:** {record['type']}  \n**Window:** {record['window']}\n\n"
            f"**Servers:** {', '.join(record['servers'])}\n\n"
            f"## Why\n{record['justification']}\n\n## Risk and impact\n{record['risk_and_impact']}\n\n"
            f"## Steps\n{plan}\n\n## How it is tested\n{record['test_plan']}\n\n"
            f"## How it is backed out\n{record['backout_plan']}\n\n"
            f"## Log\n| Time | State | Note |\n| --- | --- | --- |\n{log}\n" + (f"\n## Links\n{links}" if links else ""))


# GitHub issue -------------------------------------------------------------------------------------------------------
def _gh(*args):
    done = subprocess.run(["gh", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
    if done.returncode:
        print(f"GitHub issue not updated: {done.stderr.strip()}")
        return ""
    return done.stdout.strip()


def _github_open(record):
    if os.environ.get("GH_TOKEN"):
        link = _gh("issue", "create", "--title", f"{record['number']}: {record['title']}", "--body",
                   to_markdown(record))
        if link:
            record["links"]["GitHub issue"] = link


def _github_note(record, state, message):
    link = record["links"].get("GitHub issue")
    if link and os.environ.get("GH_TOKEN"):
        _gh("issue", "comment", link, "--body", f"**{state}**: {message}")
        if state == "Closed":
            _gh("issue", "edit", link, "--body", to_markdown(record))
            _gh("issue", "close", link)


# ServiceNow ---------------------------------------------------------------------------------------------------------
def _snow(method, path, body=None):
    names = ("SNOW_INSTANCE", "SNOW_USER", "SNOW_PASSWORD")
    if not all(os.environ.get(name) for name in names):
        return None
    instance, user, password = (os.environ[name].strip() for name in names)
    login = base64.b64encode(f"{user}:{password}".encode()).decode()
    request = urllib.request.Request(
        f"https://{instance}.service-now.com/api/now/table/{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Basic {login}", "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.load(reply)["result"]
    except (urllib.error.URLError, ValueError, KeyError, OSError) as error:
        print(f"ServiceNow not updated: {error}")
        return None


def _snow_open(record):
    result = _snow("POST", "change_request", {
        "short_description": record["title"], "type": "standard", "category": "Software",
        "justification": record["justification"], "risk_impact_analysis": record["risk_and_impact"],
        "implementation_plan": "\n".join(record["implementation_plan"]), "test_plan": record["test_plan"],
        "backout_plan": record["backout_plan"], "description": "Servers: " + ", ".join(record["servers"])})
    if result:
        record["snow_id"] = result["sys_id"]
        record["links"]["ServiceNow"] = result["number"]


def _snow_note(record, state, message):
    if not record.get("snow_id"):
        return
    body = {"work_notes": f"{state}: {message}"}
    if state in ("Scheduled", "Implement", "Review", "Closed"):  # a standard change is approved in advance
        body["state"] = SNOW_STATE[state]
    if state == "Closed":
        body.update(close_code="unsuccessful" if message.startswith("Not successful") else "successful",
                    close_notes=message)
    result = _snow("PATCH", f"change_request/{record['snow_id']}", body)
    if result and "state" in body and str(result.get("state")) != body["state"]:
        print(f"ServiceNow kept state {result.get('state')} instead of {state}: its own workflow rules decide")
