"""Regression checks for false grants and false PH0 completion claims.

Any approvals or session data constructed here are synthetic, in-memory test
values. They never enter the real source register, tracker or result files.
"""

import json
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path

from tools.verify_ph0 import (
    check_links,
    parse_tracker,
    validate_cases,
    validate_discovery,
    validate_gate,
    validate_sources,
    verify_repository,
)

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 11, 5)


def record(name):
    return json.loads((ROOT / "docs" / "ph0" / f"{name}.json").read_text(encoding="utf-8"))


class SourcePermissionTests(unittest.TestCase):
    def setUp(self):
        self.data = record("source-register")
        self.source = self.data["sources"][0]

    def test_documentation_only_register_is_valid_and_disabled(self):
        self.assertEqual(validate_sources(self.data, AS_OF), [])
        self.assertTrue(all(s["enabled"] is False for s in self.data["sources"]))

    def test_unknown_permission_cannot_enable_source(self):
        self.source["enabled"] = True
        self.assertTrue(any("enabled source" in e for e in validate_sources(self.data, AS_OF)))

    def test_strings_cannot_masquerade_as_boolean_flags(self):
        self.source["enabled"] = "false"
        self.assertTrue(any("expected boolean" in e for e in validate_sources(self.data, AS_OF)))

    def test_fetch_grant_needs_scoped_review_evidence(self):
        self.source["permissions"]["can_fetch"] = "allowed"
        self.assertTrue(any("approval" in e for e in validate_sources(self.data, AS_OF)))

    def test_export_and_ml_are_independent_permission_checks(self):
        for action in ("can_export", "can_process_with_ml"):
            with self.subTest(action=action):
                data = deepcopy(self.data)
                data["sources"][0]["permissions"][action] = "allowed"
                self.assertTrue(validate_sources(data, AS_OF))

    def test_missing_action_is_not_an_implicit_grant(self):
        del self.source["permissions"]["can_export"]
        self.assertTrue(any("six" in e for e in validate_sources(self.data, AS_OF)))

    def test_documentation_observation_is_not_successful_api_access(self):
        self.source["access_test_status"] = "authorized_success"
        self.assertTrue(any("actual test outcome" in e for e in validate_sources(self.data, AS_OF)))

    def test_future_observation_is_rejected(self):
        self.source["observations"][0]["on"] = "2026-11-06"
        self.assertTrue(any("future" in e for e in validate_sources(self.data, AS_OF)))

    def test_missing_source_family_is_rejected(self):
        self.data["sources"].pop()
        self.assertTrue(any("eight" in e for e in validate_sources(self.data, AS_OF)))

    def test_past_success_does_not_hide_current_access_failure(self):
        self.source["access_test_status"] = "failed"
        self.source["access_test_ref"] = "SYNTHETIC-FAILURE-REPORT"
        self.source["last_success"] = "2026-11-01"
        self.assertEqual(validate_sources(self.data, AS_OF), [])

    def test_expired_permission_is_rejected(self):
        self.source.update({
            "owner": "SYNTHETIC-OWNER", "terms_version": "SYNTHETIC-VERSION",
            "permitted_fields": ["synthetic_field"], "refresh_rule": "SYNTHETIC-RULE",
            "deletion_rule": "SYNTHETIC-RULE", "next_review_on": "2026-11-05",
            "approval": {"reviewer": "SYNTHETIC-REVIEWER", "decided_on": "2026-11-01", "legal_basis_ref": "SYNTHETIC-LEGAL", "evidence_refs": ["SYNTHETIC-EVIDENCE"], "scope": "SYNTHETIC-SCOPE"},
        })
        self.source["permissions"]["can_fetch"] = "allowed"
        self.assertTrue(any("expired" in e for e in validate_sources(self.data, AS_OF)))

    def test_scoped_fetch_grant_does_not_grant_other_actions(self):
        self.source.update({
            "owner": "SYNTHETIC-OWNER", "terms_version": "SYNTHETIC-VERSION",
            "permitted_fields": ["synthetic_field"], "refresh_rule": "SYNTHETIC-RULE",
            "deletion_rule": "SYNTHETIC-RULE", "next_review_on": "2026-12-05",
            "approval": {"reviewer": "SYNTHETIC-REVIEWER", "decided_on": "2026-11-01", "legal_basis_ref": "SYNTHETIC-LEGAL", "evidence_refs": ["SYNTHETIC-EVIDENCE"], "scope": "SYNTHETIC-SCOPE"},
            "enabled": True, "access_test_status": "authorized_success",
            "access_test_ref": "SYNTHETIC-ACCESS-REPORT", "last_success": "2026-11-05",
        })
        self.source["permissions"]["can_fetch"] = "allowed"
        self.assertEqual(validate_sources(self.data, AS_OF), [])
        self.assertEqual(self.source["permissions"]["can_export"], "unknown")
        self.assertEqual(self.source["permissions"]["can_process_with_ml"], "unknown")


class EvidenceAndGateTests(unittest.TestCase):
    def setUp(self):
        self.discovery = record("discovery-results")
        self.cases = record("editorial-cases")
        self.gate = record("gate-evidence")
        self.tasks, errors = parse_tracker((ROOT / "TRACKER.md").read_text(encoding="utf-8"))
        self.assertEqual(errors, [])

    def test_draft_expected_answers_do_not_count_as_human_results(self):
        self.cases["human_results_completed"] = 10
        self.assertTrue(any("count disagrees" in e for e in validate_cases(self.cases, AS_OF)))

    def test_malformed_human_result_cannot_pass(self):
        self.cases["cases"][0]["human_result"] = "approved"
        self.assertTrue(any("evidence object" in e for e in validate_cases(self.cases, AS_OF)))

    def test_malformed_rules_produce_validation_error(self):
        for malformed in (None, [{}]):
            with self.subTest(value=malformed):
                self.cases["cases"][0]["rules"] = malformed
                self.assertTrue(validate_cases(self.cases, AS_OF))

    def test_empty_interviews_cannot_be_marked_complete(self):
        self.discovery["status"] = "complete"
        self.assertTrue(any("quotas unmet" in e for e in validate_discovery(self.discovery, AS_OF)))

    def test_duplicate_participant_cannot_count_twice(self):
        person = {"id": "SYNTHETIC-PERSON", "segment": "consumer", "language": "ru", "primarily_mobile": True, "consent_ref": "SYNTHETIC-CONSENT", "notes_ref": "SYNTHETIC-NOTES", "completed_on": "2026-11-05"}
        self.discovery.update(status="in_progress", participants=[person, deepcopy(person)])
        self.assertTrue(any("distinct" in e for e in validate_discovery(self.discovery, AS_OF)))

    def test_open_gate_reports_blockers_without_invalidating_drafts(self):
        errors, blockers = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertEqual(errors, [])
        self.assertTrue(any("ORT-010" in b for b in blockers))
        self.assertTrue(any("decision is pending" in b for b in blockers))

    def test_done_legal_task_needs_written_decision(self):
        self.tasks["ORT-011"]["status"] = "DONE"
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("written_legal_review_ref" in e for e in errors))

    def test_removing_required_evidence_key_cannot_bypass_gate(self):
        self.tasks["ORT-011"]["status"] = "DONE"
        self.gate["ORT-011"] = {}
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("written_legal_review_ref" in e for e in errors))

    def test_done_tabletop_requires_actual_results(self):
        self.tasks["ORT-013"]["status"] = "DONE"
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("ten actual human" in e for e in errors))

    def test_small_pilot_cannot_pass(self):
        self.tasks["ORT-015"]["status"] = "DONE"
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("pilot thresholds" in e for e in errors))

    def test_boolean_is_not_a_measured_count(self):
        self.gate["ORT-014"]["participants"] = True
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("nonnegative integer" in e for e in errors))

    def test_narrowed_go_needs_scope_revision(self):
        self.gate["ORT-016"]["decision"] = "narrowed_go"
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("scope revisions" in e for e in errors))

    def test_no_go_never_authorizes_the_next_phase(self):
        self.gate["ORT-016"]["decision"] = "no_go"
        errors, blockers = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertEqual(errors, [])
        self.assertTrue(any("decision is no_go" in b for b in blockers))

    def test_usability_completion_requires_comprehension_threshold(self):
        self.tasks["ORT-014"]["status"] = "DONE"
        self.gate["ORT-014"].update({
            "prototype_ref": "SYNTHETIC-PROTOTYPE", "usability_report_ref": "SYNTHETIC-REPORT",
            "accessibility_observations_ref": "SYNTHETIC-OBSERVATIONS", "participants": 12,
            "uz_Latn": 4, "ru": 4, "en": 4, "primarily_mobile": 6,
            "comprehension_passes": 9, "source_discovery_passes": 12,
        })
        errors, _ = validate_gate(self.gate, self.discovery, self.cases, self.tasks)
        self.assertTrue(any("PLAN thresholds" in e for e in errors))


class RepositoryTests(unittest.TestCase):
    def test_repository_is_consistent_but_phase_is_open(self):
        errors, blockers, tasks = verify_repository(ROOT, AS_OF)
        self.assertEqual(errors, [])
        self.assertTrue(blockers)
        self.assertIn("ORT-017", tasks)

    def test_done_task_with_unfinished_dependency_is_rejected(self):
        tracker = """Current inventory: **2 tasks — 1 DONE, 1 TODO, 0 IN_PROGRESS, 0 IN_REVIEW, 0 BLOCKED, 0 DEFERRED.**
### ORT-010 — First
- [ ] **TODO · P0**
- Dependencies: none.
### ORT-011 — Second
- [x] **DONE · P0**
- Dependencies: [ORT-010](#ort-010).
"""
        _, errors = parse_tracker(tracker)
        self.assertTrue(any("unfinished ORT-010" in e for e in errors))

    def test_dependency_cycle_is_rejected(self):
        tracker = """Current inventory: **2 tasks — 0 DONE, 2 TODO, 0 IN_PROGRESS, 0 IN_REVIEW, 0 BLOCKED, 0 DEFERRED.**
### ORT-010 — First
- [ ] **TODO · P0**
- Dependencies: [ORT-011](#ort-011).
### ORT-011 — Second
- [ ] **TODO · P0**
- Dependencies: [ORT-010](#ort-010).
"""
        _, errors = parse_tracker(tracker)
        self.assertTrue(any("cycle" in e for e in errors))

    def test_broken_file_and_anchor_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "test.md").write_text("# Present\n[missing](missing.md)\n[anchor](#absent)\n", encoding="utf-8")
            errors = check_links(root)
            self.assertEqual(len(errors), 2)


if __name__ == "__main__":
    unittest.main()
