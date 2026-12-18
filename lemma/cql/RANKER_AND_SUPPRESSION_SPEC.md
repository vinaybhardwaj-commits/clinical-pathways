# Lemma v0.4.1: ranker and suppression specification

19 Dec 2026. Status: draft for engineering and clinical review. v0.4.2 fixes the second refute (section 11b); v0.4.1 fixes the v0.4.0 refute (section 11). v0.4.0 adds the first acute-care batch and V's rulings 1-13 (tier table, section 3 red-flag cap, section 4 subsumptions, section 5 acute-visit exemption, section 11). v0.3.1 changes: 1j moved to T1 and governance-linked rules exempt from auto-demotion (V rulings 18 Dec); medicine semantics and adapter contract in section 10.

## 1. Split of responsibility

| Layer | Decides | Output |
| --- | --- | --- |
| CQL (`LemmaRules-v0.4.1.cql`) | Does the rule fire? Does the record cover it? Do deterministic record guards suppress it? | `Fires`, `Covered By Record`, and for C-rules `Suppressed` and `Eligible` |
| Spoken check (Jev) | Did the doctor act or give a reason aloud? | crossed off at 0.9 or more on one check, or 0.7 or more on two checks in a row (unchanged from v0.2.0) |
| Ranker (display layer) | Which open nudges to show, in what order, and how many | ordered list for the screen |
| State store | Snooze, override, 30-day repeat, telemetry | per patient and rule state |

An open nudge is one where `Fires` is true (for C-rules and the acute rules RA1-RA37: `Eligible` is true), `Covered By Record` is false, the spoken check has not crossed it off, and no active snooze applies.

## 2. Priority tiers

| Tier | Meaning | Rules |
| --- | --- | --- |
| T0 | Hard safety stop: contraindicated drug, dangerous combination, teratogen, unsafe renal use | 1a, 1b, 1g, C1, C3, C4, A25, A37 |
| T1 | Near-term harm: crisis values, critical labs, high-risk drugs, missed red flags, missing safety labs, antibiotic for viral illness | 1c, 1d, 1e, 1f, 1i, 1j (now also sinusitis A7 and diarrhoea A18), 5a, 5d, 5e, 5f, 5g, 5h, C2, C5, C7, C15, A1, A2, A3, A4, A8, A9 (with A12), A16, A17, A21, A30, A31b |
| T2 | Outcome-changing chronic care gap | 3c, 3d, 3h, 5b, C8, C9, C10, C11, C12, C13, C14, C16, A24, A34 |
| T3 | Screening, monitoring and hygiene | 2a, 2b, 3a, 3b, 3e, 3f, 3g, 5c, 6a, 6b, A6 (steroid arm), A31a |

Notes:
- 1j is T1 (V ruling 18 Dec 2026): it is governance zero-tolerance item Z4.
- M1 is a pipeline feed and has no tier.
- Acute-care rules (v0.4.0): A2 is T1 (V ruling 5); A4 is T1 because T0 is for drugs (V ruling 6); A25 and A37 are T0 (unsafe drug, teratogen); A31 splits into A31a (loading dose when the level is above 30 ng/mL, T3) and A31b (any vitamin D with a level above 100 ng/mL, T1); A6 is the steroid arm only, T3 (V ruling 13). Rule ids in CQL: `RA1`, `RA2`, ... `RA37`; A7 and A18 are arms of `R1j`; A12 is merged into A9.
- Within a tier, sort by: Even-cited rule before other sources; then larger distance beyond the threshold; then oldest unresolved date.

## 3. Display budget per consult

| Rule | Limit |
| --- | --- |
| Total items on screen | 3 (unchanged from v0.2.0) |
| T0 | shown first; at most 2 on screen; if more than 2 T0 are open, show 2 and a count "+N safety" |
| T1 | fills the remaining slots after T0 |
| T2 | at most 1 per consult |
| T3 | at most 1 per consult, and only if no T2 is shown |
| Time | 60-second limit unchanged |
| Repeat | 30-day repeat rule unchanged; T0 exempt, as Priority 1 is in v0.2.0 |
| Red-flag-not-asked nudges | At most one per consult, highest risk first (V ruling 2). The class is A1, A9, A17, A21, A30. Proposed risk order, for V to confirm: A1 (dengue warning signs), A9 (cauda equina), A21 (headache), A30 (pregnancy danger signs), A17 (dyspepsia alarm signs). The others in the class are dropped for this consult: each is triggered by today's diagnosis, so it does not come back at the next consult. A4, A8 and A16 are not in this class: they advise an action and are scored as ordinary T1 |

Example: 1 T0 + 1 T1 + 1 T2 fills the screen. A T3 never displaces a T0, T1 or T2.

## 4. Axis subsumption matrix

If the rule in the left column is open, suppress the rules in the right column for this consult.

| Axis | Higher rule (kept) | Lower rules (suppressed) | Source of rule |
| --- | --- | --- | --- |
| Blood pressure | 5a | 5b, 5c | already in CQL (5b has `not "R5a Fires"`) |
| Blood pressure | 5b | 5c | ranker |
| Diabetes control | 3h | 3c, 3b | 3c already in display layer |
| Diabetes control | 3c | 3b, 3d | ranker |
| Diabetes control | C1 | 3c, 3h, C2, C9 | ranker |
| Diabetes drugs | C2 | C9 | ranker |
| Kidney | 5f | 3e, C16, C5, 1d | ranker |
| Kidney | C16 | 3e | ranker |
| Kidney safety labs | C5 | 1d | ranker |
| Kidney safety labs | 1e | 1d | ranker |
| Potassium | C7 | 1e, C5 | ranker |
| Critical labs | 5h | any rule on the same lab | 5h already excludes rule-owned labs |
| Lipids | 5g | 3f, C12, C13 | ranker |
| Lipids | C12 | 3f, C13 | ranker |
| Lipids | C13 | 3f | ranker |
| Cardiovascular secondary prevention | C14 | C12, 3f | ranker |
| Heart failure | C11 | C10 (same RAS axis) | ranker |
| RAS combination | C4 | C10, C11, 1f is separate | ranker |
| Anticoagulation | C3 | C8 | ranker |
| Hypoglycaemia | 5d | 3c, 3h, C9 | ranker: do not nudge intensification while 5d is open |
| Surgery | 2a | 2b stays; 2b is counselling | none |
| Dengue | A3 | A1 | v0.4.0: Even's warning-sign list is its hospitalisation list, so one question. A3 open suppresses A1 |
| Dyspepsia | C15 | A17 | v0.4.0: also coded in `RA17 Suppressed` (`RC15 Fires`); C15 covered still leaves A17 suppressed |
| Severe anaemia | 5e | A33 | v0.4.0: A33 (iron deficiency anaemia, GI source) is not built; the subsumption is recorded for when it is |
| Drugs in dengue | A2 | 1c | v0.4.0: A2 subsumes 1c on the same drug |
| Pregnancy | 1b | A37 | v0.4.0: on a known pregnancy 1b is kept and A37 is suppressed (isotretinoin and acitretin are in the 1b fallback list) |
| Nitrofurantoin | A25 | 1b CKD | v0.4.0: when both fire on nitrofurantoin, show A25 only (even-ddi's list is not visible to Lemma, so confirm when it is) |

## 5. Visit-intent and specialist gating (ranker)

Apply only to T2 and T3. Never gate T0. Gate T1 only for 1d, C5 and C15, and only when the visit is an acute unrelated visit; show them at the next routine visit.

| Context | Detect by | Effect |
| --- | --- | --- |
| Acute visit (fever, injury, infection) | `acute-visit` encounter or diagnosis codes (Pulse to supply) | suppress T2 and T3 for this visit, except the exempt rules below |
| ENT, dermatology, wound check, post-op review | `ConsultSpecialty` or encounter service type | suppress T2 and T3 for this visit |
| Teleconsult | `ConsultType` | BP rules off (v0.2.0 G6); T2 allowed |
| Seen by cardiology in last 12 months (V ruling 18 Dec 2026; also coded in the CQL `Suppressed` of C8, C11, C12, C14) | `Seen By Cardiology 12m` | suppress C8, C11, C14, C12 |
| Seen by nephrology in last 12 months | `Seen By Nephrology 12m` | suppress 5f, C16 |
| Under endocrinology or internal medicine | `Under Endocrinology`, `Under Internal Medicine` | suppress 3c, 3d, 3h, C9 |
| Under gastroenterology | referral or encounter | suppress C15 |

**Acute-visit exemption (V ruling 1, v0.4.0).** A rule whose trigger is today's acute diagnosis is exempt from the "acute visit suppresses T2 and T3" gate, and from the ENT and dermatology gate. Exempt: A1, A3, A4, A6, A8, A9, A16, A17, A21, A24, and the 1j arms for sinusitis and diarrhoea. A rule triggered by a drug in the draft, a lab or a pregnancy (A2, A25, A31a, A31b, A34, A37, A30) is not tied to the acute diagnosis and keeps the existing gate where it is T2 or T3 (A34, A31a); the T0 and T1 ones are never gated. The ranker needs one flag per rule, `triggerIsTodaysDx`.

Gating uses "Seen By <specialty> 12m" (an encounter of that service type in the last 12 months, today's consult included). A referral written today is coverage (`Covered By Record`), not suppression, so the ranker must not turn it back into suppression (v0.3.1, refute D11).

## 6. Suppression inside CQL (record guards)

| Guard | Definition | Used by |
| --- | --- | --- |
| Futility or relaxed goals | `Futility Or Relaxed Goals`: palliative, hospice, frailty, poor health, or 3c unchanged-treatment reason. Source EVEN:1551:image_lines[14] | C8, C9, C10, C11, C12, C13, C15 |
| Settling window | `Recently Changed Within(meds, window)`: 14 days (RAS), 30 days (HF), 90 days (diabetes, lipid) | C9, C10, C11, C12, C13 |
| Prior intolerance | `ACEi Intolerance`, `ARB Intolerance`, `RAS Blocker Contraindicated`, `Statin Intolerance Or Contraindication` (CPK > 5x ULN EVEN:1553:protocol_lines[38]; pregnancy and breastfeeding EVEN:1553:protocol_lines[40]), `Anticoagulation Bleed Risk Active` | C8, C9, C10, C11, C12, C13, C14 |
| Therapeutic equivalent | `On ARNI`, `On RAS Blocker Or ARNI`, `On Statin Or Equivalent` (ezetimibe or PCSK9i; NICE:1098:recommendation:prose-v3-c007-u23) | C10, C11, C12, C13, C14 |
| Improving trajectory | `LDL Improving` (drop of 30% or more within 365 days). `HbA1c Improving` (drop of 1.0% or more within 180 days) is defined but no longer suppresses C9 (V ruling 18 Dec 2026: SGLT2 is for kidney and heart protection) | C13 |
| Noise band | `Within Noise Band BP` (5 mmHg systolic, 3 mmHg diastolic) | ranker applies to 5b |
| Age | C13 suppressed at age 80 or more | C13 |
| Acute rules (v0.4.0) | `Futility Or Relaxed Goals` suppresses A1, A3, A8, A9, A17, A21, A24, A34, A6. A21 is also suppressed by a migraine diagnosis at an earlier visit in 12 months. A17 is suppressed by `RC15 Fires` and by a gastroenterology visit in 12 months. A34 is suppressed by possible or planned pregnancy and by thyroid cancer or ablation. A37 is suppressed by sterilisation or hysterectomy. A6 is suppressed by asthma or COPD. A2, A4, A16, A25 and A31 have no suppression | RA rules |

All thresholds marked shadow-tunable are parameters with proposed defaults. They are not guideline values. The age 80 cut-off for C13 is a proposal for clinical sign-off.

T0 rules (C1, C3, C4) have `Suppressed` = false. A clinician can acknowledge them with a reason, but the ranker shows them again at the next consult until the record covers them.

## 7. Clinician snooze and override

Store each response as a FHIR `DetectedIssue` with `code` = the rule id and one `mitigation`. This is the same pattern that 1a uses.

| Reason code | Meaning | TTL | Applies to |
| --- | --- | --- | --- |
| `clinical-exception` | Doctor gives a clinical reason | 12 months | T1, T2, T3 |
| `patient-declined` | Patient declined | 6 months | T2, T3 |
| `already-managed-elsewhere` | Specialist manages it | 6 months | T2, T3 |
| `next-visit` | Will address next visit | 30 days or 1 visit, whichever comes first | T1, T2, T3 |
| `not-this-visit` | Not applicable to this visit | end of today | T1, T2, T3 |
| `acknowledged` | Seen, reason recorded | until the next consult; never mutes | T0 |
| `not-applicable-record-error` | Record is wrong | 30 days, and send to data fix queue | all |

Rules:
- A snooze ends early if the triggering value gets worse across a tier boundary (for example BP reaches 180/120, eGFR falls below 30).
- T0 cannot be muted. `acknowledged` needs a non-empty reason (governance Z1).

## 8. Telemetry loop

Inputs: `cdmss_nudge_events` (shown, opened, acted, overridden, reason) and `NudgeReplay` (re-runs rules on past consults).

| Phase | Duration | Behaviour |
| --- | --- | --- |
| Shadow | at least 4 weeks | run all rules, show none of the new C-rules; log what would have shown |
| Limited display | 4 weeks | show T0 and T1 C-rules; T2 C-rules stay in shadow |
| Full | after review | all tiers under the budget in section 3 |

Per rule, compute over a rolling 30 days with at least 30 displays:

| Trigger | Action |
| --- | --- |
| Override rate > 70% | demote one tier; if still > 70% after 30 more days, quarantine |
| Action rate < 10% | demote one tier |
| Override reason is mostly `not-applicable-record-error` | send to data fix queue, do not demote |
| T0 rule meets a trigger | do not demote; send to clinical review |
| Governance-linked rule (1a, 1b, 1i, 1j, 2a, 2b, 3h, and any rule citing an EVEN:1591 governance unit) meets a trigger | do not demote; send to clinical review (V ruling 18 Dec 2026: overriding a governance rule is what the governance metric measures) |

Quarantine means the rule runs in shadow only. Re-enable only after a clinical review of the override reasons.

## 9. Open points

- Pulse must supply the todo value sets in `valuesets/pharmacy_and_pulse_todo.json`.
- v0.3.2 compiled with 0 errors and 2 warnings (identifier hiding), passed 74/74 synthetic-patient tests (cql-execution 3.x), and passed an independent Opus refute (PASS-WITH-FIXES; all 13 defects fixed and re-probed; probes kept as test-harness/probes_refute_v031.js). v0.4.0 compiles with 0 errors and 3 warnings (identifier hiding) and passes 191/191 tests (the 74 above plus 117 for the acute batch); v0.4.0 failed an independent Opus refute (D1-D6, flags F1-F7; probes kept as test-harness/probes_refute_v040.js).
- v0.4.0 acute rules use ICD-10-CM and LOINC codes that were written from the code sets, not read from Pulse (INFERRED); no SNOMED members were added to the new diagnosis sets. Order, referral and admission codes are Pulse-owned stubs (`pharmacy_and_pulse_todo.json`).
- v0.2.0 uses `"Sex"` in 3g but does not define it. v0.3.0 defines `"Sex"` as `Patient.gender`.
- C8 estimates CHA2DS2-VASc from coded factors when no score is recorded. v0.3.1 scores prior stroke or TIA as 2 (value set stroke-tia) and other vascular disease as 1.
- C15 uses current age > 55 (V ruling 7, v0.4.0; was 50), because age at onset is not recorded.
- Open from REFUTE.md, not ruled: Q5 (a single TSH above 10 does not fire A34), Q10 (nitrofurantoin near term: A25 treats a pregnancy diagnosis with no period date as first trimester), Q11 (vitamin D 12-30 ng/mL band: not built), Q18 (menopause proxy for A33: A33 not built).

## 10. Medicine semantics and FHIR adapter contract (v0.3.1)

Pulse check, 18 Dec 2026 (issued GP prescriptions Sep to Dec): a prescription does not carry the full regimen. Chronic drugs are re-listed mainly at chronic-care visits; a visit for another complaint lists only that visit's drugs. There is no per-medicine status, start date or stop date, `current_medication` and `medicine_reconciliation` are empty, and drafts are separate rows, mostly empty.

The adapter that turns Pulse data into FHIR for this library must therefore:

| Item | Rule |
| --- | --- |
| Current medicine | MedicationRequest `status = active` while authoredOn + parsed duration + 30 days grace covers the consult. Blank or "continue" duration counts as 90 days. Otherwise `completed`. |
| Draft | The live prescription editor's lines, `status = draft`, authoredOn in the consult. |
| Stop | Only an explicit stop written in this consult, as `status = stopped`, authoredOn in the consult. A drug missing from a prescription is never a stop. |
| Dose | dosageInstruction[0].doseAndRate[0].doseQuantity, parsed from `strength` and `dosage`. |

CQL consequences:
- "After Today" (the regimen after this consult) = current, minus drugs stopped today, plus the draft.
- "Regimen Changed" = a draft drug that is new or has a new dose, or a stop today. Absence from the draft is not a change.
- "Changed Within" and the settling windows count only real changes, not refills. "Is Change": an explicit stop; or a different dose or daily frequency from the previous prescription of the same drug (an unknown dose or frequency is not a change); or no earlier prescription of the drug in 365 days, but only when Even's record holds any prescription at least 180 days older (a patient new to Even has no visible history, so their first prescription is not a "start").
- The adapter must normalise Pulse frequency ("1-0-1", "BD", "TDS") into timing.repeat, and parse dose into a quantity. v0.4.2: the adapter should send `frequency`, `period` and `periodUnit`; a frequency with no period and no periodUnit means per day, and a period with no unit is read as days. Unparsed values stay null. v0.4.1: "Freq" is daily-equivalent, that is frequency divided by the period in days (h, d, wk, mo), so once daily and once weekly differ and once daily equals seven per week. A period unit that is present but unknown (not h, d, wk, mo) gives null, which is not evidence of a change. Units on observations must be valid UCUM: platelets in 10*3/uL, 10*9/L (x1000), 10*5/uL, /uL, /mm3 or 10*3/mm3 (other units fail closed); 25-OH vitamin D in ng/mL or nmol/L (divided by 2.496; other units fail closed); hCG in m[IU]/mL or [IU]/L (the two are equal), where the numeric cut-off of 5 applies; any other hCG unit, or no unit, must carry an interpretation (N or NEG for negative; POS, A, AA, H or DET for positive), or a positive result as valueCodeableConcept (POS, positive, DET, detected). Condition.verificationStatus refuted or entered-in-error is ignored by every condition read. An hCG value carrying a comparator ("<5", ">1000") must also carry an interpretation: this FHIRHelpers version reads a comparator quantity as no value (third refute, flag H1).
- An ACE inhibitor or ARB "start" for C5 is a prescription with no earlier prescription of the same drug in 365 days, in a record at least 180 days deep.
- CHA2DS2-VASc fallback counts stroke or TIA and vascular disease ever recorded, whatever the Condition status.
- Covered-by-record checks for C1 and C4 need an explicit stop; for RC2 the drug leaving the draft turns Fires false.
- "Under nephrology" and "under cardiology" split into "seen in the last 12 months" (suppression) and "referred today" (coverage), so a referral today is reported as covered.

## 11. Clinical rulings applied in v0.3.2 (V, 18 Dec 2026)

- Q1: a cardiology visit in the last 12 months suppresses C8, C11, C12 and C14 (coded in each rule's `Suppressed`; a referral today is still coverage).
- Q2: after MI, C14 checks a beta blocker only when heart function is reduced (HFrEF).
- Q3: an improving HbA1c does not suppress C9.

## 11a. v0.4.1 fixes after the v0.4.0 refute (19 Dec 2026)

v0.4.1 compiles with 0 errors and 5 warnings (identifier hiding) and passes 223/223 tests plus the 18 v0.3.1 and 21 v0.4.0 refuter probes. Not refuted yet.

- D1: only a negative pregnancy test covers A37 (interpretation N or NEG, or a value under 5 IU/L, and never with a positive, abnormal or high interpretation). A positive hCG in 90 days makes "Possible Pregnancy" true, so 1b fires and the "1b over A37" row of section 4 applies. A qualitative result must carry an interpretation: a bare value under 5 reads as negative.
- D2: "Possible Pregnancy" uses the most recent period date only (36 to 90 days, women 15-49).
- D3: A31a and A31b convert vitamin D by unit; LOINC 14635-7 is out of the value set.
- D4: open-wound and non-bite codes are out of the rabies set. D5: platelets scale by UCUM unit. D6: IgG-inclusive dengue antibody codes are replaced by IgM codes.
- F1 (ruled): A2 fires on a dengue diagnosis recorded today or in the last 10 days ("Dengue For A2"); A1 and A3 keep "dengue today" (diagnosis today, or a positive test in 14 days). F2: subsequent-encounter and sequela bite codes removed. F3: J20.0-J20.2 removed from viral-urti. F4: R50.83 removed from fever-dx. F5: the Lemma fallback lists use their own URLs (`lemma-unsafe-pregnancy-fallback`, `lemma-avoid-under-18-fallback`) and 1b unions them with even-ddi's lists. F6: section 3 wording corrected (capped red-flag nudges are dropped).
- F7 (A4 at 29-90 days counts only an admission or an ER referral as record coverage) is unchanged and left to the Orchestrator.

## 12. Clinical rulings applied in v0.4.0 (V, 18 Dec 2026)

1. Rules triggered by today's acute diagnosis are exempt from the acute-visit gate (section 5).
2. "Red flag not asked" nudges: at most one per consult, highest risk first (section 3).
3. Dengue liver threshold: AST or ALT above 500 (A3).
4. Dengue platelets: below 50,000 only, no "progressive fall" arm (A3).
5. Dengue NSAID (A2): aspirin at 150 mg or less does not count; T1.
6. Febrile infant (A4): 28 days or less -> admission advised; 29-90 days -> same-day in-person assessment advised.
7. Dyspepsia age cut-off 55, in A17 and in C15 (C15 was above 50).
8. Urine culture (A24): complicated UTI, men, pregnancy or recurrence only.
9. CRB65 (A8): age 65 or more counts as one point.
10. Vitamin D (A31): the weekly 60,000 IU nudge fires when the latest 25(OH)D within 6 months is above 30 ng/mL; any vitamin D with a latest level above 100 is T1.
11. Isotretinoin and acitretin (A37): a pregnancy test within 7 days is required; a spoken contraception discussion does not cover it.
12. Pregnancy danger signs (A30): GP consults only.
13. Oral steroid for acute cough (A6 steroid arm): built, T3.

## 11b. v0.4.2 fixes after the second refute (19 Dec 2026)

Orchestrator rulings applied.
- N1: "Freq" with no period and no periodUnit reads the frequency as per day (null only for a unit that is present but unknown).
- N3: the hCG arm of "Possible Pregnancy" uses only the latest final hCG in 90 days, only if positive, and is off when "LMP Days" is less than the age in days of that test (a period since). G3: the arm applies only to females aged 10 to 55, and a positive valueCodeableConcept (POS, positive, DET, detected) with no interpretation counts as positive.
- N5: the numeric hCG cut-off (5) applies only to m[IU]/mL or [IU]/L; any other unit needs an interpretation (N or NEG negative; POS, A, AA, H, DET positive).
- G1: "Diagnosed Today", "Dengue Dx Last 10d" and every condition read ignore verificationStatus refuted or entered-in-error. G2: platelets also accept 10*9/L (x1000). G4: LOINC 19080-1 and 2118-8 display labels swapped back to match LOINC. G5: value-set version fields are 0.4.2.

