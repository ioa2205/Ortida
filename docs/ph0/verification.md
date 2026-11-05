# ORT-017 verification record

Verified 2026-11-05 (Asia/Tashkent calendar date). Verifier: Codex, local preparation review only. **ORT-017 preparation acceptance met; PH0 gate NOT_READY.** No independent human, legal, access, editorial or usability acceptance is claimed.

Scope: discovery protocol and empty result template; counsel brief; eight-family documentation-only source register/report; draft editorial handbook and ten synthetic cases; empty [gate evidence ledger](gate-evidence.json); and packet validation tooling.

## Executed verification

Environment: Windows PowerShell; local Python **3.12.5**. The checker/tests use the standard library only, with no dependency installation. This does not establish compatibility of the planned Python 3.13/Django application; no application exists yet.

| Command / check | Observed result |
| --- | --- |
| `python tools/verify_ph0.py --as-of 2026-11-05` | Exit 0. Packet integrity, eight source families, ten synthetic cases, local Markdown file/anchor targets, 49 task records, inventory and dependency consistency passed. Reports PH0 NOT_READY. |
| `python -m unittest discover -s tests -v` | **30 tests passed**, 0 failures/errors; observed run time 0.549 s. Tests include positive and negative cases. |
| `python tools/verify_ph0.py --require-ready --as-of 2026-11-05` | Expected NOT_READY. Native Python process exit **2**, explicitly captured/confirmed through `subprocess.run`; the PowerShell tool adapter reported the direct nonzero command generically as exit 1. No gate pass claimed. |
| Repository and recorded-evidence inspection | Initially only PLAN/DESIGN/TRACKER; no `.git`, application or applicable AGENTS.md. Final result ledgers remain empty; eight null source approvals, eight disabled sources, six unknown use decisions per source, ten null human tabletop results. |

Negative cases reject enabled unknown access, truthy-string flags, missing action decisions, unsupported fetch/export/ML grants, fake API success from documentation, future observations, omitted source families, expired approvals, duplicate participants, fabricated tabletop counts, missing required evidence keys, premature legal/tabletop/pilot/usability completion, narrowed-go without recorded scope, dependency cycles, completed tasks with unfinished dependencies, and broken local links/anchors. A scoped synthetic fetch grant passes its structural checks without upgrading export or ML permission; an explicit no-go keeps next-phase readiness closed. Synthetic test values exist only in memory and never enter the actual result ledgers.

Review fixes: require every evidence-reference key even if a whole decision record is emptied; report malformed tabletop rules instead of raising on invalid types; and allow a failed access report to retain an earlier last-success date rather than implying current successful access. Added regressions cover these behaviors.

## ORT-017 acceptance review

| Criterion | Evidence / disposition |
| --- | --- |
| Discovery fieldwork preparation | [Protocol](discovery.md) covers 12 adults, four primary segments, language/mobile mix, consent handling, neutral questions, contrary evidence, demand signals, top-three-job synthesis and transparent cohort/category method. [Results](discovery-results.json) empty. Preparation complete; ORT-010 interviews/synthesis not done. |
| Counsel-ready checklist | [Brief](legal-review.md) identifies missing operator/vendor facts, L01–L13 review scope, current effective-law review, permitted/prohibited use decisions, proposed retention classes and an unfilled decision template. Preparation complete; ORT-011 written professional review absent. |
| Source register and observations | [Register](source-register.json) and [report](source-access.md) cover eight families and 12 observations: eleven documentation/landing-page reads plus one repository inventory. Consultation/extraction is distinguished from authorization and actual content access. All sources remain disabled; ORT-012 actual access/use review is incomplete. |
| Editorial draft and cases | [Handbook](editorial-handbook.md) covers all nine predicates, financial stages, evidence/temporal/identity rules, conflicts, independent/additional senior review, responses/corrections/appeals, emergency restriction, retention and staffing. [Ten cases](editorial-cases.json) desk-reviewed against PLAN/DESIGN; no human results or approvals. Preparation complete; ORT-013 approval/tabletop/staffing not done. |
| Repeatable validation | [Checker](../../tools/verify_ph0.py), [30 regressions](../../tests/test_verify_ph0.py) and empty gate ledger verify structure and reject unsupported completion/grants. No network or ingestion behavior in the checker. |
| Phase and document consistency | PLAN/DESIGN v1.1 describe additive ORT-017 and its limits. ORT-010–016 retain all acceptance criteria; ORT-100 still depends on ORT-016. No criterion moved, weakened or treated as waived. |

## Limits and resume point

No real interviews, source content pilot, access grants, written legal opinion, staffing commitments, human tabletop, clickable prototype, native-language sign-off, manual accessibility test, application/security/performance test, CI run, provisioning or deployment occurred. No Git diff/commit evidence is available because this folder is not a Git repository. Public-reader availability and other release metrics are unmeasured.

Evidence references and recorded counts require human authentication and substantive acceptance review. This checker establishes neither legal permission nor the truth of an assertion. It is preparation tooling, not runtime authorization or publication enforcement.

**External blockers:** assign the researcher and recruit consenting participants (ORT-010); identify the actual operator and engage Uzbek counsel/privacy lead (ORT-011); assign data/counsel owners and establish specific permitted pilot-source access (ORT-012); assign managing editor, independent/additional senior and appeal coverage, then approve/tabletop/reconcile policy (ORT-013). Review blockers on 2026-11-12 or as soon as evidence arrives.

**Next task: ORT-010 actual discovery interviews and synthesis**, using the prepared protocol. Legal/source/editorial reviewers can work independently alongside discovery. ORT-014/015/016 remain TODO on dependencies. Synthetic-only scaffolding is permitted by PLAN but was not started in this PH0 preparation batch. The service plan is not fully verified complete.
