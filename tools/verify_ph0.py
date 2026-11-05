"""Validate Ortida's preparation records, never authenticate external approvals.

Exit 0: structurally consistent; exit 1: invalid packet; exit 2 with
--require-ready: structurally consistent but PH0 prerequisites remain open.
No network, ingestion, application runtime, or automatic publication is involved.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SOURCE_IDS = {"meta", "tiktok", "youtube", "telegram", "corporate", "procurement", "open_data", "submissions"}
ACTIONS = {"can_fetch", "can_store_original", "can_publish_excerpt", "can_export", "can_derive_analytics", "can_process_with_ml"}
STATUSES = {"TODO", "IN_PROGRESS", "IN_REVIEW", "BLOCKED", "DONE", "DEFERRED"}
PH0_IDS = [f"ORT-{i:03d}" for i in range(10, 17)]


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def checked_date(value, label, errors):
    try:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        return date.fromisoformat(value)
    except ValueError:
        errors.append(f"{label}: expected ISO calendar date")
        return None


def validate_sources(data, as_of):
    errors = []
    reviewed = checked_date(data.get("reviewed_on"), "register.reviewed_on", errors)
    if reviewed and reviewed > as_of:
        errors.append("register.reviewed_on: future observation")
    sources = data.get("sources")
    if not isinstance(sources, list) or any(not isinstance(s, dict) for s in sources):
        return errors + ["register.sources: expected list of source objects"]
    ids = [s.get("id") for s in sources]
    if any(not isinstance(i, str) for i in ids) or len(ids) != len(SOURCE_IDS) or set(i for i in ids if isinstance(i, str)) != SOURCE_IDS:
        errors.append("register.sources: require exactly the eight distinct source families")
    observation_ids = []
    required_text = ("name", "source_class", "proposed_access", "owner_role", "jurisdiction_review", "historical_window", "fallback", "next_action")
    for source in sources:
        label = str(source.get("id", "unknown source"))
        for field in required_text:
            if not nonempty(source.get(field)):
                errors.append(f"{label}.{field}: required")
        for field in ("owner", "approval", "terms_version", "quota", "refresh_rule", "deletion_rule", "last_success", "access_test_ref"):
            if field not in source:
                errors.append(f"{label}.{field}: explicit value or null required")
        domains = source.get("canonical_domains")
        if not isinstance(domains, list) or (label != "submissions" and not domains) or any(not isinstance(d, str) or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", d) for d in domains):
            errors.append(f"{label}.canonical_domains: expected domain list")
        if type(source.get("enabled")) is not bool:
            errors.append(f"{label}.enabled: expected boolean, never a truthy string")
        permissions = source.get("permissions")
        if not isinstance(permissions, dict):
            errors.append(f"{label}.permissions: expected six explicit action decisions")
            permissions = {}
        if set(permissions) != ACTIONS or any(v not in ("allowed", "denied", "unknown") for v in permissions.values()):
            errors.append(f"{label}.permissions: expected all six allowed/denied/unknown decisions")
        next_review = checked_date(source.get("next_review_on"), f"{label}.next_review_on", errors)
        fields = source.get("permitted_fields")
        if not isinstance(fields, list) or any(not nonempty(f) for f in fields):
            errors.append(f"{label}.permitted_fields: expected list of field names")
        if not isinstance(source.get("coverage_gaps"), list) or not source.get("coverage_gaps") or any(not nonempty(g) for g in source["coverage_gaps"]):
            errors.append(f"{label}.coverage_gaps: explicit limitations required")
        access = source.get("access_test_status")
        if access not in ("not_run", "authorized_success", "failed", "unavailable"):
            errors.append(f"{label}.access_test_status: invalid")
        if access in ("authorized_success", "failed", "unavailable"):
            if not nonempty(source.get("access_test_ref")):
                errors.append(f"{label}.access_test_ref: actual test outcome needs evidence")
        elif source.get("access_test_ref") is not None:
            errors.append(f"{label}: unrun access test cannot have a result reference")
        if access == "authorized_success" or source.get("last_success") is not None:
            last = checked_date(source.get("last_success"), f"{label}.last_success", errors)
            if last and last > as_of:
                errors.append(f"{label}.last_success: cannot be future")
            if access == "not_run":
                errors.append(f"{label}: unrun access test cannot claim successful access")
        if "allowed" in permissions.values():
            approval = source.get("approval")
            if not isinstance(approval, dict):
                errors.append(f"{label}.approval: allowed action needs scoped approval")
                approval = {}
            for field in ("reviewer", "legal_basis_ref", "scope"):
                if not nonempty(approval.get(field)):
                    errors.append(f"{label}.approval.{field}: required for allowed action")
            refs = approval.get("evidence_refs")
            if not isinstance(refs, list) or not refs or any(not nonempty(r) for r in refs):
                errors.append(f"{label}.approval.evidence_refs: required for allowed action")
            decided = checked_date(approval.get("decided_on"), f"{label}.approval.decided_on", errors)
            if decided and (decided > as_of or (next_review and next_review <= decided)):
                errors.append(f"{label}.approval: inconsistent dates")
            if next_review and next_review <= as_of:
                errors.append(f"{label}: permission review expired; pause allowed uses")
            for field in ("owner", "terms_version", "refresh_rule", "deletion_rule"):
                if not nonempty(source.get(field)):
                    errors.append(f"{label}.{field}: required for allowed action")
            if not fields:
                errors.append(f"{label}.permitted_fields: allowed scope must identify fields")
        if source.get("enabled") is True and (permissions.get("can_fetch") != "allowed" or access != "authorized_success"):
            errors.append(f"{label}: enabled source needs allowed fetch and successful authorized test")
        observations = source.get("observations")
        if not isinstance(observations, list) or not observations or any(not isinstance(o, dict) for o in observations):
            errors.append(f"{label}.observations: explicit observations required")
            continue
        for obs in observations:
            observation_ids.append(obs.get("id"))
            observed = checked_date(obs.get("on"), f"{label}.observation.on", errors)
            if observed and (observed > as_of or (reviewed and observed > reviewed)):
                errors.append(f"{label}.observation: future/unreviewed observation")
            if not nonempty(obs.get("id")) or not nonempty(obs.get("result")):
                errors.append(f"{label}.observation: id and narrow result required")
            kind = obs.get("kind")
            if kind not in ("documentation_read", "portal_read", "portal_shell", "repository_inspection"):
                errors.append(f"{label}.observation.kind: invalid")
            if kind != "repository_inspection":
                url = obs.get("url")
                if not isinstance(url, str) or not url.startswith("https://") or not urlsplit(url).hostname:
                    errors.append(f"{label}.observation.url: HTTPS source required")
    if any(not isinstance(i, str) for i in observation_ids) or len(set(i for i in observation_ids if isinstance(i, str))) != len(observation_ids):
        errors.append("register: observation IDs must be distinct strings")
    return errors


def parse_tracker(text):
    errors, tasks = [], {}
    chunks = re.split(r"(?m)^### (ORT-\d{3}) — [^\n]+\n", text)
    for i in range(1, len(chunks), 2):
        task_id, body = chunks[i:i + 2]
        if task_id in tasks:
            errors.append(f"tracker: duplicate {task_id}")
        match = re.search(r"(?m)^- \[([ x])\] \*\*(\w+) ·", body)
        deps = re.search(r"(?m)^- Dependencies: (.+)$", body)
        if not match or match[2] not in STATUSES or not deps:
            errors.append(f"tracker: malformed status/dependencies for {task_id}")
            continue
        status = match[2]
        if (match[1] == "x") != (status == "DONE"):
            errors.append(f"tracker: checkbox/status mismatch for {task_id}")
        tasks[task_id] = {"status": status, "dependencies": re.findall(r"\[(ORT-\d{3})\]", deps[1])}
    for task_id, task in tasks.items():
        for dep in task["dependencies"]:
            if dep not in tasks:
                errors.append(f"tracker: {task_id} depends on missing {dep}")
            elif task["status"] == "DONE" and tasks[dep]["status"] != "DONE":
                errors.append(f"tracker: DONE {task_id} depends on unfinished {dep}")
    visiting, visited = set(), set()

    def visit(task_id):
        if task_id in visiting:
            errors.append(f"tracker: dependency cycle at {task_id}")
            return
        if task_id in visited or task_id not in tasks:
            return
        visiting.add(task_id)
        for dep in tasks[task_id]["dependencies"]:
            visit(dep)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in tasks:
        visit(task_id)
    inventory = re.search(r"\*\*(\d+) tasks — ([^*]+)\*\*", text)
    counts = Counter(task["status"] for task in tasks.values())
    if not inventory or int(inventory[1]) != len(tasks):
        errors.append("tracker: missing or incorrect total inventory")
    if inventory:
        reported = {s: int(n) for n, s in re.findall(r"(\d+) (TODO|IN_PROGRESS|IN_REVIEW|BLOCKED|DONE|DEFERRED)\b", inventory[2])}
        if set(reported) != STATUSES or any(reported.get(s) != counts[s] for s in STATUSES):
            errors.append("tracker: status inventory disagrees with task records")
    if not tasks:
        errors.append("tracker: no task records found")
    return tasks, errors


def validate_discovery(data, as_of):
    errors = []
    participants = data.get("participants")
    if not isinstance(participants, list) or any(not isinstance(p, dict) for p in participants):
        return ["discovery.participants: expected session list"]
    if data.get("status") not in ("not_started", "in_progress", "complete"):
        errors.append("discovery.status: invalid")
    if data.get("status") == "not_started" and participants:
        errors.append("discovery: not_started contradicts completed sessions")
    ids = []
    for person in participants:
        ids.append(person.get("id"))
        for field in ("id", "consent_ref", "notes_ref"):
            if not nonempty(person.get(field)):
                errors.append(f"discovery.{field}: required completed-session evidence")
        if person.get("segment") not in ("consumer", "journalist_researcher", "creator_brand", "contributor"):
            errors.append("discovery.segment: invalid primary segment")
        if person.get("language") not in ("uz-Latn", "ru", "en") or type(person.get("primarily_mobile")) is not bool:
            errors.append("discovery: invalid language/device record")
        completed = checked_date(person.get("completed_on"), "discovery.completed_on", errors)
        if completed and completed > as_of:
            errors.append("discovery: future session cannot count as completed")
    if any(not isinstance(i, str) for i in ids) or len(set(i for i in ids if isinstance(i, str))) != len(ids):
        errors.append("discovery: participants must be distinct")
    if data.get("status") == "complete":
        if len(participants) < 12 or any(sum(p.get("language") == lang for p in participants) < 4 for lang in ("uz-Latn", "ru", "en")) or sum(p.get("primarily_mobile") is True for p in participants) < 6:
            errors.append("discovery: recruitment quotas unmet")
        if any(sum(p.get("segment") == segment for p in participants) < 3 for segment in ("consumer", "journalist_researcher", "creator_brand", "contributor")):
            errors.append("discovery: primary-segment quotas unmet")
        for field in ("synthesis_ref", "selection_decision_ref"):
            if not nonempty(data.get(field)):
                errors.append(f"discovery.{field}: required for completion")
    return errors


def validate_cases(data, as_of):
    errors = []
    cases = data.get("cases")
    if data.get("synthetic") is not True or not isinstance(cases, list) or any(not isinstance(c, dict) for c in cases):
        return ["editorial: expected explicitly synthetic case list"]
    ids = [c.get("id") for c in cases]
    if any(not isinstance(i, str) for i in ids) or len(ids) != 10 or set(i for i in ids if isinstance(i, str)) != {f"ED-{i:02d}" for i in range(1, 11)}:
        errors.append("editorial: ten distinct ED-01–ED-10 cases required")
    completed = 0
    for case in cases:
        for field in ("title", "facts", "proposed_claim", "allowed_conclusion"):
            if not nonempty(case.get(field)):
                errors.append(f"editorial.{field}: required")
        if case.get("expected_disposition") not in ("reject", "hold", "revise", "escalate"):
            errors.append("editorial: invalid draft disposition")
        for field in ("rules", "forbidden_inferences"):
            if not isinstance(case.get(field), list) or not case[field] or any(not nonempty(v) for v in case[field]):
                errors.append(f"editorial.{field}: required list")
        rules = case.get("rules")
        if not isinstance(rules, list) or any(not isinstance(rule, str) or rule not in {f"E{i:02d}" for i in range(1, 8)} for rule in rules):
            errors.append("editorial: unknown handbook rule")
        if "human_result" not in case:
            errors.append("editorial: human_result must be explicit null or evidence")
        result = case.get("human_result")
        if result is not None:
            completed += 1
            if not isinstance(result, dict):
                errors.append("editorial: human_result requires evidence object")
                continue
            for field in ("reviewer_ref", "evidence_ref", "decision", "disagreements"):
                if not nonempty(result.get(field)):
                    errors.append(f"editorial.human_result.{field}: required")
            on = checked_date(result.get("completed_on"), "editorial.human_result.completed_on", errors)
            if on and on > as_of:
                errors.append("editorial: future human result")
    if type(data.get("human_results_completed")) is not int or data.get("human_results_completed") != completed:
        errors.append("editorial: human result count disagrees with evidence")
    return errors


def validate_gate(data, discovery, cases, tasks):
    errors, blockers = [], []
    required_refs = {
        "ORT-011": ("written_legal_review_ref", "effective_law_review_ref", "operational_checklist_ref"),
        "ORT-012": ("source_access_decision_ref", "authorized_access_reports_ref"),
        "ORT-013": ("handbook_approval_ref", "staffing_commitments_ref", "tabletop_report_ref", "legal_reconciliation_ref"),
        "ORT-014": ("prototype_ref", "usability_report_ref", "accessibility_observations_ref"),
        "ORT-015": ("pilot_register_ref", "rights_records_ref", "quality_audit_ref", "capacity_calculation_ref"),
        "ORT-016": ("go_no_go_ref", "operating_commitments_ref", "vendor_quotes_ref", "name_domain_review_ref", "funding_runway_ref", "scope_revision_ref"),
    }
    for task_id in PH0_IDS:
        if tasks.get(task_id, {}).get("status") != "DONE":
            blockers.append(f"{task_id} is {tasks.get(task_id, {}).get('status', 'missing')}")
    if tasks.get("ORT-010", {}).get("status") == "DONE" and discovery.get("status") != "complete":
        errors.append("gate: DONE ORT-010 needs completed discovery evidence")
    numeric = {
        "ORT-014": ("participants", "uz_Latn", "ru", "en", "primarily_mobile", "comprehension_passes", "source_discovery_passes"),
        "ORT-015": ("candidate_count", "usable_count", "permitted_source_class_count"),
    }
    for task_id in PH0_IDS[1:]:
        record = data.get(task_id)
        if not isinstance(record, dict):
            errors.append(f"gate: {task_id} evidence record missing")
            continue
        done = tasks.get(task_id, {}).get("status") == "DONE"
        for field in required_refs[task_id]:
            value = record.get(field)
            if field not in record:
                errors.append(f"gate: {task_id}.{field} explicit value or null required")
            if field != "scope_revision_ref" and done and not nonempty(value):
                errors.append(f"gate: DONE {task_id} needs {field}")
            elif value is not None and not nonempty(value):
                errors.append(f"gate: {task_id}.{field} must be null or evidence reference")
        for field in numeric.get(task_id, ()):
            if type(record.get(field)) is not int or record[field] < 0:
                errors.append(f"gate: {task_id}.{field} must be a nonnegative integer")
        if task_id == "ORT-013" and done and cases.get("human_results_completed") != 10:
            errors.append("gate: DONE ORT-013 requires ten actual human case results")
        if task_id == "ORT-014" and all(type(record.get(f)) is int for f in numeric[task_id]):
            n = record["participants"]
            if record["uz_Latn"] + record["ru"] + record["en"] != n or any(record[f] > n for f in ("primarily_mobile", "comprehension_passes", "source_discovery_passes")):
                errors.append("gate: ORT-014 counts are inconsistent")
            if done and (n != 12 or min(record[f] for f in ("uz_Latn", "ru", "en")) < 4 or record["primarily_mobile"] < 6 or min(record["comprehension_passes"], record["source_discovery_passes"]) < 10):
                errors.append("gate: DONE ORT-014 has not met the 12-person PLAN thresholds")
        if task_id == "ORT-015" and all(type(record.get(f)) is int for f in numeric[task_id]):
            if record["usable_count"] > record["candidate_count"] or record["permitted_source_class_count"] > record["usable_count"]:
                errors.append("gate: ORT-015 counts are inconsistent")
            if done and (record["candidate_count"] < 50 or record["usable_count"] < 30 or record["permitted_source_class_count"] < 2):
                errors.append("gate: DONE ORT-015 has not met pilot thresholds")
        if task_id == "ORT-016":
            decision = record.get("decision")
            if decision not in ("pending", "go", "narrowed_go", "no_go"):
                errors.append("gate: ORT-016 decision invalid")
            if done and decision == "pending":
                errors.append("gate: DONE ORT-016 needs an actual decision")
            if decision == "narrowed_go" and not nonempty(record.get("scope_revision_ref")):
                errors.append("gate: narrowed_go requires recorded scope revisions")
            if decision not in ("go", "narrowed_go"):
                blockers.append(f"ORT-016 decision is {decision}; next-phase work is not authorized by this check")
    return errors, blockers


def check_links(root):
    errors = []
    markdown_paths = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", ".venv", ".cache", ".python", "staticfiles", "artifacts"}]
        markdown_paths.extend(Path(folder) / name for name in files if name.endswith(".md"))
    for path in markdown_paths:
        text = path.read_text(encoding="utf-8-sig")
        for raw in re.findall(r"(?<!!)\[[^\]\n]*\]\(([^)\n]+)\)", text):
            url = urlsplit(raw.strip("<>"))
            if url.scheme or url.netloc:
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not target.is_relative_to(root.resolve()) or not target.is_file():
                errors.append(f"link: {path.relative_to(root)} -> {raw} missing/outside repository")
                continue
            if url.fragment and target.suffix == ".md":
                body = target.read_text(encoding="utf-8-sig")
                anchors = set(re.findall(r'<a id="([^"]+)"', body))
                for heading in re.findall(r"(?m)^#{1,6} (.+)$", body):
                    anchors.add(re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-"))
                if unquote(url.fragment) not in anchors:
                    errors.append(f"link: {path.relative_to(root)} -> {raw} unknown anchor")
    return errors


def verify_repository(root, as_of):
    errors, records = [], {}
    for name in ("source-register", "discovery-results", "editorial-cases", "gate-evidence"):
        path = root / "docs" / "ph0" / f"{name}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
                raise ValueError("expected object with schema_version 1")
            records[name] = data
        except (OSError, ValueError) as exc:
            errors.append(f"{path.name}: {exc}")
    tasks, tracker_errors = parse_tracker((root / "TRACKER.md").read_text(encoding="utf-8-sig"))
    errors.extend(tracker_errors)
    errors.extend(check_links(root))
    blockers = []
    if len(records) == 4:
        errors.extend(validate_sources(records["source-register"], as_of))
        errors.extend(validate_discovery(records["discovery-results"], as_of))
        errors.extend(validate_cases(records["editorial-cases"], as_of))
        gate_errors, blockers = validate_gate(records["gate-evidence"], records["discovery-results"], records["editorial-cases"], tasks)
        errors.extend(gate_errors)
    return errors, blockers, tasks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-ready", action="store_true", help="exit 2 when PH0 remains open")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(timezone(timedelta(hours=5))).date(), help="review date; defaults to Asia/Tashkent calendar date")
    args = parser.parse_args()
    errors, blockers, tasks = verify_repository(ROOT, args.as_of)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"PASS: packet integrity, eight source families, ten synthetic cases, local links and {len(tasks)} task records ({args.as_of}).")
    if blockers:
        print("NOT_READY: PH0 has not passed. " + "; ".join(blockers))
    else:
        print("Recorded PH0 evidence is structurally complete; human acceptance and evidence authentication still required.")
    return 2 if args.require_ready and blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
