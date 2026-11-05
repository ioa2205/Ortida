# ORT-011 counsel brief and decision checklist — draft v0.1

Prepared 2026-11-05. **Counsel/privacy lead unassigned; legal decisions and approvals absent.** This is a request specification for professional review, not legal advice or an interpretation of current law. The source-linked legal research in [PLAN §4.4](../../PLAN.md#44-legal-findings-and-launch-gates) is a baseline to verify, not clearance. No source or production personal-data use is enabled.

## Operator facts to establish before an opinion

| Required fact | Current answer / next action |
| --- | --- |
| Legal operator, incorporation, establishments, applicable jurisdictions | Unknown; product owner supplies actual facts |
| Funding, media/editorial operation, intended audiences and monetization | Proposed public research service; funding/operator arrangements unconfirmed |
| Named accountable controller/privacy contact/editor and service hours | Unassigned; obtain commitments and escalation coverage |
| Data categories | Proposed public professional identity, account attribution, dated assertions, citations, private submissions/contacts/cases, user accounts/notes and operational logs; approve exact fields |
| Hosting, backup, object storage, mail, CDN, monitoring/AI vendors | None selected/contracted; local Uzbekistan storage is a provisional design default, not an adequacy conclusion |
| Source/class inventory and use routes | [Eight-family register](source-register.json), all disabled and permissions unresolved |
| Real example documents, consent forms, source licenses, processing contracts | Not supplied; provide privately only after appropriate handling instructions |

## Written review scope

For each row, counsel records the effective Uzbek text/edition/date, applicable provisions and amendments, operator facts relied upon, allowed/prohibited/conditional uses, conditions, accountable person, evidence reference, decision date and re-review trigger. Select law effective on the relevant processing/publication date; explain any language/translation uncertainty. Obtain an actual written signed/attributed professional opinion; the Codex preparation review cannot substitute for it.

| Decision | Questions to resolve | Result |
| --- | --- | --- |
| L01 Operator and media status | Is the operation regulated as media/another publisher? Registration, jurisdiction, contact and reply/refutation duties? | Pending |
| L02 Named profiles and lawful processing | Basis and notice for professional identity/accounts, indexing, relationship assertions, search, aliases and subject requests? What cannot be collected? | Pending |
| L03 Registration/localization/transfers | Apply current Personal Data Law, effective 2026 amendments and adequacy rules to actual categories, systems and vendors; registration and foreign processing route, if any? | Pending |
| L04 Source access and reuse | For each proposed field/asset/route, separate fetch, original retention, excerpt display, export, derived analytics, and ML/OCR/translation; whose consent/license is required? | Pending |
| L05 Advertising/restricted categories | Permitted presentation/quotations/outbound links, language and identification obligations, restricted products and future Ortida monetization? | Pending |
| L06 Copyright and attribution | Permissible excerpt scope, locators, redaction, images/video/transcripts and takedown; does a submission actually grant relevant rights? | Pending |
| L07 Reputation and publication liability | Substantiation, response opportunity, wording, correction/refutation, evidentiary authentication, escalation and remedies? | Pending |
| L08 Minors and sensitive/private material | Adult-only pilot checks; reject/escalate private messages, identifiers, health/family/private locations and allegations; any special treatment? | Pending |
| L09 Subject/representative rights | Safe verification without default government-ID collection; access/correction/erasure/objection/appeal; applicable deadlines and exemptions? | Pending |
| L10 Incident obligations | Applicable cybersecurity/other regimes; reporting thresholds, authority/subject notices, exact legal deadlines, business-day rules and responsible contacts? | Pending |
| L11 Retention, backup and holds | Approve or replace every proposed retention class; source-specific clocks, deletion-ledger minimality, restricted audit and recovery suppression; scoped holds and expiry? | Pending |
| L12 Vendors and cross-border services | Contractual safeguards, subprocessor list, data flows including telemetry/CDN/email/AI, physical locations, onward transfers and deletion proof? | Pending |
| L13 Other applicable regimes | Procurement, consumer protection, contractual obligations, criminal/administrative publication duties and any foreign privacy regime based on actual facts? | Pending |

Starting references to recheck: [Personal Data Law](https://lex.uz/ru/docs/4396419), [Resolution 415](https://lex.uz/docs/8369688), [Advertising Law](https://lex.uz/ru/docs/6052633), [Civil Code](https://lex.uz/ru/docs/111181), [Informatization Law](https://lex.uz/ru/docs/82956), [Mass Media Law](https://www.lex.uz/mact/1106875), [Copyright Law](https://lex.uz/ru/docs/1023494). These are references from PLAN, not newly verified legal conclusions. Counsel must identify additional applicable texts and the correct effective editions.

## Use-case and retention decisions

Assess separately: public link-only citations; necessary excerpts; retained originals; public redacted derivatives; authenticated contract/payment evidence; direct submissions with third-party personal data; representative responses; private accounts/lists/alerts; CSV/JSON/public API; coverage/analytics; any ML/OCR/translation. Each decision names allowed fields, lawful basis, source authority, display/export audience, prohibited material, location, retention/refresh clock, revocation action and required review. A permission for one route does not authorize another.

Review all [DESIGN §7.6 defaults](../../DESIGN.md#76-retention-and-deletion): 7-day abandoned uploads; 90-day rejected evidence/contact and closed-case contact; necessity-limited supporting evidence; source-specific API clocks; 30-day request/90-day security logs; proposed 24-month editorial audit; 35-day recovery copies. These are design proposals only. More restrictive source/legal rules prevail. Document how erasure reaches derivatives, extracted text, jobs, projections, exports, notifications and backups before recovery serves traffic.

Return an operational checklist: permitted and prohibited cases; escalation triggers; approved vendors/locations; deadline table with source and accountable person; notice/request templates; documented source-use decisions; retention/deletion/hold rules; unresolved issues and review date. Reconcile with [editorial handbook](editorial-handbook.md) and source register. If a decision is conditional, dependent processing stays disabled until its conditions are evidenced.

## Decision record template (unfilled)

```text
Decision ID / version:
Operator and use case / data fields:
Effective law edition, language, amendments, sources:
Source permission and purpose / allowed audience:
Allowed / prohibited / conditional uses and reasons:
Hosting / transfers / vendors / registration:
Retention / refresh / deletion / hold / backup handling:
Subject requests / incident deadlines / escalation contacts:
Conditions and unresolved issues:
Counsel / privacy lead / date / private opinion reference:
Accountable operational owner / implementation evidence:
Re-review date / trigger:
```

ORT-011 remains incomplete until the actual written review and operational decisions exist. D01 and the legal parts of D02 remain open. No production collection/publication is authorized by this brief.
