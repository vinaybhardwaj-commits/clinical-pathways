# Lemma rulebook in CQL (v0.5.0)

`LemmaRules-v0.5.0.cql` is Lemma's deterministic rulebook: the v0.2.0 rules (1a-1j, 2a-2b, 3a-3h, 5a-5h, M1), the knowledge-graph-backed rules C1-C5 and C7-C16, the acute-care rules RA1-RA37 (v0.4.0) and the ADA 2027 Section 9 rules RD1-RD15 (v0.5.0), each with `Fires`, `Suppressed`, `Eligible` and `Covered By Record`. `RANKER_AND_SUPPRESSION_SPEC.md` covers tiers, display budget, subsumption, snooze and telemetry, and (section 10) the medicine semantics and the FHIR adapter contract.

## Keep the plain-language rulebook in step (standing rule, 18 Dec 2026)

Every change to `lemma/cql` ships with the matching edit to the Claude Docs page "Lemma: rulebook" (https://claude.ai/artifact/6UpF6KmJz27SUhircXjHTE) in the same piece of work: the rule tables, the tier table, the medicine-reading notes and a changelog row. The CQL is the source of truth; the doc is its plain-language mirror. A change is not done until both match.

## Build and test

- Compile: CQL-to-ELM translator 4.7.0, e.g. `docker run -p 127.0.0.1:18733:8080 cqframework/cql-translation-service` then
  `curl -X POST 'localhost:18733/cql/translator?annotations=true&locators=true&result-types=true&signatures=Overloads' -H 'Content-Type: application/cql' -H 'Accept: application/elm+json' --data-binary @LemmaRules-v0.5.0.cql > LemmaRules-v0.5.0.elm.json`.
  Result on 19 Dec 2026 (v0.5.0): 0 errors, 5 warnings (identifier hiding), 480 definitions.
- Test: `cd test-harness && npm install && node run_tests.js` (388 synthetic FHIR R4 patients, cql-execution 3.x): 388/388 pass (74 from v0.3.2, 117 for v0.4.0, 32 for the v0.4.1 fixes, 41 for v0.4.2, 124 for v0.5.0). `node probes_refute_v031.js` re-runs the 18 v0.3.1 refuter probes; `node probes_refute_v040.js` (21/21), `node probes_refute_v041.js` (24/24) and `node probes_refute_v042.js` (38/39: V3a, a comparator hCG with no interpretation, fails the same way on v0.4.2) re-run the later refuter probes.
- Value sets: `valuesets/*.json` (114 FHIR R4 ValueSets; v0.5.0 added eight class sets built by `build_valuesets_v050.py`; v0.4.1 renamed the two fallback sets to `lemma-unsafe-pregnancy-fallback` and `lemma-avoid-under-18-fallback`; `pharmacy_and_pulse_todo.json` lists the 42 Pulse and pharmacy still owe). The v0.3.0 sets were built by `export_valuesets.py` from the clinical_pathways terminology; the 37 new v0.4.0 sets are built by `build_valuesets_v040.py` (RxNorm codes read from `kg.concepts`; ICD-10-CM and some LOINC codes written from the code sets and INFERRED for Pulse).

## v0.3.1 changes (18 Dec 2026)

Review findings F1-F7 and refuter defects D1-D13 fixed:
- A change is an explicit stop, or a new dose or daily frequency versus the previous prescription, or a drug with no prescription in 365 days in a record at least 180 days deep. Refills and unknown doses are not changes (F1, D3-D7).
- Pulse prescriptions are not full regimens and have no stop markers, so absence from a draft is never a stop. The regimen after today = current minus stopped today plus draft (F2, D1, D2, D12).
- Covered checks are reachable: a referral today is coverage, a past specialist visit is suppression (F3, D8, D11, D13).
- Adapter stubs MaxDays, IndicationOK and RequiredInvestigationPresent return null, so 1i and 2a cannot fire on them (F4).
- CHA2DS2-VASc fallback: stroke or TIA ever = 2, other vascular disease ever = 1; new value set `stroke-tia` (F5, D9, D10).
- 3g reads BP from the BP panel (F6); 1i repeat pattern limited to 6 months (F7).
- Ranker: 1j moved to T1; governance-linked rules are never auto-demoted (V rulings 18 Dec 2026).

## v0.3.2 changes (18 Dec 2026): V's clinical rulings

- Q1: a cardiology visit in the last 12 months suppresses C8, C11, C12 and C14.
- Q2: after MI, the beta-blocker check applies only with reduced heart function (HFrEF).
- Q3: an improving HbA1c no longer suppresses the SGLT2 nudge (C9).

## v0.5.0 changes (19 Dec 2026): ADA Standards of Care 2027 Section 9

V's rulings 1-10 and the vetted candidates (see `RANKER_AND_SUPPRESSION_SPEC.md` sections 11c and 13). Audit, candidates and refute notes: AUDIT.md, CANDIDATES.md and REFUTE-ada.md (outside the repo).
- New rules, each with `Fires`, `Suppressed`, `Eligible`, `Covered By Record` and a Jev spoken question: D1 (RD1, T2), D2 (RD2, T1), D3a/D3b (T1/T2), D4 (T1), D5 (T2), D6 (T2, shadow), D8 (T2), D9 (T3, shadow), D10a/D10b (T3/T1), D11 (extra line on 5d), D12 (T3), D15 (T2).
- 5d is covered only by a stop or a lower dose of a hypo-risk drug (`Dose Falls`, `Dose Lowered Today`); `R5d Open` added.
- C9 uses `Confirmed CKD For C9` (N18, or two eGFR under 60 at least 90 days apart in 24 months, or UACR 20 or more). A GLP-1 RA does not stop C9.
- `Planned Pregnancy Stated` reads the answer value (also changes 1g, the statin guard and A34's suppression).
- New value sets: sulfonylurea, glibenclamide, glp1ra (with tirzepatide), dpp4i (with teneligliptin and evogliptin by SNOMED), dpp4i-hf-risk, pioglitazone, insulin, glucagon (RxNorm 4832, INFERRED). Remogliflozin and voglibose are listed in `india_snomed_additions.json` with no code yet.

## v0.4.2 changes (19 Dec 2026): fixes after the second refute

- N1: `Freq` with no period and no periodUnit is per day; null only for a unit that is present but unknown. The adapter should send frequency, period and periodUnit.
- N3, G3: the hCG arm of `Possible Pregnancy` uses only the latest final hCG in 90 days, only if positive, only for females 10 to 55, and is off when the latest period (`LMP Days`) is more recent than that test. A positive valueCodeableConcept (POS, positive, DET, detected) counts as positive.
- N5: the numeric hCG cut-off (5) applies only to m[IU]/mL and [IU]/L; any other unit needs an interpretation.
- G1: every Condition read ignores verificationStatus refuted and entered-in-error (`Not Refuted`). G2: platelets accept 10*9/L (x1000). G4: pregnancy-test labels for 19080-1 and 2118-8 corrected. G5: value-set version 0.4.2.

## v0.4.1 changes (19 Dec 2026): fixes after the v0.4.0 refute

- D1 (A37): only a negative pregnancy test (interpretation N or NEG, or a value under 5 IU/L) covers A37. A positive hCG in the last 90 days makes `Possible Pregnancy` true, so 1b fires.
- D2: `Possible Pregnancy` reads only the most recent period date (`LMP Days`), not any record.
- D3 (A31): vitamin D is converted by unit in CQL: ng/mL as is, nmol/L divided by 2.496, any other unit fails closed. LOINC 14635-7 removed from `vitamin-d-25oh`.
- D4 (A16): `animal-bite` loses T14.1, W54.1 and W55.89XA.
- D5 (A3): platelets are scaled by UCUM unit (10*3/uL, 10*5/uL, /uL, /mm3, 10*3/mm3), never by the size of the number; any other unit fails closed. The adapter must send a valid UCUM unit.
- D6 (A1-A3): `dengue-test` loses the IgG-inclusive codes 111338-0 and 104595-4 and gains IgM codes 25338-5, 29663-2, 23968-1, 23992-1, 110839-8, 95688-8 (checked against a public LOINC expansion; INFERRED for Pulse). NS1 codes kept.
- F1: A2 also fires on a dengue diagnosis recorded in the last 10 days (`Dengue For A2`); A1 and A3 keep `Dengue Today`.
- F2: subsequent-encounter and sequela bite codes removed from `animal-bite` (W54.0XXD). F3: J20.0, J20.1, J20.2 removed from `viral-urti`. F4: R50.83 removed from `fever-dx`.
- F5: the Lemma fallback lists have their own URLs and CQL unions them with even-ddi's lists, so a loader can never shadow even-ddi.
- Adapter contract: `Freq` is now daily-equivalent (frequency divided by the period in days; h, d, wk, mo). Daily and weekly dosing of the same drug now differ; an unknown period unit is not evidence of a change.

## v0.4.0 changes (18 Dec 2026): first acute-care batch

New rules (tiers and subsumption in `RANKER_AND_SUPPRESSION_SPEC.md`): RA1 dengue warning signs, RA2 NSAID or aspirin above 150 mg in dengue, RA3 dengue admission-range findings, RA4 febrile infant, RA8 CRB65, RA9 spine red flags (A9 merged with A12), RA16 animal bite, RA17 dyspepsia alarm signs, RA21 headache red flags, RA24 urine culture, RA25 nitrofurantoin, RA30 pregnancy danger signs, RA31a and RA31b vitamin D, RA6 oral steroid for cough, RA34 levothyroxine start, RA37 isotretinoin or acitretin. A7 (acute sinusitis) and A18 (acute diarrhoea) are new arms of 1j. Lemma fallback lists for 1b: `unsafe-pregnancy.json` (A28 drugs) and `avoid-under-18.json` (loperamide); even-ddi owns the production lists.

Changes to existing rules and sets:
- C15: the age red flag moved from over 50 to over 55 (V ruling 7).
- `viral-urti`: 66 bacterial SNOMED members removed (list below), so 1j no longer fires on a bacterial diagnosis.
- 1j: `R1j Fires` is now the OR of three arms (viral, sinusitis, diarrhoea); the viral arm is unchanged.

Removed from `viral-urti` (SNOMED code, term): the list is in the commit message and in `valuesets/viral-urti.json` history; the families are streptococcal, staphylococcal, pneumococcal, Haemophilus and Gram-negative infections, suppurative pharyngitis, tonsillitis and laryngitis, Vincent's, fusobacterial, diphtheria, tuberculosis, syphilis, gonorrhoea, chlamydial, mycoplasmal and meningococcal pharyngitis, actinomycosis, rhinoscleroma, yaws, and "bacterial" upper respiratory infection, tonsillitis, sinusitis and epiglottitis. Fungal, parasitic and furuncle members were left in (outside the brief).
