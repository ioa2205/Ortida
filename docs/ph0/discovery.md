# ORT-010 discovery protocol — draft v0.1

Prepared 2026-11-05. Dependencies ORT-000/001 are satisfied. Researcher, recruitment access and participants are unassigned. **Completed interviews: 0.** This protocol is ready for fieldwork review; it is not a demand study result. ORT-014 later tests a working synthetic prototype separately.

## Questions and decision rules

Establish the three strongest concrete jobs, current workarounds, contrary evidence, safe contribution willingness, and feasible cohort/category selection. Test the hypothesis that repeated endorsements are hard to reconstruct; do not assume demand, willingness to pay, or willingness to submit evidence. Findings are qualitative and purposive, with no market-wide statistical inference.

Recruit 12 distinct adults: three consumers, three journalists/researchers, three creators or brand representatives, and three potential editorial contributors. Count a participant once in a primary segment even if they hold multiple roles. Aim for four interviews in each UI language (`uz-Latn`, `ru`, `en`), at least six primarily mobile users, a mix of platforms and regions, and meaningful Uzbek Cyrillic query/content use. Report any recruitment shortfall explicitly. Segment/language/device quotas overlap; they do not require 36 people. Exclude minors and people with an unresolved participant-safety conflict; do not seek private messages or sensitive identifiers.

The 12-person language/mobile quotas also provide a recruiting starting point for ORT-014, whose comprehension and source-discovery thresholds require actual prototype sessions. Discovery participation alone never satisfies usability acceptance.

Before fieldwork, the researcher and privacy lead approve participant notice, lawful handling, retention, storage, compensation if any, and local contact. Explain voluntary participation, the right to skip/stop, how notes will be used, and whether recording is proposed. Request recording separately; use notes if declined. Do not promise a withdrawal mechanism/deadline the operator cannot deliver. Keep signed/recorded consent and contact details in approved private storage; use pseudonymous IDs and non-sensitive evidence references in summaries. No outreach is performed by this packet.

## Interview guide (35–45 minutes)

1. Context (5 min): ask which language/device they normally use and their primary research or contribution role. Avoid collecting unnecessary personal demographics.
2. Last real task (10 min): “Tell me about the last time you checked a creator's recommendation or a brand's promotions.” Ask trigger, steps, source types, elapsed time and what failed. Ask permission before viewing any participant-controlled screen; record no private account content.
3. Existing alternatives (5 min): what did they save, search, share, or pay for? What worked well enough that they would not switch? Ask for a concrete prior example rather than hypothetical enthusiasm.
4. Evidence meaning (5 min): what would distinguish an endorsement, disclosed partnership, fee agreement and payment? Record their words before introducing Ortida terminology. These responses are discovery evidence, not ORT-014 test scores.
5. Trust and correction (5 min): what would they need to verify a record, submit a source, or challenge an error? What would make participation unsafe or unfair? Ask creators/brands about attribution and response opportunity; contributors about time/conflicts.
6. Demand and boundaries (5 min): what would cause them to return? Ask about an optional future testing commitment and practical workflow fit; record acceptance, refusal and uncertainty. Do not equate a compliment or email signup with repeat use or funding.
7. Close (5 min): ask what the proposal misunderstands and who it excludes. Explain next steps and the approved contact/retention terms. Do not promise launch, comprehensive monitoring or editorial influence.

## Notes and synthesis

Use [discovery-results.json](discovery-results.json), initially empty. Each completed session needs `id`, primary `segment`, `language`, `primarily_mobile` (boolean), `consent_ref`, `notes_ref` and `completed_on` (ISO date). References identify private records without credentials/contact details. Record findings, disconfirming examples and optional follow-up intent in the private notes; publish only approved de-identified synthesis.

After 12 qualifying sessions:

- Code jobs by concrete trigger, desired outcome, current workaround, frequency recalled and observed cost. Rank the top three using the number of distinct participants with a concrete example, task severity and cross-segment support. Show denominators and disagreements; do not manufacture a numeric confidence score.
- Record demand signals separately: prior repeated task; costly workaround; actual source-submission willingness under stated constraints; agreement to a dated follow-up. Report counts of yes/no/unknown, no invented conversion benchmark. Distinguish stated intent from behavior.
- Write a decision memo with three jobs, contrary evidence, excluded audiences, recruitment limitations, proposed category/cohort changes and unresolved questions. A product lead reviews implications; PLAN assumptions change only with an explicit recorded reason.
- Preserve refusal/nonresponse totals without names where lawful. State whether existing professional contacts skewed the sample. Record the private synthesis reference in `synthesis_ref`; no fabricated rows to reach the quota.

## Transparent pilot selection proposal

After synthesis, score candidate consumer categories qualitatively against demonstrated user jobs, permitted source availability, ability to describe promotion without sensitive personal data, review capacity, platform/language/region diversity, and restricted-product exclusions determined by counsel. Record both selected and rejected categories with reasons. Select two categories only after ORT-010 and legal/editorial review; no category is chosen by this draft.

Build the proposed 30 adult accounts / 15 brands / up to 30 products through declared eligible public professional sources, using a logged selection rule within language/platform/region strata. Record eligibility, inclusion/exclusion reason, observation window and substitutions. Do not select on implied wrongdoing, apparent wealth, undisclosed private identity, or a graph's prominence. The 90-day window and 200-occurrence floor remain proposals subject to ORT-015/016. Publish the purposive selection method and gaps, not a claim to represent every Uzbek creator or the market.

ORT-010 is complete only after the actual interviews, reviewed synthesis, top-three jobs, contrary evidence, demand signals and selection decision are recorded. This protocol alone does not satisfy those criteria.
