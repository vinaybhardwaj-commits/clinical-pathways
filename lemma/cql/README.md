# Lemma rulebook in CQL (v0.3.2)

`LemmaRules-v0.3.2.cql` is Lemma's deterministic rulebook: the v0.2.0 rules (1a-1j, 2a-2b, 3a-3h, 5a-5h, M1) plus the knowledge-graph-backed rules C1-C5 and C7-C16, each with `Fires`, `Suppressed`, `Eligible` and `Covered By Record`. `RANKER_AND_SUPPRESSION_SPEC.md` covers tiers, display budget, subsumption, snooze and telemetry, and (section 10) the medicine semantics and the FHIR adapter contract.

## Keep the plain-language rulebook in step (standing rule, 18 Dec 2026)

Every change to `lemma/cql` ships with the matching edit to the Claude Docs page "Lemma: rulebook" (https://claude.ai/artifact/6UpF6KmJz27SUhircXjHTE) in the same piece of work: the rule tables, the tier table, the medicine-reading notes and a changelog row. The CQL is the source of truth; the doc is its plain-language mirror. A change is not done until both match.

## Build and test

- Compile: CQL-to-ELM translator 4.7.0, e.g. `docker run -p 127.0.0.1:18733:8080 cqframework/cql-translation-service` then
  `curl -X POST 'localhost:18733/cql/translator?annotations=true&locators=true&result-types=true&signatures=Overloads' -H 'Content-Type: application/cql' -H 'Accept: application/elm+json' --data-binary @LemmaRules-v0.3.2.cql > LemmaRules-v0.3.2.elm.json`.
  Result on 18 Dec 2026: 0 errors, 2 warnings (identifier hiding), 260 definitions.
- Test: `cd test-harness && npm install && node run_tests.js` (74 synthetic FHIR R4 patients, cql-execution 3.x): 74/74 pass. `node probes_refute_v031.js` re-runs the 18 refuter probes.
- Value sets: `valuesets/*.json` (69 FHIR R4 ValueSets; `pharmacy_and_pulse_todo.json` lists the 36 Pulse and pharmacy still owe). Built by `export_valuesets.py` from the clinical_pathways terminology.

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
