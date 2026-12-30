# SPDX-License-Identifier: MIT
"""Sets up the patching workflow through the controller API, runs it, approves it and checks the result."""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ["AWX_URL"]
LOGIN = base64.b64encode(f"admin:{os.environ['AWX_PASSWORD']}".encode()).decode()
EVIDENCE = Path(os.environ["EVIDENCE"])


def call(method, path, body=None, raw=False, unique=None, tries=5):
    """The controller can save something and still answer with an error. So before a request that creates something
    is repeated, `unique` names the field to look it up by. Without that, a second copy could be made."""
    url = BASE + (path if path.startswith("/api/") else f"/api/v2/{path}")
    request = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Basic {LOGIN}", "Content-Type": "application/json"})
    for attempt in range(tries):
        if attempt and unique:
            saved = call("GET", f"{path}?{urllib.parse.urlencode({unique: body[unique]})}")["results"]
            if saved:
                print(f"Already saved by the first request: {body[unique]}")
                return saved[0]
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                data = reply.read().decode()
                return data if raw else (json.loads(data) if data else {})
        except urllib.error.HTTPError as error:
            text = error.read().decode()[:800]
            if error.code < 500 or attempt == tries - 1:
                raise SystemExit(f"{method} {url} answered {error.code}: {text}") from error
        except OSError:
            if attempt == tries - 1:
                raise
        time.sleep(10)
    return {}


def create(kind, **fields):
    made = call("POST", f"{kind}/", fields, unique="name")
    print(f"Created in {kind.replace('_', ' ')}: {made.get('name', made['id'])}")
    return made["id"]


def wait(path, minutes=20, done=("successful", "failed", "error", "canceled")):
    for _ in range(minutes * 12):
        item = call("GET", path)
        if item["status"] in done:
            return item
        time.sleep(5)
    raise SystemExit(f"{path} did not finish in {minutes} minutes")


def configure():
    org = create("organizations", name="Discovery Bay")
    types = {t["name"]: t["id"] for t in call("GET", "credential_types/?page_size=200")["results"]}
    environment = create("execution_environments", name="Patching", image="quay.io/ansible/awx-ee:24.6.1",
                         pull="missing")
    machine = create("credentials", name="Server SSH key", organization=org, credential_type=types["Machine"],
                     inputs={"username": "root", "ssh_key_data": Path(os.environ["SSH_KEY"]).read_text()})
    source = {}
    if os.environ.get("REPO_TOKEN"):
        source["credential"] = create("credentials", name="GitHub", organization=org,
                                      credential_type=types["Source Control"],
                                      inputs={"username": "x-access-token", "password": os.environ["REPO_TOKEN"]})
    project = create("projects", name="Patching playbooks", organization=org, scm_type="git",
                     scm_url=os.environ["REPO_URL"], scm_branch=os.environ["REPO_REF"], **source)
    status = wait(f"projects/{project}/")["status"]
    if status != "successful":
        raise SystemExit(f"Project sync ended as {status}")

    inventory = create("inventories", name="Linux servers", organization=org)
    for item in os.environ["HOSTS"].split():
        name, address = item.split("=")
        create("hosts", name=name, inventory=inventory, variables=json.dumps(
            {"ansible_host": address, "app_url": "http://localhost:8080", "allow_reboot": False}))

    def template(name, playbook):
        made = create("job_templates", name=name, job_type="run", inventory=inventory, project=project,
                      playbook=playbook, execution_environment=environment, ask_limit_on_launch=True)
        call("POST", f"job_templates/{made}/credentials/", {"id": machine})
        return made

    check = template("Patching: check", "playbooks/aap-precheck.yml")
    patch = template("Patching: patch", "playbooks/aap-patch.yml")
    call("POST", f"job_templates/{patch}/survey_spec/", {"name": "Scope", "description": "", "spec": [{
        "question_name": "What should be installed?", "question_description": "", "variable": "patch_scope",
        "type": "multiplechoice", "choices": ["security", "full"], "default": "security", "required": True}]})
    call("PATCH", f"job_templates/{patch}/", {"survey_enabled": True})

    flow = create("workflow_job_templates", name="Monthly patching", organization=org, inventory=inventory)

    def node(identifier, **fields):
        return call("POST", f"workflow_job_templates/{flow}/workflow_nodes/", {"identifier": identifier, **fields},
                    unique="identifier")["id"]

    first = node("check", unified_job_template=check)
    gate = node("approve")
    call("POST", f"workflow_job_template_nodes/{gate}/create_approval_template/",
         {"name": "Approve patching", "description": "Change approved and window open?", "timeout": 3600})
    last = node("patch", unified_job_template=patch)
    call("POST", f"workflow_job_template_nodes/{first}/success_nodes/", {"id": gate})
    call("POST", f"workflow_job_template_nodes/{gate}/success_nodes/", {"id": last})
    schedule = call("POST", f"workflow_job_templates/{flow}/schedules/", {
        "name": "Third Sunday, 02:00 Toronto",
        "rrule": "DTSTART;TZID=America/Toronto:20270117T020000 RRULE:FREQ=MONTHLY;INTERVAL=1;BYDAY=SU;BYSETPOS=3"},
        unique="name")
    print(f"Next scheduled run: {schedule.get('next_run')}")
    return flow


def run(flow):
    job = call("POST", f"workflow_job_templates/{flow}/launch/", {}, tries=1)["id"]
    print(f"Workflow {job} started")
    approved = False
    for _ in range(360):
        state = call("GET", f"workflow_jobs/{job}/")["status"]
        if state in ("successful", "failed", "error", "canceled"):
            break
        if not approved:
            for item in call("GET", "workflow_approvals/?status=pending")["results"]:
                call("POST", f"workflow_approvals/{item['id']}/approve/", {})
                approved = True
                print("Approval step reached and approved")
        time.sleep(5)
    for node in call("GET", f"workflow_jobs/{job}/workflow_nodes/")["results"]:
        info = node["summary_fields"].get("job")
        if info and info.get("type") == "job":
            text = call("GET", f"jobs/{info['id']}/stdout/?format=txt", raw=True)
            (EVIDENCE / f"{info['name'].replace(': ', '-').lower()}.txt").write_text(text, encoding="utf-8")
            print(f"\n----- {info['name']}: {info['status']} -----\n{text[-3000:]}")
    return state, approved


if __name__ == "__main__":
    from patchlab.checks import record
    workflow = configure()
    record(EVIDENCE, "aap.configured", True, "Project, inventory, credential, survey, approval step and monthly schedule")
    outcome, was_approved = run(workflow)
    record(EVIDENCE, "aap.workflow", outcome == "successful" and was_approved,
           f"Check, approval and patch workflow ended as {outcome}, approval used: {'yes' if was_approved else 'no'}")
    sys.exit(0 if outcome == "successful" else 1)
