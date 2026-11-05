# ORT-013 editorial handbook — draft v0.1

Prepared 2026-11-05 from [PLAN §5](../../PLAN.md#5-evidence-and-editorial-policy) and [DESIGN §6](../../DESIGN.md#6-domain-model). **Not approved or operational.** Managing editor, researcher, independent reviewer, senior editor/privacy responder and legal contact are unassigned. No human tabletop has occurred. Reconcile this draft with ORT-011 and obtain actual staffing commitments before PH0 exit. Changes to meanings require a policy version, training and affected-record re-review.

## E01 — Decide what the evidence actually supports

The publication unit is a dated, scoped assertion supported by citations to material fields. A public page, screenshot count, graph position, repeated allegation or editorial review badge does not independently prove payment, ownership or authenticity. Preserve original wording/language, exact locator, source publication date, access/capture time and the assertion's event/valid time. Hashes establish integrity since capture, not truth of the underlying source.

Separate four concepts:

| Basis | Permitted wording | Boundary |
| --- | --- | --- |
| Affirmative recommendation, sales invitation, discount/affiliate CTA or explicit advertising presentation | Observed promotion | Incidental logos, tags, ordinary mentions and personal association are insufficient. |
| Explicit publisher/platform partnership, advertising, affiliate or gift label | Commercial disclosure, with exact observed label and scope | No invented payer, cash amount, fee or completed payment. A gift is not cash. Missing hashtag is not automatically unlawful advertising. |
| Authenticated agreement or attributable confirmation identifying parties, terms and scope | Commercial engagement; “Fee agreement documented” only with documentary fee basis | Payment completion remains unknown. Do not extend one engagement to unrelated posts. |
| Evidence identifying a completed payment, parties, scope and date | “Payment recorded,” after financial/senior review | An invoice, tender estimate, award, fee promise or graph path is insufficient. Unknown amount/payer remains unknown. |

Compensation kind (`unknown`, `unspecified_commercial`, `non_cash`, `cash`, `mixed`), financial stage (`not_established`, `fee_agreed`, `payment_recorded`), evidence basis, editorial state, dispute and source availability remain separate. No undifferentiated “paid/verified” badge. Null values are never zero. A strong claim needs qualifying inspectable public support or a legally displayable redacted excerpt; a private original alone cannot support it publicly.

## E02 — Apply the typed taxonomy

| Directed predicate | Allowed endpoints and support | Prohibited shortcut |
| --- | --- | --- |
| `promoted` | Person/organization → product/brand; attributed public affirmative promotion | Mention → promotion; promotion → payment |
| `commercial_engagement` | Brand/organization → person/organization; explicit commissioning party, recipient and scope with disclosure/documentation | Unknown payer → guessed brand payer; fee → payment |
| `product_of_brand` | Product → brand; direct catalog/equivalent documentation with supported date | Today's brand applied to every historical promotion |
| `operated_by` | Brand → organization; legal operator document, jurisdiction and scope | Brand, trademark owner and company treated as identical |
| `represents` | Agency-role organization → person/brand/organization; dated roster/confirmation/agreement and scope | Dated listing → indefinite exclusive representation |
| `provides_campaign_services` | Agency-role organization → brand/organization; explicit campaign credit/agreement | Service credit → ownership or representation |
| `owns_equity_in` | Person/organization → organization; authoritative/authenticated ownership document | Founder/director → current owner; registered shareholder → ultimate beneficial owner |
| `sponsors_media` | Brand/organization → media-role organization; explicit outlet/program sponsorship | Sponsorship → editorial control, ownership or cash payment |
| `public_ad_contract` | Public-body organization → supplier organization; identifiable advertising-related award/executed contract and lifecycle | Tender-only notice → supplier award; award → payment; agency supplier → every creator |

PH4 predicates are schema vocabulary and tabletop context here; meaningful agency/media/ownership/contract collections require the PH4 gate. Indirect reporting may be attributed as narrative context or contradiction. It cannot alone create a documented ownership/payment/contract edge. No public free-form `connected_to` edge or accusation from proximity.

## E03 — Resolve identity, scope, duplicates and dates

Use public professional identity with minimum necessary disambiguation. Person, social account, brand, product and legal organization are distinct. Preserve original scripts and aliases. A name/transliteration/visual match suggests a candidate only; person merges require review and an undo record. Dated account attribution handles reused usernames. Do not publish private contact details, birth dates, addresses or personal identifiers merely to disambiguate. The proposed pilot excludes child creators; uncertain adult eligibility stays out pending resolution.

One post with two screenshots remains one source item. A post with two products may have two target assertions but one occurrence in aggregate actor/source-item counts. Distinct cross-platform posts remain distinct unless an explicit grouping is reviewed; copied reporting is not independent corroboration. Record exact source IDs and conflict/duplicate decisions.

Keep source publication, capture, event/valid and Ortida publication clocks distinct. Exact/day/month/year/range/unknown precision must match support. Unknown event dates are not capture dates. An interval with unknown end does not prove continuation; `ongoing_as_of` stops at its documented as-of bound. Ownership snapshots do not interpolate between filings. Retain uncertainty in wording and filters; no invented timestamps or ownership shares.

## E04 — Prepare, review and publish independently

The preparer records predicate/endpoints, scope, each material field's supporting/contradicting citations and locators, public inspectability, authenticity checks, four clocks, unknowns, source-use rights, redaction, identity decisions, translation status, conflicts and response opportunity. Treat forged or unverifiable documents as a hold/rejection/escalation, not a stronger claim. Contributor possession is not proof of authenticity or rights.

Required independent checklist:

1. Identity and account attribution unambiguous; correct kind/direction/scope and no unresolved duplicate.
2. Every material field supported; contradiction and source authority assessed; qualifying support publicly inspectable or lawful redacted excerpt available.
3. Temporal/financial labels no stronger than support; unknowns explicit; wording and translations preserve meaning.
4. Actual SourcePolicy permits each storage/display/derivative use; required scans, minimization and redaction complete. Public visibility alone is insufficient.
5. Conflicts declared and recusal resolved; required response opportunity recorded; legal/sensitive escalation complete.
6. Independent approval tied to this submitted revision; additional senior approval when required. A changed material field needs a new revision and fresh review.

The author cannot be either approver. Financial documentation, paid engagements, recorded payments, ownership, public contracts and escalated sensitive disputes require an **additional** senior approval. The independent and additional senior decisions must be separately attributable; staff assignments must support separation rather than an author approving under another role. Technical administration alone grants no editorial publishing authority.

Disclose financial, professional, personal and subject-related conflicts privately to the managing editor. Reassign the conflicted person; an undeclared conflict discovered later reopens review. No assigned unconflicted reviewer or senior responder means hold. Never invent reviewer identities to pass a gate.

Decisions: request changes with deficient fields; reject with reason; approve only after all mandatory checks; escalate for ambiguity/sensitive risk; restrict immediately where safety/substantiation requires it. Publication must be atomic and common to staff UI/API/import/admin; these are future ORT-102/104/200 controls, not working services in this packet.

## E05 — Responses, corrections, appeals and emergencies

Before sensitive publication, offer a reasonable response opportunity where appropriate, normally five business days. Record who was contacted through which verified professional channel, date, scope and deadline; record the reason and authority for any urgent exception. Silence never confirms the claim. This draft does not authorize outreach or establish legal deadlines.

A representative verifies attribution through an appropriate public business/domain/account challenge without default government-ID collection. Verification grants no profile ownership, editorial veto or access to other submissions. Moderate and attribute responses beside affected records; assess their accuracy independently. Browsing, responses and corrections require no payment; do not sell suppression or approval.

Correction cases record private contact separately from public response, disputed fields, supporting evidence, owner, acknowledgement, legal/service deadlines, decisions and appeal. Service proposals: acknowledge within two business days; routine decision target ten business days with reasoned updates. Applicable legal deadlines prevail. Actual service hours and emergency contacts require named commitments before operation.

Credible challenge → reopen review and show a safe notice. Doubt about substantiation, privacy or safe publication → designated editor/privacy responder restricts promptly, without awaiting routine approval. A mere request to suppress substantiated lawful reporting is not itself proof of error. Resolve with evidence and record the reasoning.

A correction creates a reviewed superseding revision with affected fields, reason and time. A withdrawal creates a safe tombstone. Current restrictions override all historical versions; no restricted body, excerpt or identifier may be recovered through lists, maps, timelines, profiles, search, APIs, previews/object URLs, caches, shared snapshots, downloads, queued alerts, exported derivatives or restored backups. Revoke derivatives/downloads and recheck in-flight jobs. Already delivered email/downloads cannot be recalled; issue permitted corrective notices without repeating restricted content.

Appeal goes to a different unconflicted reviewer who did not make the original decision. Keep a reasoned private record and only a lawful public summary. If no independent appeal owner is available, flag that staffing failure and pause affected publication. Suspected malware, leaked/private identifiers, threats, minor-related material, forged documents, unsupported allegations or uncertain rights route to the designated legal/privacy/security lead; no unassigned emergency route is presented as live.

## E06 — Retention, capacity and accountability

Use only approved private storage for originals/contacts; minimize logs and separate public derivatives. Apply ORT-011-approved/source-specific retention, expiry, holds and deletion across every derivative and recovery copy. The [DESIGN defaults](../../DESIGN.md#76-retention-and-deletion) are proposals. Preserve only lawful minimal tombstone/audit data; a checksum/history archive is no erasure loophole.

ORT-015 must measure candidate preparation and independent/senior review separately, duplicates, exclusions, lost sources, date/identity ambiguity and rejection reasons. No claim that the assumed 10–15 accepted records/editor/day has been measured. Pause new imports if normal review exceeds ten business days or urgent cases have no owner; resume only with demonstrated coverage. Publish cohort/method, gaps, funders/conflicts, corrections and limited denominators. Do not infer market activity from how heavily Ortida monitored a subject.

## E07 — Approval, staffing and tabletop record

| Role / duty | Assigned person | Availability / commitment / contact evidence |
| --- | --- | --- |
| Managing editor / taxonomy and publication policy | Unassigned | Pending |
| Researcher / draft preparation | Unassigned | Pending |
| Independent reviewer / separate approval | Unassigned | Pending |
| Additional senior editor / financial, ownership and escalated review | Unassigned | Pending |
| Independent appeal reviewer | Unassigned | Pending |
| Privacy/legal and emergency restriction lead | Unassigned | Pending |
| Security/operations escalation | Unassigned | Pending |

Use the ten [synthetic cases](editorial-cases.json) in a moderated tabletop. Each human independently writes disposition, allowed wording, unknowns, needed evidence/approvals and corrective action before discussion. Compare against this draft's expected decisions, record disagreements and observed time; revise policy if justified, then retest affected cases. Log participants by approved private reference, date, outcomes, unresolved issues and decision evidence in `human_result`. Expected answers were desk-reviewed by Codex against PLAN/DESIGN only; no human agreement, capacity or safety result is claimed.

Managing editor signs a versioned handbook approval only after conflicts, staffing, response/appeal coverage and all ten cases are addressed. Counsel/privacy lead reconciles legal decisions and notice/deadline/retention rules. Record approval references and training/re-review impact. ORT-013 remains incomplete until these real approvals and staffing commitments exist.
