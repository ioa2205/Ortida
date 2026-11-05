# PH0 fieldwork and decision packet

Prepared 2026-11-05 by Codex for [ORT-017](../../TRACKER.md#ort-017). **Draft preparation; PH0 has not passed.** No participant has been interviewed, no counsel or editor has approved this packet, no source has been enabled, and no real evidence has been collected. The authoritative scope and acceptance criteria remain in [PLAN](../../PLAN.md) and [TRACKER](../../TRACKER.md).

| Artifact | Use | Remaining acceptance owner |
| --- | --- | --- |
| [Discovery protocol](discovery.md) and [empty results](discovery-results.json) | Recruit, interview, synthesize, select cohort transparently | ORT-010: product researcher, unassigned |
| [Legal review brief](legal-review.md) | Obtain dated, scoped written decisions and permitted use cases | ORT-011: Uzbek counsel and privacy lead, unassigned |
| [Source access report](source-access.md) and [register](source-register.json) | Distinguish observed documentation from actual access and use rights | ORT-012: data lead and counsel, unassigned |
| [Editorial handbook](editorial-handbook.md) and [tabletop cases](editorial-cases.json) | Approve wording, independent review, escalation and staffing; run ten cases | ORT-013: managing editor and independent reviewer, unassigned |
| [Verification report](verification.md) | Reproduce local checks and see their limits | ORT-017: Codex, preparation verification only |

Start by assigning the ORT-010–013 accountable people. The researcher can arrange discovery while counsel and the data lead resolve selected sources and the editor reviews the handbook. This packet authorizes no outreach or collection. Recruitment/contact records, recordings, legal opinions, credentials, and real candidate evidence belong in approved private storage after an appropriate handling decision; repository templates contain only empty or synthetic material. Record a non-sensitive reference here when private evidence becomes available.

The next product task is **ORT-010: conduct and synthesize the 12 discovery interviews**. ORT-014 awaits ORT-010 and ORT-013. ORT-015 awaits legal, source and editorial decisions. ORT-016 requires all PH0 acceptance, actual operating commitments, and a recorded go/no-go. Synthetic-only scaffolding is permitted by PLAN, but this run prioritizes PH0 preparation; no production foundation task or phase exit is claimed.

Run from the repository root with Python 3.12 or newer (standard library only):

```powershell
python tools/verify_ph0.py
python -m unittest discover -s tests -v
python tools/verify_ph0.py --require-ready
```

The first command validates packet structure, source-permission safeguards, local Markdown targets, task counts and dependency consistency. The last command must currently return **exit 2 / NOT_READY**: every ORT-010–016 task must be DONE before that check passes. A zero exit on structural checks does not establish consent, legality, source access, editorial approval, participant outcomes, application behavior, or a passed release gate. The checker cannot authenticate human evidence; acceptance review remains mandatory.

Next blocker review: **2026-11-12**, or immediately when an owner/evidence becomes available. This is a review date, not a scheduled reminder or promised completion date.
