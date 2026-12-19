#!/usr/bin/env node
/**
 * Real cql-execution + cql-exec-fhir unit tests for LemmaRules-v0.5.0.elm.json
 * Loads all exported FHIR R4 ValueSets (68 from v0.3.0, 37 new and 2 fallback lists in v0.4.0) from ../valuesets/ plus test stubs
 * for pharmacy/Pulse-owned ValueSets in pharmacy_and_pulse_todo.json.
 */
const fs = require("fs");
const path = require("path");
const cql = require("cql-execution");
const cqlfhir = require("cql-exec-fhir");

const ROOT = path.resolve(__dirname, "..");
const VS_DIR = path.join(ROOT, "valuesets");

// 1. Load compiled ELM JSON libraries
const lemmaElm = JSON.parse(fs.readFileSync(path.join(ROOT, process.env.LEMMA_ELM || "LemmaRules-v0.5.0.elm.json"), "utf8"));
const fhirHelpersElm = JSON.parse(fs.readFileSync(path.join(ROOT, "FHIRHelpers-4.0.1.elm.json"), "utf8"));

const repo = new cql.Repository({ FHIRHelpers: fhirHelpersElm });
const library = new cql.Library(lemmaElm, repo);

// 2. Build CodeService from all 68 exported FHIR R4 ValueSets + stubs for todo sets
const valueSetMap = {};
const firstCodeByUrl = {};
let exportedVsCount = 0;

for (const fn of fs.readdirSync(VS_DIR).sort()) {
  if (!fn.endsWith(".json")) continue;
  const full = path.join(VS_DIR, fn);
  const j = JSON.parse(fs.readFileSync(full, "utf8"));
  if (j.resourceType !== "ValueSet" || !j.url) continue;
  const codes = [];
  for (const inc of (j.compose && j.compose.include) || []) {
    for (const c of inc.concept || []) {
      codes.push({ code: c.code, system: inc.system, display: c.display });
    }
  }
  valueSetMap[j.url] = { [j.version || "0.3.0"]: codes };
  if (codes.length > 0) firstCodeByUrl[j.url] = codes[0];
  exportedVsCount++;
}

// Minimal test stub codes for pharmacy/Pulse-owned ValueSets (not exported from KG)
const TODO_STUBS = {
  "https://even.in/fhir/ValueSet/no-change-reason": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "relaxed-target", display: "Relaxed target agreed" },
  "https://even.in/fhir/ValueSet/nephrology": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "nephrology-ref", display: "Nephrology referral" },
  "https://even.in/fhir/ValueSet/cardiology": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "cardiology-ref", display: "Cardiology referral" },
  "https://even.in/fhir/ValueSet/endocrinology": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "endocrinology-ref", display: "Endocrinology referral" },
  "https://even.in/fhir/ValueSet/gastroenterology": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "gi-ref", display: "Gastroenterology referral" },
  "https://even.in/fhir/ValueSet/upper-gi-endoscopy": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "ugi-endoscopy", display: "Upper GI endoscopy" },
  "https://even.in/fhir/ValueSet/emergency-referral": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "er-ref", display: "Emergency referral" },
  "https://even.in/fhir/ValueSet/cha2ds2-vasc": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "cha2ds2-vasc-score", display: "CHA2DS2-VASc score" },
  "https://even.in/fhir/ValueSet/lvef": { system: "http://loinc.org", code: "10230-1", display: "Left ventricular Ejection fraction" },
  "https://even.in/fhir/ValueSet/acei-cough": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "acei-cough", display: "ACE inhibitor induced cough" },
  "https://even.in/fhir/ValueSet/fh-diabetes": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "fh-dm", display: "Family history of diabetes" },
  "https://even.in/fhir/ValueSet/fh-early-cvd": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "fh-cvd", display: "Family history of early CVD" },
  "https://even.in/fhir/ValueSet/physically-inactive": { system: "https://even.in/fhir/CodeSystem/test-stub", code: "inactive", display: "Physically inactive" },
};

const todoJson = JSON.parse(fs.readFileSync(path.join(VS_DIR, "pharmacy_and_pulse_todo.json"), "utf8"));
for (const item of todoJson.items || []) {
  if (!valueSetMap[item.url]) {
    const stub = TODO_STUBS[item.url] || {
      system: "https://even.in/fhir/CodeSystem/test-stub",
      code: item.slug,
      display: item.slug,
    };
    valueSetMap[item.url] = { "0.3.0": [stub] };
    firstCodeByUrl[item.url] = stub;
  }
}

const codeService = new cql.CodeService(valueSetMap);

// Helper to pick a REAL code from an exported ValueSet (optionally matching a display regex)
function vsCode(slug, displayRegex) {
  const url = "https://even.in/fhir/ValueSet/" + slug;
  const versions = valueSetMap[url];
  if (!versions) throw new Error("Unknown ValueSet slug: " + slug);
  const codes = Object.values(versions)[0];
  if (displayRegex) {
    const match = codes.find((c) => displayRegex.test(c.display || ""));
    if (!match) throw new Error("No code matching " + displayRegex + " in " + slug);
    return match;
  }
  return codes[0];
}

// Consult window: 2026-12-18 09:00 to 10:00 UTC+5:30
const CONSULT_START = cql.DateTime.parse("2026-12-18T09:00:00+05:30");
const CONSULT_END = cql.DateTime.parse("2026-12-18T10:00:00+05:30");
const NOW_DT = cql.DateTime.parse("2026-12-18T09:30:00+05:30");

function isoDaysAgo(days) {
  const d = new Date("2026-12-18T09:00:00+05:30");
  d.setTime(d.getTime() - days * 86400 * 1000);
  return d.toISOString();
}
const TODAY_IN_CONSULT = "2026-12-18T09:15:00+05:30";

// FHIR R4 resource builders
let idSeq = 1;
function nextId(prefix) {
  return prefix + "-" + (idSeq++);
}

function makePatient(id, opts) {
  const o = opts || {};
  return {
    resourceType: "Patient",
    id,
    gender: o.gender || "male",
    birthDate: o.birthDate || "1966-01-01",
  };
}

function makeCondition(patientId, coding, opts) {
  const o = opts || {};
  return {
    resourceType: "Condition",
    id: nextId("cond"),
    clinicalStatus: {
      coding: [{ system: "http://terminology.hl7.org/CodeSystem/condition-clinical", code: o.clinicalStatus || "active" }],
    },
    code: { coding: [{ system: coding.system, code: coding.code, display: coding.display }], text: coding.display },
    subject: { reference: "Patient/" + patientId },
    recordedDate: o.recordedDate || isoDaysAgo(180),
  };
}

function makeMedReq(patientId, coding, opts) {
  const o = opts || {};
  const doseUnit = o.doseUnit || "mg";
  return {
    resourceType: "MedicationRequest",
    id: nextId("med"),
    status: o.status || "active",
    intent: "order",
    medicationCodeableConcept: {
      coding: [{ system: coding.system, code: coding.code, display: coding.display }],
      text: coding.display,
    },
    subject: { reference: "Patient/" + patientId },
    authoredOn: o.authoredOn || isoDaysAgo(120),
    dosageInstruction: [
      {
        doseAndRate: [
          {
            doseQuantity: {
              value: o.doseValue !== undefined ? o.doseValue : 10,
              unit: doseUnit,
              system: "http://unitsofmeasure.org",
              code: doseUnit,
            },
          },
        ],
      },
    ],
  };
}

function withFreq(med, perDay) {
  med.dosageInstruction[0].timing = { repeat: { frequency: perDay, period: 1, periodUnit: "d" } };
  return med;
}

function makeObs(patientId, coding, value, opts) {
  const o = opts || {};
  const unit = o.unit || "";
  const obs = {
    resourceType: "Observation",
    id: nextId("obs"),
    status: o.status || "final",
    code: { coding: [{ system: coding.system, code: coding.code, display: coding.display }], text: coding.display },
    subject: { reference: "Patient/" + patientId },
    issued: o.issued || isoDaysAgo(10),
    valueQuantity: { value, unit },
  };
  if (o.interpretation) {
    obs.interpretation = [
      {
        coding: [{ system: "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation", code: o.interpretation }],
      },
    ];
  }
  if (o.refHigh !== undefined && o.refHigh !== null) {
    obs.referenceRange = [{ high: { value: o.refHigh, unit } }];
  }
  return obs;
}

function makeBP(patientId, sbp, dbp, opts) {
  const o = opts || {};
  const bpPanel = vsCode("bp-panel");
  return {
    resourceType: "Observation",
    id: nextId("bp"),
    status: o.status || "final",
    code: { coding: [{ system: bpPanel.system, code: bpPanel.code, display: bpPanel.display }] },
    subject: { reference: "Patient/" + patientId },
    issued: o.issued || TODAY_IN_CONSULT,
    component: [
      {
        code: { coding: [{ system: "http://loinc.org", code: "8480-6", display: "Systolic BP" }] },
        valueQuantity: { value: sbp, unit: "mm[Hg]" },
      },
      {
        code: { coding: [{ system: "http://loinc.org", code: "8462-4", display: "Diastolic BP" }] },
        valueQuantity: { value: dbp, unit: "mm[Hg]" },
      },
    ],
  };
}

function makeServiceReq(patientId, coding, opts) {
  const o = opts || {};
  return {
    resourceType: "ServiceRequest",
    id: nextId("sr"),
    status: o.status || "active",
    intent: "order",
    code: { coding: [{ system: coding.system, code: coding.code, display: coding.display }] },
    subject: { reference: "Patient/" + patientId },
    authoredOn: o.authoredOn || TODAY_IN_CONSULT,
  };
}

function makeEncounter(patientId, coding, daysAgo) {
  return {
    resourceType: "Encounter",
    id: nextId("enc"),
    status: "finished",
    class: { system: "http://terminology.hl7.org/CodeSystem/v3-ActCode", code: "AMB" },
    serviceType: { coding: [{ system: coding.system, code: coding.code, display: coding.display }] },
    subject: { reference: "Patient/" + patientId },
    period: { start: isoDaysAgo(daysAgo), end: isoDaysAgo(daysAgo) },
  };
}

function makeBundle(resources) {
  return {
    resourceType: "Bundle",
    type: "collection",
    entry: resources.map((r) => ({ resource: r })),
  };
}

async function runPatient(resources, paramOverrides) {
  const patient = resources.find((r) => r.resourceType === "Patient");
  const ps = cqlfhir.PatientSource.FHIRv401();
  ps.loadBundles([makeBundle(resources)]);
  const params = Object.assign({
    ConsultPeriod: new cql.Interval(CONSULT_START, CONSULT_END, true, true),
    Now: NOW_DT,
    ConsultType: "in-person",
    ConsultSpecialty: "GP",
  }, paramOverrides || {});
  const executor = new cql.Executor(library, codeService, params);
  const results = await executor.exec(ps);
  return results.patientResults[patient.id];
}

// 3. Test runner
const queue = [];
function test(name, resources, assertions, paramOverrides) {
  queue.push({ name, resources, assertions, paramOverrides });
}

async function runAll() {
  let passed = 0;
  let failed = 0;
  for (const t of queue) {
    try {
      const res = await runPatient(t.resources, t.paramOverrides);
      const errs = [];
      for (const [expr, expected] of Object.entries(t.assertions)) {
        const actual = res[expr];
        if (actual !== expected) {
          errs.push("  " + expr + ": expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual));
        }
      }
      if (errs.length === 0) {
        passed++;
        console.log("PASS  " + t.name);
      } else {
        failed++;
        console.log("FAIL  " + t.name + "\n" + errs.join("\n"));
      }
    } catch (e) {
      failed++;
      console.log("ERROR " + t.name + ": " + e.message);
    }
  }
  console.log("\n========================================");
  console.log("TOTAL: " + (passed + failed) + " | PASSED: " + passed + " | FAILED: " + failed);
  console.log("========================================");
  process.exit(failed > 0 ? 1 : 0);
}

// Real codes pulled from the 68 exported FHIR R4 ValueSets
const METFORMIN = vsCode("metformin");
const ENALAPRIL = vsCode("acei", /enalapril/i);
const LISINOPRIL = vsCode("acei", /lisinopril/i);
const LOSARTAN = vsCode("arb", /losartan/i);
const SPIRONOLACTONE = vsCode("mra", /spironolactone/i);
const ARNI_MED = vsCode("arni");
const WARFARIN_OR_DOAC = vsCode("anticoagulant-oral");
const SGLT2I = vsCode("sglt2");
const HF_BB = vsCode("hf-beta-blocker", /bisoprolol|carvedilol|metoprolol/i);
const ATORVA = vsCode("statin", /atorvastatin/i);
const EZETIMIBE = vsCode("ezetimibe");
const OTHER_DM = vsCode("diabetes-medicine", /glimepiride|sitagliptin|gliclazide/i);
const CCB = vsCode("ccb", /amlodipine/i);

const EGFR_LOINC = vsCode("egfr");
const CR_LOINC = vsCode("creatinine");
const K_LOINC = vsCode("potassium");
const UACR_LOINC = vsCode("uacr");
const UACR_QUANT_LOINC = vsCode("urine-acr-quant");
const HBA1C_LOINC = vsCode("hba1c");
const LDL_LOINC = vsCode("ldl");
const CPK_LOINC = vsCode("cpk");
const BMI_LOINC = vsCode("bmi");
const HDL_LOINC = vsCode("hdl");

const T2DM_DX = vsCode("type-2-diabetes");
const HTN_DX = vsCode("hypertension");
const CKD_DX = vsCode("ckd");
const CVD_DX = vsCode("known-cvd", /angina|myocardial|coronary|ischemic heart/i);
const STROKE_DX = vsCode("stroke-tia", /^Cerebral infarction$/i);
const AF_DX = vsCode("atrial-fibrillation");
const HFREF_DX = vsCode("hfref");
const PRIOR_MI_DX = vsCode("prior-mi");
const DYSPEPSIA_DX = vsCode("dyspepsia");
const PALLIATIVE_DX = vsCode("palliative-frailty");
const GI_BLEED_DX = vsCode("gi-bleed");
const ANGIOEDEMA_DX = vsCode("angioedema");
const HYPERK_DX = vsCode("hyperkalemia");
const ESKD_DX = vsCode("dialysis-or-eskd");

const NEPH_REF = vsCode("nephrology");
const CARD_REF = vsCode("cardiology");
const ENDO_REF = vsCode("upper-gi-endoscopy");
const CHA2DS2_CODE = vsCode("cha2ds2-vasc");

console.log("Loaded " + exportedVsCount + " real FHIR R4 ValueSets + " + (Object.keys(valueSetMap).length - exportedVsCount) + " pharmacy/Pulse stubs.\n");

// ============================================================================
// NEW KG-BACKED RULES (RC1-RC5, RC7-RC16)
// ============================================================================

// --- RC1: Metformin at eGFR < 30 (T0) ---
test("RC1 positive: Metformin active with eGFR 24", [
  makePatient("p-rc1-pos"),
  makeObs("p-rc1-pos", EGFR_LOINC, 24, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(15) }),
  makeMedReq("p-rc1-pos", METFORMIN, { status: "active", authoredOn: isoDaysAgo(120), doseValue: 500 }),
], { "RC1 Fires": true, "RC1 Suppressed": false, "RC1 Eligible": true });

test("RC1 not covered: Metformin merely absent from a partial draft (v0.3.1 F2)", [
  makePatient("p-rc1-abs"),
  makeObs("p-rc1-abs", EGFR_LOINC, 24, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(15) }),
  makeMedReq("p-rc1-abs", METFORMIN, { status: "active", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  makeMedReq("p-rc1-abs", OTHER_DM, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 2 }),
], { "RC1 Fires": true, "RC1 Eligible": true, "RC1 Covered By Record": false });

test("RC1 covered: Metformin stopped today (v0.3.1 F2, F3)", [
  makePatient("p-rc1-cov"),
  makeObs("p-rc1-cov", EGFR_LOINC, 24, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(15) }),
  makeMedReq("p-rc1-cov", METFORMIN, { status: "active", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  makeMedReq("p-rc1-cov", METFORMIN, { status: "stopped", authoredOn: TODAY_IN_CONSULT, doseValue: 500 }),
], { "RC1 Fires": false, "RC1 Covered By Record": true });

// --- RC2: New metformin start at eGFR 30-44 (T1) ---
test("RC2 positive: Metformin started in draft with eGFR 38", [
  makePatient("p-rc2-pos"),
  makeObs("p-rc2-pos", EGFR_LOINC, 38, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(15) }),
  makeMedReq("p-rc2-pos", METFORMIN, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 500 }),
], { "RC2 Fires": true, "RC2 Suppressed": false, "RC2 Eligible": true });

test("RC2 suppressed: On Dialysis/ESKD", [
  makePatient("p-rc2-sup"),
  makeCondition("p-rc2-sup", ESKD_DX),
  makeObs("p-rc2-sup", EGFR_LOINC, 38, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(15) }),
  makeMedReq("p-rc2-sup", METFORMIN, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 500 }),
], { "RC2 Fires": true, "RC2 Suppressed": true, "RC2 Eligible": false });

test("RC2 resolved: Metformin not in draft", [
  makePatient("p-rc2-cov"),
  makeObs("p-rc2-cov", EGFR_LOINC, 38, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(15) }),
  makeMedReq("p-rc2-cov", OTHER_DM, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 2 }),
], { "RC2 Fires": false, "RC2 Eligible": false });

// --- RC3: Anticoagulant started/changed without renal function (T0) ---
test("RC3 positive: Oral anticoagulant started in draft without Cr/eGFR", [
  makePatient("p-rc3-pos"),
  makeMedReq("p-rc3-pos", WARFARIN_OR_DOAC, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 5 }),
], { "RC3 Fires": true, "RC3 Suppressed": false, "RC3 Eligible": true, "RC3 Covered By Record": false });

test("RC3 covered by record: Creatinine ordered today", [
  makePatient("p-rc3-cov"),
  makeMedReq("p-rc3-cov", WARFARIN_OR_DOAC, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 5 }),
  makeServiceReq("p-rc3-cov", CR_LOINC),
], { "RC3 Fires": true, "RC3 Eligible": true, "RC3 Covered By Record": true });

// --- RC4: ACEi + ARB together (T0) ---
test("RC4 positive: Enalapril + Losartan both active", [
  makePatient("p-rc4-pos"),
  makeMedReq("p-rc4-pos", ENALAPRIL, { status: "active" }),
  makeMedReq("p-rc4-pos", LOSARTAN, { status: "active" }),
], { "RC4 Fires": true, "RC4 Suppressed": false, "RC4 Eligible": true });

test("RC4 still fires: Only Losartan in a partial draft, enalapril not stopped (v0.3.1 F2)", [
  makePatient("p-rc4-part"),
  makeMedReq("p-rc4-part", ENALAPRIL, { status: "active" }),
  makeMedReq("p-rc4-part", LOSARTAN, { status: "active" }),
  makeMedReq("p-rc4-part", LOSARTAN, { status: "draft", authoredOn: TODAY_IN_CONSULT }),
], { "RC4 Fires": true, "RC4 Covered By Record": false });

test("RC4 covered: Enalapril stopped today (v0.3.1 F2, F3)", [
  makePatient("p-rc4-cov"),
  makeMedReq("p-rc4-cov", ENALAPRIL, { status: "active" }),
  makeMedReq("p-rc4-cov", LOSARTAN, { status: "active" }),
  makeMedReq("p-rc4-cov", ENALAPRIL, { status: "stopped", authoredOn: TODAY_IN_CONSULT }),
], { "RC4 Fires": false, "RC4 Covered By Record": true });

// --- RC5: K+/Cr recheck 1-2 weeks after starting ACEi/ARB (T1) ---
test("RC5 positive: Enalapril started 21d ago, no K+/Cr since", [
  makePatient("p-rc5-pos"),
  makeMedReq("p-rc5-pos", ENALAPRIL, { status: "active", authoredOn: isoDaysAgo(21) }),
  makeMedReq("p-rc5-pos", CCB, { status: "completed", authoredOn: isoDaysAgo(400) }),   // record depth (refute D6)
], { "RC5 Fires": true, "RC5 Suppressed": false, "RC5 Eligible": true, "RC5 Covered By Record": false });

test("RC5 suppressed: ACEi stopped today", [
  makePatient("p-rc5-sup"),
  makeMedReq("p-rc5-sup", ENALAPRIL, { status: "active", authoredOn: isoDaysAgo(21) }),
  makeMedReq("p-rc5-sup", CCB, { status: "completed", authoredOn: isoDaysAgo(400) }),   // record depth (refute D6)
  makeMedReq("p-rc5-sup", ENALAPRIL, { status: "stopped", authoredOn: TODAY_IN_CONSULT }),
], { "RC5 Fires": true, "RC5 Suppressed": true, "RC5 Eligible": false });

test("RC5 refill is not a start: enalapril renewed 21d ago, first prescribed 200d ago (v0.3.1 F1)", [
  makePatient("p-rc5-refill"),
  makeMedReq("p-rc5-refill", ENALAPRIL, { status: "completed", authoredOn: isoDaysAgo(200) }),
  makeMedReq("p-rc5-refill", ENALAPRIL, { status: "active", authoredOn: isoDaysAgo(21) }),
], { "RC5 Fires": false });

test("RC5 covered by record: Potassium ordered today", [
  makePatient("p-rc5-cov"),
  makeMedReq("p-rc5-cov", ENALAPRIL, { status: "active", authoredOn: isoDaysAgo(21) }),
  makeMedReq("p-rc5-cov", CCB, { status: "completed", authoredOn: isoDaysAgo(400) }),   // record depth (refute D6)
  makeServiceReq("p-rc5-cov", K_LOINC),
], { "RC5 Fires": true, "RC5 Eligible": true, "RC5 Covered By Record": true });

// --- RC7: K+ > 5.0 on RAS blocker or MRA (T1) ---
test("RC7 positive: K+ 5.4 mmol/L 5d ago on spironolactone", [
  makePatient("p-rc7-pos"),
  makeObs("p-rc7-pos", K_LOINC, 5.4, { unit: "mmol/L", issued: isoDaysAgo(5) }),
  makeMedReq("p-rc7-pos", SPIRONOLACTONE, { status: "active", doseValue: 25 }),
], { "RC7 Fires": true, "RC7 Suppressed": false, "RC7 Eligible": true, "RC7 Covered By Record": false });

test("RC7 suppressed: K+ 5.4 mmol/L is >30d old (45d ago)", [
  makePatient("p-rc7-sup"),
  makeObs("p-rc7-sup", K_LOINC, 5.4, { unit: "mmol/L", issued: isoDaysAgo(45) }),
  makeMedReq("p-rc7-sup", SPIRONOLACTONE, { status: "active", doseValue: 25 }),
], { "RC7 Fires": true, "RC7 Suppressed": true, "RC7 Eligible": false });

test("RC7 covered by record: Repeat K+ ordered today", [
  makePatient("p-rc7-cov"),
  makeObs("p-rc7-cov", K_LOINC, 5.4, { unit: "mmol/L", issued: isoDaysAgo(5) }),
  makeMedReq("p-rc7-cov", SPIRONOLACTONE, { status: "active", doseValue: 25 }),
  makeServiceReq("p-rc7-cov", K_LOINC),
], { "RC7 Fires": true, "RC7 Eligible": true, "RC7 Covered By Record": true });

// --- RC8: AF with CHA2DS2-VASc >= 2 without anticoagulation (T2) ---
test("RC8 positive: AF + CHA2DS2-VASc 3, no OAC", [
  makePatient("p-rc8-pos"),
  makeCondition("p-rc8-pos", AF_DX),
  makeObs("p-rc8-pos", CHA2DS2_CODE, 3, { issued: isoDaysAgo(10) }),
], { "RC8 Fires": true, "RC8 Suppressed": false, "RC8 Eligible": true, "RC8 Covered By Record": false });

test("RC8 fallback scores prior stroke as 2: man aged 60, AF + stroke only (v0.3.1 F5)", [
  makePatient("p-rc8-stroke", { birthDate: "1966-06-01" }),
  makeCondition("p-rc8-stroke", AF_DX),
  makeCondition("p-rc8-stroke", STROKE_DX),
], { "Has Stroke Or TIA": true, "AF Stroke Risk Factors": 2, "AF Anticoagulation Indicated": true, "RC8 Fires": true });

test("RC8 suppressed: Active GI bleeding", [
  makePatient("p-rc8-sup"),
  makeCondition("p-rc8-sup", AF_DX),
  makeCondition("p-rc8-sup", GI_BLEED_DX),
  makeObs("p-rc8-sup", CHA2DS2_CODE, 3, { issued: isoDaysAgo(10) }),
], { "RC8 Fires": true, "RC8 Suppressed": true, "RC8 Eligible": false });

test("RC8 covered by record: Cardiology referral ordered today", [
  makePatient("p-rc8-cov"),
  makeCondition("p-rc8-cov", AF_DX),
  makeObs("p-rc8-cov", CHA2DS2_CODE, 3, { issued: isoDaysAgo(10) }),
  makeServiceReq("p-rc8-cov", CARD_REF),
], { "RC8 Fires": true, "RC8 Eligible": true, "RC8 Covered By Record": true });

// --- RC9: T2DM + CKD (eGFR >= 20, uACR >= 20) missing SGLT2i (T2) ---
test("RC9 positive: T2DM + eGFR 52 + uACR 45, no SGLT2i", [
  makePatient("p-rc9-pos"),
  makeCondition("p-rc9-pos", T2DM_DX),
  makeObs("p-rc9-pos", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-pos", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
], { "RC9 Fires": true, "RC9 Suppressed": false, "RC9 Eligible": true });

test("RC9 not suppressed by improving HbA1c 9.2 -> 7.8 (V ruling Q3)", [
  makePatient("p-rc9-sup-imp"),
  makeCondition("p-rc9-sup-imp", T2DM_DX),
  makeObs("p-rc9-sup-imp", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-sup-imp", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-sup-imp", HBA1C_LOINC, 9.2, { unit: "%", issued: isoDaysAgo(120) }),
  makeObs("p-rc9-sup-imp", HBA1C_LOINC, 7.8, { unit: "%", issued: isoDaysAgo(10) }),
], { "RC9 Fires": true, "HbA1c Improving": true, "RC9 Suppressed": false, "RC9 Eligible": true });   // V ruling Q3

test("RC9 suppressed (settling window): Diabetes med changed 30d ago", [
  makePatient("p-rc9-sup-settle"),
  makeCondition("p-rc9-sup-settle", T2DM_DX),
  makeObs("p-rc9-sup-settle", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-sup-settle", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
  makeMedReq("p-rc9-sup-settle", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30) }),
  makeMedReq("p-rc9-sup-settle", CCB, { status: "completed", authoredOn: isoDaysAgo(400) }),   // Even record predates the start (refute D6)
], { "RC9 Fires": true, "RC9 Suppressed": true, "RC9 Eligible": false });

test("RC9 not suppressed by a refill: same metformin dose 120d and 30d ago (v0.3.1 F1)", [
  makePatient("p-rc9-refill"),
  makeCondition("p-rc9-refill", T2DM_DX),
  makeObs("p-rc9-refill", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-refill", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
  makeMedReq("p-rc9-refill", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  makeMedReq("p-rc9-refill", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30), doseValue: 500 }),
], { "RC9 Fires": true, "RC9 Suppressed": false, "RC9 Eligible": true });

test("RC9 suppressed by a dose change: metformin 500 then 1000 mg (v0.3.1 F1)", [
  makePatient("p-rc9-dose"),
  makeCondition("p-rc9-dose", T2DM_DX),
  makeObs("p-rc9-dose", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-dose", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
  makeMedReq("p-rc9-dose", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  makeMedReq("p-rc9-dose", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30), doseValue: 1000 }),
], { "RC9 Suppressed": true });

test("RC9 suppressed by a frequency change: metformin 500 OD then 500 BD (refute D5)", [
  makePatient("p-rc9-freq"),
  makeCondition("p-rc9-freq", T2DM_DX),
  makeObs("p-rc9-freq", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-freq", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
  withFreq(makeMedReq("p-rc9-freq", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }), 1),
  withFreq(makeMedReq("p-rc9-freq", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30), doseValue: 500 }), 2),
], { "RC9 Suppressed": true });

test("RC5 first prescription in a new record is not a start (refute D6)", [
  makePatient("p-rc5-new"),
  makeMedReq("p-rc5-new", ENALAPRIL, { status: "active", authoredOn: isoDaysAgo(21) }),
], { "RAS Started Recently": false, "RC5 Fires": false });

test("RC9 resolved: SGLT2i added to today's draft", [
  makePatient("p-rc9-cov"),
  makeCondition("p-rc9-cov", T2DM_DX),
  makeObs("p-rc9-cov", EGFR_LOINC, 52, { issued: isoDaysAgo(20) }),
  makeObs("p-rc9-cov", UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
  makeMedReq("p-rc9-cov", SGLT2I, { status: "draft", authoredOn: TODAY_IN_CONSULT }),
], { "RC9 Fires": false, "RC9 Eligible": false });

// --- RC10: Diabetes + HTN + albuminuria >= 30 missing ACEi/ARB (T2) ---
test("RC10 positive: T2DM + HTN + uACR 65, no RAS blocker", [
  makePatient("p-rc10-pos"),
  makeCondition("p-rc10-pos", T2DM_DX),
  makeCondition("p-rc10-pos", HTN_DX),
  makeObs("p-rc10-pos", UACR_LOINC, 65, { issued: isoDaysAgo(20) }),
], { "RC10 Fires": true, "RC10 Suppressed": false, "RC10 Eligible": true });

test("RC10 suppressed (prior intolerance): Angioedema + Hyperkalaemia", [
  makePatient("p-rc10-sup"),
  makeCondition("p-rc10-sup", T2DM_DX),
  makeCondition("p-rc10-sup", HTN_DX),
  makeCondition("p-rc10-sup", ANGIOEDEMA_DX),
  makeCondition("p-rc10-sup", HYPERK_DX),
  makeObs("p-rc10-sup", UACR_LOINC, 65, { issued: isoDaysAgo(20) }),
], { "RC10 Fires": true, "RAS Blocker Contraindicated": true, "RC10 Suppressed": true, "RC10 Eligible": false });

test("RC10 resolved: ACEi drafted today", [
  makePatient("p-rc10-cov"),
  makeCondition("p-rc10-cov", T2DM_DX),
  makeCondition("p-rc10-cov", HTN_DX),
  makeObs("p-rc10-cov", UACR_LOINC, 65, { issued: isoDaysAgo(20) }),
  makeMedReq("p-rc10-cov", ENALAPRIL, { status: "draft", authoredOn: TODAY_IN_CONSULT }),
], { "RC10 Fires": false, "RC10 Eligible": false });

// --- RC11: HFrEF missing beta blocker or ACEi/ARB/ARNI (T2) ---
test("RC11 positive: HFrEF with no BB and no RAS/ARNI", [
  makePatient("p-rc11-pos"),
  makeCondition("p-rc11-pos", HFREF_DX),
], { "RC11 Fires": true, "RC11 Suppressed": false, "RC11 Eligible": true, "RC11 Covered By Record": false });

test("RC11 equivalent: HFrEF on ARNI + HF BB does not fire", [
  makePatient("p-rc11-eq"),
  makeCondition("p-rc11-eq", HFREF_DX),
  makeMedReq("p-rc11-eq", ARNI_MED, { status: "active", authoredOn: isoDaysAgo(120) }),
  makeMedReq("p-rc11-eq", HF_BB, { status: "active", authoredOn: isoDaysAgo(120) }),
], { "On ARNI": true, "RC11 Fires": false, "RC11 Eligible": false });

test("RC11 suppressed: Settling window (HF BB changed 15d ago)", [
  makePatient("p-rc11-sup"),
  makeCondition("p-rc11-sup", HFREF_DX),
  makeMedReq("p-rc11-sup", HF_BB, { status: "active", authoredOn: isoDaysAgo(15) }),
  makeMedReq("p-rc11-sup", CCB, { status: "completed", authoredOn: isoDaysAgo(400) }),   // record depth (refute D6)
], { "RC11 Fires": true, "RC11 Suppressed": true, "RC11 Eligible": false });

test("RC11 covered by record: Cardiology referral ordered today", [
  makePatient("p-rc11-cov"),
  makeCondition("p-rc11-cov", HFREF_DX),
  makeServiceReq("p-rc11-cov", CARD_REF),
], { "RC11 Fires": true, "RC11 Eligible": true, "RC11 Covered By Record": true });

// --- RC12: Known CVD on no statin (T2) ---
test("RC12 positive: Known CVD, no statin or equivalent", [
  makePatient("p-rc12-pos"),
  makeCondition("p-rc12-pos", CVD_DX),
], { "RC12 Fires": true, "RC12 Suppressed": false, "RC12 Eligible": true });

test("RC12 equivalent: Known CVD on Ezetimibe does not fire", [
  makePatient("p-rc12-eq"),
  makeCondition("p-rc12-eq", CVD_DX),
  makeMedReq("p-rc12-eq", EZETIMIBE, { status: "active", authoredOn: isoDaysAgo(120) }),
], { "On Statin Or Equivalent": true, "RC12 Fires": false, "RC12 Eligible": false });

test("RC12 suppressed: CPK > 5x ULN (1200 vs ULN 200)", [
  makePatient("p-rc12-sup"),
  makeCondition("p-rc12-sup", CVD_DX),
  makeObs("p-rc12-sup", CPK_LOINC, 1200, { unit: "U/L", issued: isoDaysAgo(5), refHigh: 200 }),
], { "CPK Above 5x ULN": true, "RC12 Fires": true, "RC12 Suppressed": true, "RC12 Eligible": false });

test("RC12 resolved: Statin added to today's draft", [
  makePatient("p-rc12-cov"),
  makeCondition("p-rc12-cov", CVD_DX),
  makeMedReq("p-rc12-cov", ATORVA, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 40 }),
], { "RC12 Fires": false, "RC12 Eligible": false });

// --- RC13: Diabetes or CKD (age >= 40, no CVD) on no statin (T2) ---
test("RC13 positive: 58yo with T2DM, no CVD, no statin", [
  makePatient("p-rc13-pos", { birthDate: "1968-01-01" }),
  makeCondition("p-rc13-pos", T2DM_DX),
], { "RC13 Fires": true, "RC13 Suppressed": false, "RC13 Eligible": true });

test("RC13 suppressed (age >= 80): 83yo with T2DM", [
  makePatient("p-rc13-sup-age", { birthDate: "1943-01-01" }),
  makeCondition("p-rc13-sup-age", T2DM_DX),
], { "RC13 Fires": true, "RC13 Suppressed": true, "RC13 Eligible": false });

test("RC13 suppressed (LDL improving): LDL dropped 160 -> 100 (>=30% drop)", [
  makePatient("p-rc13-sup-ldl", { birthDate: "1968-01-01" }),
  makeCondition("p-rc13-sup-ldl", T2DM_DX),
  makeObs("p-rc13-sup-ldl", LDL_LOINC, 160, { unit: "mg/dL", issued: isoDaysAgo(200) }),
  makeObs("p-rc13-sup-ldl", LDL_LOINC, 100, { unit: "mg/dL", issued: isoDaysAgo(20) }),
], { "LDL Improving": true, "RC13 Fires": true, "RC13 Suppressed": true, "RC13 Eligible": false });

test("RC13 resolved: Statin added to today's draft", [
  makePatient("p-rc13-cov", { birthDate: "1968-01-01" }),
  makeCondition("p-rc13-cov", T2DM_DX),
  makeMedReq("p-rc13-cov", ATORVA, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 20 }),
], { "RC13 Fires": false, "RC13 Eligible": false });

// --- RC14: Prior MI missing 4-pillar secondary prevention (T2) ---
test("RC14 positive: Prior MI with no meds", [
  makePatient("p-rc14-pos"),
  makeCondition("p-rc14-pos", PRIOR_MI_DX),
], { "RC14 Fires": true, "RC14 Suppressed": false, "RC14 Eligible": true, "RC14 Covered By Record": false });

test("RC14 covered (not suppressed): cardiology referral today (v0.3.1 F3)", [
  makePatient("p-rc14-ref"),
  makeCondition("p-rc14-ref", PRIOR_MI_DX),
  makeServiceReq("p-rc14-ref", CARD_REF),
], { "RC14 Fires": true, "RC14 Suppressed": false, "RC14 Eligible": true, "RC14 Covered By Record": true });

test("RC14 suppressed: seen by cardiology 100 days ago (V ruling Q1)", [
  makePatient("p-rc14-sup"),
  makeCondition("p-rc14-sup", PRIOR_MI_DX),
  makeEncounter("p-rc14-sup", CARD_REF, 100),
], { "RC14 Fires": true, "RC14 Suppressed": true, "RC14 Eligible": false });

test("RC14 covered by record: Statin drafted today while other pillars still missing", [
  makePatient("p-rc14-cov"),
  makeCondition("p-rc14-cov", PRIOR_MI_DX),
  makeMedReq("p-rc14-cov", ATORVA, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 80 }),
], { "RC14 Fires": true, "RC14 Suppressed": false, "RC14 Eligible": true, "RC14 Covered By Record": true });

test("RC14 no beta-blocker gap after MI without HFrEF (V ruling Q2)", [
  makePatient("p-rc14-nobb"),
  makeCondition("p-rc14-nobb", PRIOR_MI_DX),
  makeMedReq("p-rc14-nobb", ATORVA, { status: "active", doseValue: 80 }),
  makeMedReq("p-rc14-nobb", vsCode("antiplatelet"), { status: "active", doseValue: 75 }),
  makeMedReq("p-rc14-nobb", ENALAPRIL, { status: "active" }),
], { "RC14 Missing BB": false, "RC14 Fires": false });

test("RC14 beta-blocker gap after MI with HFrEF (V ruling Q2)", [
  makePatient("p-rc14-hf"),
  makeCondition("p-rc14-hf", PRIOR_MI_DX),
  makeCondition("p-rc14-hf", HFREF_DX),
  makeMedReq("p-rc14-hf", ATORVA, { status: "active", doseValue: 80 }),
  makeMedReq("p-rc14-hf", vsCode("antiplatelet"), { status: "active", doseValue: 75 }),
  makeMedReq("p-rc14-hf", ENALAPRIL, { status: "active" }),
], { "RC14 Missing BB": true, "RC14 Fires": true });

test("RC12 suppressed by a cardiology visit 100 days ago (V ruling Q1)", [
  makePatient("p-rc12-card"),
  makeCondition("p-rc12-card", CVD_DX),
  makeEncounter("p-rc12-card", CARD_REF, 100),
], { "RC12 Fires": true, "RC12 Suppressed": true });

test("RC8 suppressed by a cardiology visit 100 days ago (V ruling Q1)", [
  makePatient("p-rc8-card"),
  makeCondition("p-rc8-card", AF_DX),
  makeObs("p-rc8-card", CHA2DS2_CODE, 3, { issued: isoDaysAgo(10) }),
  makeEncounter("p-rc8-card", CARD_REF, 100),
], { "RC8 Fires": true, "RC8 Suppressed": true });

// --- RC15: Dyspepsia with red flag, no endoscopy referral (T1) ---
test("RC15 positive: 58yo diagnosed with dyspepsia today (age > 50 red flag)", [
  makePatient("p-rc15-pos", { birthDate: "1968-01-01" }),
  makeCondition("p-rc15-pos", DYSPEPSIA_DX, { recordedDate: TODAY_IN_CONSULT }),
], { "RC15 Fires": true, "RC15 Suppressed": false, "RC15 Eligible": true, "RC15 Covered By Record": false });

test("RC15 suppressed (futility): Palliative/frailty active", [
  makePatient("p-rc15-sup", { birthDate: "1968-01-01" }),
  makeCondition("p-rc15-sup", DYSPEPSIA_DX, { recordedDate: TODAY_IN_CONSULT }),
  makeCondition("p-rc15-sup", PALLIATIVE_DX),
], { "Futility Or Relaxed Goals": true, "RC15 Fires": true, "RC15 Suppressed": true, "RC15 Eligible": false });

test("RC15 covered by record: Upper GI endoscopy ordered today", [
  makePatient("p-rc15-cov", { birthDate: "1968-01-01" }),
  makeCondition("p-rc15-cov", DYSPEPSIA_DX, { recordedDate: TODAY_IN_CONSULT }),
  makeServiceReq("p-rc15-cov", ENDO_REF),
], { "RC15 Fires": true, "RC15 Eligible": true, "RC15 Covered By Record": true });

// --- RC16: CKD with high-grade proteinuria (>=1000) or haematuria, no nephrology (T2) ---
test("RC16 positive: CKD + UACR 1200 mg/g, not under nephrology", [
  makePatient("p-rc16-pos"),
  makeCondition("p-rc16-pos", CKD_DX),
  makeObs("p-rc16-pos", UACR_QUANT_LOINC, 1200, { unit: "mg/g", issued: isoDaysAgo(10) }),
], { "RC16 Fires": true, "RC16 Suppressed": false, "RC16 Eligible": true });

test("RC16 suppressed: On Dialysis/ESKD", [
  makePatient("p-rc16-sup"),
  makeCondition("p-rc16-sup", CKD_DX),
  makeCondition("p-rc16-sup", ESKD_DX),
  makeObs("p-rc16-sup", UACR_QUANT_LOINC, 1200, { unit: "mg/g", issued: isoDaysAgo(10) }),
], { "RC16 Fires": true, "RC16 Suppressed": true, "RC16 Eligible": false });

test("RC16 covered: Nephrology referral ordered today (v0.3.1 F3)", [
  makePatient("p-rc16-cov"),
  makeCondition("p-rc16-cov", CKD_DX),
  makeObs("p-rc16-cov", UACR_QUANT_LOINC, 1200, { unit: "mg/g", issued: isoDaysAgo(10) }),
  makeServiceReq("p-rc16-cov", NEPH_REF),
], { "RC16 Fires": true, "RC16 Eligible": true, "RC16 Covered By Record": true });

// ============================================================================
// KEY EXISTING v0.2.0 RULES (regression + Sex fix in 3g)
// ============================================================================

// --- 1d: Kidney and potassium check on RAS/diuretic start ---
test("R1d positive & covered: Enalapril started without Cr/K+, then ordered today", [
  makePatient("p-1d-cov"),
  makeMedReq("p-1d-cov", ENALAPRIL, { status: "draft", authoredOn: TODAY_IN_CONSULT }),
  makeServiceReq("p-1d-cov", CR_LOINC),
  makeServiceReq("p-1d-cov", K_LOINC),
], { "R1d Fires": true, "R1d Covered By Record": true });

// --- 1f: Same BP drug class twice in draft ---
test("R1f positive: Enalapril + Lisinopril both in today's draft", [
  makePatient("p-1f-pos"),
  makeMedReq("p-1f-pos", ENALAPRIL, { status: "draft", authoredOn: TODAY_IN_CONSULT }),
  makeMedReq("p-1f-pos", LISINOPRIL, { status: "draft", authoredOn: TODAY_IN_CONSULT }),
], { "R1f Fires": true });

// --- 3c: HbA1c >= 8% without recent diabetes med change ---
test("R3c positive: HbA1c 8.6% within 90d, no recent DM med change", [
  makePatient("p-3c-pos"),
  makeObs("p-3c-pos", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
], { "R3c Fires": true });

test("R3c fires despite a refill 30d ago (v0.3.1 F1)", [
  makePatient("p-3c-refill"),
  makeObs("p-3c-refill", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("p-3c-refill", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  makeMedReq("p-3c-refill", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30), doseValue: 500 }),
], { "R3c Fires": true });

test("R3c suppressed by recent change: DM med started 30d ago", [
  makePatient("p-3c-recent"),
  makeObs("p-3c-recent", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("p-3c-recent", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30) }),
  makeMedReq("p-3c-recent", CCB, { status: "completed", authoredOn: isoDaysAgo(400) }),   // Even record predates the start (refute D6)
], { "R3c Fires": false });

// --- 3f: Lipid target + On Max Statin ---
test("R3f positive + On Max Statin: T2DM + LDL 110 + atorvastatin 80 mg", [
  makePatient("p-3f-pos"),
  makeCondition("p-3f-pos", T2DM_DX),
  makeObs("p-3f-pos", LDL_LOINC, 110, { unit: "mg/dL", issued: isoDaysAgo(10) }),
  makeMedReq("p-3f-pos", ATORVA, { status: "active", authoredOn: isoDaysAgo(120), doseValue: 80, doseUnit: "mg" }),
], { "R3f Fires": true, "R3f On Max Statin": true });

// --- 3g: Screening due (verifies Sex = Patient.gender fix!) ---
test("R3g Sex fix (female): BMI 25 + HDL 45 (<50) -> HbA1c Due true", [
  makePatient("p-3g-f", { gender: "female", birthDate: "1990-01-01" }),
  makeObs("p-3g-f", BMI_LOINC, 25, { unit: "kg/m2", issued: isoDaysAgo(10) }),
  makeObs("p-3g-f", HDL_LOINC, 45, { unit: "mg/dL", issued: isoDaysAgo(10) }),
], { "Sex": "female", "R3g HbA1c Due": true });

test("R3g Sex fix (male): BMI 25 + HDL 45 (>=40) -> HbA1c Due false", [
  makePatient("p-3g-m", { gender: "male", birthDate: "1990-01-01" }),
  makeObs("p-3g-m", BMI_LOINC, 25, { unit: "kg/m2", issued: isoDaysAgo(10) }),
  makeObs("p-3g-m", HDL_LOINC, 45, { unit: "mg/dL", issued: isoDaysAgo(10) }),
], { "Sex": "male", "R3g HbA1c Due": false });

test("R3g BP risk factor from the BP panel: male, BMI 25, BP 150/95 (v0.3.1 F6)", [
  makePatient("p-3g-bp", { gender: "male", birthDate: "1990-01-01" }),
  makeObs("p-3g-bp", BMI_LOINC, 25, { unit: "kg/m2", issued: isoDaysAgo(10) }),
  makeBP("p-3g-bp", 150, 95, { issued: isoDaysAgo(10) }),
], { "R3g HbA1c Due": true });

// --- 5a: BP crisis ---
test("R5a positive (in-person): BP 185/122 fires 5a and not 5b", [
  makePatient("p-5a-pos"),
  makeBP("p-5a-pos", 185, 122),
], { "R5a Fires": true, "R5b Fires": false });

test("R5a teleconsult guard: BP 185/122 does not fire on teleconsult", [
  makePatient("p-5a-tele"),
  makeBP("p-5a-tele", 185, 122),
], { "R5a Fires": false }, { ConsultType: "teleconsult" });

// --- 5b: BP above target + covered ---
test("R5b positive & covered: 2 BP readings 148/94 & 146/92 + antihypertensive started", [
  makePatient("p-5b-pos", { birthDate: "1980-01-01" }),
  makeBP("p-5b-pos", 148, 94),
  makeBP("p-5b-pos", 146, 92),
  makeMedReq("p-5b-pos", CCB, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 5 }),
], { "R5b Fires": true, "R5b Covered By Record": true });

// --- 5f: eGFR < 30 without nephrology ---
test("R5f positive: eGFR 24 without nephrology", [
  makePatient("p-5f-pos"),
  makeObs("p-5f-pos", EGFR_LOINC, 24, { issued: isoDaysAgo(10) }),
], { "R5f Fires": true });

test("R5f covered: eGFR 24 with nephrology referral today", [
  makePatient("p-5f-cov"),
  makeObs("p-5f-cov", EGFR_LOINC, 24, { issued: isoDaysAgo(10) }),
  makeServiceReq("p-5f-cov", NEPH_REF),
], { "R5f Fires": false });



// --- Noise band BP helper (shadow-tunable) ---
// Verify BP 143/84 is inside noise band (target 140/90 + 5/3) vs BP 152/96 outside
test("Noise Band BP: 2 readings at 143/84 fire 5b (ranker checks Within Noise Band BP)", [
  makePatient("p-noise-in", { birthDate: "1985-01-01" }),
  makeBP("p-noise-in", 143, 84),
  makeBP("p-noise-in", 142, 82),
], { "R5b Fires": true });

// ============================================================================
// v0.4.0 ACUTE-CARE BATCH (18 Dec 2026): A1 A2 A3 A4 A6 A7 A8 A9 A16 A17 A18 A21 A24 A25 A30 A31 A34 A37,
// 1b fallback lists, C15 at age 55, viral-urti clean-up
// ============================================================================
function birthDaysAgo(n) {
  const d = new Date("2026-12-18T00:00:00Z");
  d.setUTCDate(d.getUTCDate() - n);
  return d.toISOString().slice(0, 10);
}
function draft(pid, coding, opts) {
  return makeMedReq(pid, coding, Object.assign({ status: "draft", authoredOn: TODAY_IN_CONSULT }, opts || {}));
}
function weekly(med) {
  med.dosageInstruction[0].timing = { repeat: { frequency: 1, period: 1, periodUnit: "wk" } };
  return med;
}
function dxToday(pid, coding) {
  return makeCondition(pid, coding, { recordedDate: TODAY_IN_CONSULT });
}
function makeLMP(pid, daysAgo) {
  return {
    resourceType: "Observation",
    id: nextId("lmp"),
    status: "final",
    code: { coding: [{ system: "http://loinc.org", code: "8665-2", display: "Last menstrual period start date" }] },
    subject: { reference: "Patient/" + pid },
    issued: isoDaysAgo(1),
    valueDateTime: isoDaysAgo(daysAgo),
  };
}
const today = (extra) => Object.assign({ issued: TODAY_IN_CONSULT }, extra || {});

const DENGUE_DX = vsCode("dengue");
const DENGUE_NS1 = vsCode("dengue-test", /NS1 Ag \[Presence\]/);
const PLATELETS = vsCode("platelets", /26515|Platelets \[#\/volume\] in Blood$/);
const HCT = vsCode("haematocrit", /Hematocrit/);
const AST = vsCode("ast-alt", /^Aspartate aminotransferase \[Enzymatic/);
const ALT = vsCode("ast-alt", /^Alanine aminotransferase \[Enzymatic/);
const TEMP = vsCode("body-temperature");
const SPO2 = vsCode("spo2", /Pulse oximetry$/);
const TSH_CODE = vsCode("tsh", /Thyrotropin \[Units\/volume\] in Serum or Plasma$/);
const VITD_LAB = vsCode("vitamin-d-25oh", /^25-Hydroxyvitamin D3\+25-Hydroxyvitamin D2 \[Mass\/volume\] in Serum or Plasma$/);
const PREG_TEST = vsCode("pregnancy-test", /Urine/);
const URINE_CULTURE = vsCode("urine-culture");
const FEVER_DX = vsCode("fever-dx", /Fever, unspecified/);
const SINUSITIS_DX = vsCode("acute-sinusitis", /^Acute sinusitis unspecified$|unspecified$/);
const DIARRHOEA_DX = vsCode("diarrhoea-acute", /Infectious gastroenteritis/);
const SPINE_DX = vsCode("spine-pain", /^Low back pain$/);
const BITE_DX = vsCode("animal-bite", /^Bitten by dog$/);
const PNEUMONIA_DX = vsCode("pneumonia", /Pneumonia, unspecified organism$/);
const UTI_DX = vsCode("uti", /Urinary tract infection, site not specified/);
const HEADACHE_DX = vsCode("headache-dx", /^Headache, unspecified$/);
const MIGRAINE_DX = vsCode("migraine", /Migraine, unspecified$/);
const COUGH_DX = vsCode("acute-cough-bronchitis", /^Cough, unspecified$/);
const ASTHMA_DX = vsCode("chronic-lung-disease", /^Asthma/);
const HYPOTHYROID_DX = vsCode("hypothyroidism", /Hypothyroidism, unspecified/);
const HYSTERECTOMY_DX = vsCode("sterilisation-hysterectomy", /both cervix and uterus/);
const PREGNANT_DX = vsCode("pregnancy", /Encounter for supervision|pregnan/i);
const IBUPROFEN = vsCode("nsaid-systemic", /^ibuprofen$/);
const ASPIRIN = vsCode("aspirin");
const AMOXICILLIN = vsCode("antibiotic-systemic", /^amoxicillin$/);
const NITROFURANTOIN = vsCode("nitrofurantoin");
const ISOTRETINOIN = vsCode("retinoid-oral", /isotretinoin/);
const LEVOTHYROXINE = vsCode("levothyroxine");
const VITAMIN_D = vsCode("vitamin-d", /^vitamin D3$/);
const PREDNISOLONE = vsCode("corticosteroid-oral", /prednisolone/);
const RABIES_RIG = vsCode("rabies-prophylaxis");
const PRIMAQUINE = vsCode("lemma-unsafe-pregnancy-fallback", /primaquine/);
const LOPERAMIDE = vsCode("lemma-avoid-under-18-fallback", /loperamide/);
const ADMISSION = vsCode("inpatient-admission");
const ER_REF = vsCode("emergency-referral");
const SPINE_ORDER = vsCode("spine-imaging-or-specialist");
const HEAD_ORDER = vsCode("head-imaging-or-neurology");
const OBS_REF = vsCode("obstetrics-referral");
const GI_REF = vsCode("gastroenterology");
const SINUS_FEATURES = vsCode("sinusitis-bacterial-features");
const VIRAL_J069 = vsCode("viral-urti", /Acute upper respiratory infection, unspecified/);

// ---------- A1 ----------
test("RA1 positive: dengue diagnosis today", [
  makePatient("p-a1-pos"), dxToday("p-a1-pos", DENGUE_DX),
], { "RA1 Fires": true, "RA1 Suppressed": false, "RA1 Eligible": true, "RA1 Covered By Record": false });
test("RA1 positive on a positive NS1 within 14 days, no dengue diagnosis today", [
  makePatient("p-a1-ns1"), makeObs("p-a1-ns1", DENGUE_NS1, 1, { interpretation: "POS", issued: isoDaysAgo(3) }),
], { "Dengue Positive Test 14d": true, "RA1 Fires": true });
test("RA1 negative: dengue diagnosis recorded 30 days ago, no test", [
  makePatient("p-a1-neg"), makeCondition("p-a1-neg", DENGUE_DX, { recordedDate: isoDaysAgo(30) }),
], { "RA1 Fires": false });
test("RA1 negative: NS1 negative result is not a trigger", [
  makePatient("p-a1-negtest"), makeObs("p-a1-negtest", DENGUE_NS1, 0, { interpretation: "NEG", issued: isoDaysAgo(3) }),
], { "RA1 Fires": false });
test("RA1 suppressed: palliative flag", [
  makePatient("p-a1-sup"), dxToday("p-a1-sup", DENGUE_DX), makeCondition("p-a1-sup", PALLIATIVE_DX),
], { "RA1 Fires": true, "RA1 Suppressed": true, "RA1 Eligible": false });
test("RA1 covered: admission ordered today", [
  makePatient("p-a1-cov"), dxToday("p-a1-cov", DENGUE_DX), makeServiceReq("p-a1-cov", ADMISSION),
], { "RA1 Eligible": true, "RA1 Covered By Record": true });

// ---------- A2 (V ruling 5) ----------
test("RA2 positive: dengue + ibuprofen in the draft, age 30", [
  makePatient("p-a2-pos", { birthDate: "1996-01-01" }), dxToday("p-a2-pos", DENGUE_DX), draft("p-a2-pos", IBUPROFEN, { doseValue: 400 }),
], { "RA2 Fires": true, "RA2 Suppressed": false, "RA2 Eligible": true, "R1c Fires": false });
test("RA2 positive: dengue + aspirin 325 mg", [
  makePatient("p-a2-asa"), dxToday("p-a2-asa", DENGUE_DX), draft("p-a2-asa", ASPIRIN, { doseValue: 325 }),
], { "RA2 Fires": true });
test("RA2 negative (V ruling 5): dengue + aspirin 75 mg does not count", [
  makePatient("p-a2-low"), dxToday("p-a2-low", DENGUE_DX), draft("p-a2-low", ASPIRIN, { doseValue: 75 }),
], { "RA2 Fires": false });
test("RA2 negative: NSAID without dengue", [
  makePatient("p-a2-nodx", { birthDate: "1996-01-01" }), draft("p-a2-nodx", IBUPROFEN, { doseValue: 400 }),
], { "RA2 Fires": false });
test("RA2 resolved: dengue, NSAID not in the draft (covered by the drug leaving)", [
  makePatient("p-a2-cov"), dxToday("p-a2-cov", DENGUE_DX),
], { "RA2 Fires": false, "RA2 Covered By Record": false });

// ---------- A3 (V rulings 3 and 4) ----------
test("RA3 positive: dengue + platelets 40,000 today", [
  makePatient("p-a3-plt", { birthDate: "1996-01-01" }), dxToday("p-a3-plt", DENGUE_DX), makeObs("p-a3-plt", PLATELETS, 40000, { unit: "/uL", issued: isoDaysAgo(0.5) }),
], { "RA3 Low Platelets": true, "RA3 Fires": true, "RA3 Eligible": true, "RA3 Covered By Record": false });
test("RA3 positive: platelets 45 (thousands per microlitre)", [
  makePatient("p-a3-plt45", { birthDate: "1996-01-01" }), dxToday("p-a3-plt45", DENGUE_DX), makeObs("p-a3-plt45", PLATELETS, 45, { unit: "10*3/uL", issued: isoDaysAgo(0.5) }),
], { "RA3 Low Platelets": true, "RA3 Fires": true });
test("RA3 boundary (V ruling 4): platelets exactly 50,000 do not fire, and a fall alone does not", [
  makePatient("p-a3-plt50", { birthDate: "1996-01-01" }), dxToday("p-a3-plt50", DENGUE_DX),
  makeObs("p-a3-plt50", PLATELETS, 120000, { unit: "/uL", issued: isoDaysAgo(1.5) }), makeObs("p-a3-plt50", PLATELETS, 50000, { unit: "/uL", issued: isoDaysAgo(0.5) }),
], { "RA3 Low Platelets": false, "RA3 Fires": false });
test("RA3 positive (V ruling 3): AST 600", [
  makePatient("p-a3-ast", { birthDate: "1996-01-01" }), dxToday("p-a3-ast", DENGUE_DX), makeObs("p-a3-ast", AST, 600, { unit: "U/L", issued: isoDaysAgo(0.5) }),
], { "RA3 High Liver Enzymes": true, "RA3 Fires": true });
test("RA3 positive (V ruling 3): ALT 700", [
  makePatient("p-a3-alt", { birthDate: "1996-01-01" }), dxToday("p-a3-alt", DENGUE_DX), makeObs("p-a3-alt", ALT, 700, { unit: "U/L", issued: isoDaysAgo(0.5) }),
], { "RA3 High Liver Enzymes": true, "RA3 Fires": true });
test("RA3 boundary (V ruling 3): AST exactly 500 does not fire", [
  makePatient("p-a3-ast500", { birthDate: "1996-01-01" }), dxToday("p-a3-ast500", DENGUE_DX), makeObs("p-a3-ast500", AST, 500, { unit: "U/L", issued: isoDaysAgo(0.5) }),
], { "RA3 High Liver Enzymes": false, "RA3 Fires": false });
test("RA3 positive: haematocrit 43 in a woman (cut-off 41)", [
  makePatient("p-a3-hctf", { gender: "female", birthDate: "1996-01-01" }), dxToday("p-a3-hctf", DENGUE_DX), makeObs("p-a3-hctf", HCT, 43, { unit: "%", issued: isoDaysAgo(0.5) }),
], { "RA3 High Haematocrit": true, "RA3 Fires": true });
test("RA3 negative: haematocrit 43 in a man (cut-off 45)", [
  makePatient("p-a3-hctm", { gender: "male", birthDate: "1996-01-01" }), dxToday("p-a3-hctm", DENGUE_DX), makeObs("p-a3-hctm", HCT, 43, { unit: "%", issued: isoDaysAgo(0.5) }),
], { "RA3 High Haematocrit": false, "RA3 Fires": false });
test("RA3 positive: special category, age 65 with hypertension", [
  makePatient("p-a3-spc", { birthDate: "1961-01-01" }), dxToday("p-a3-spc", DENGUE_DX), makeCondition("p-a3-spc", HTN_DX),
], { "RA3 Special Category": true, "RA3 Fires": true });
test("RA3 negative: dengue with normal labs, healthy 30-year-old", [
  makePatient("p-a3-neg", { birthDate: "1996-01-01" }), dxToday("p-a3-neg", DENGUE_DX), makeObs("p-a3-neg", PLATELETS, 150000, { unit: "/uL", issued: isoDaysAgo(0.5) }),
], { "RA3 Fires": false });
test("RA3 negative: platelets 30,000 from 5 days ago are outside the 48 hour window", [
  makePatient("p-a3-old", { birthDate: "1996-01-01" }), dxToday("p-a3-old", DENGUE_DX), makeObs("p-a3-old", PLATELETS, 30000, { unit: "/uL", issued: isoDaysAgo(5) }),
], { "RA3 Fires": false });
test("RA3 suppressed: palliative flag", [
  makePatient("p-a3-sup", { birthDate: "1996-01-01" }), dxToday("p-a3-sup", DENGUE_DX), makeCondition("p-a3-sup", PALLIATIVE_DX),
  makeObs("p-a3-sup", PLATELETS, 40000, { unit: "/uL", issued: isoDaysAgo(0.5) }),
], { "RA3 Fires": true, "RA3 Suppressed": true, "RA3 Eligible": false });
test("RA3 covered: emergency referral today", [
  makePatient("p-a3-cov", { birthDate: "1996-01-01" }), dxToday("p-a3-cov", DENGUE_DX), makeObs("p-a3-cov", PLATELETS, 40000, { unit: "/uL", issued: isoDaysAgo(0.5) }),
  makeServiceReq("p-a3-cov", ER_REF),
], { "RA3 Eligible": true, "RA3 Covered By Record": true });

// ---------- A4 (V ruling 6) ----------
test("RA4 positive: 10-day-old with a fever diagnosis today (admission band)", [
  makePatient("p-a4-neo", { birthDate: birthDaysAgo(10) }), dxToday("p-a4-neo", FEVER_DX),
], { "Age In Days": 10, "RA4 Neonate": true, "RA4 Young Infant": false, "RA4 Fires": true, "RA4 Eligible": true, "RA4 Covered By Record": false });
test("RA4 boundary: 28 days is the admission band", [
  makePatient("p-a4-28", { birthDate: birthDaysAgo(28) }), dxToday("p-a4-28", FEVER_DX),
], { "RA4 Neonate": true, "RA4 Young Infant": false, "RA4 Fires": true });
test("RA4 boundary: 29 days is the same-day assessment band", [
  makePatient("p-a4-29", { birthDate: birthDaysAgo(29) }), dxToday("p-a4-29", FEVER_DX),
], { "RA4 Neonate": false, "RA4 Young Infant": true, "RA4 Fires": true });
test("RA4 positive: 60-day-old with a temperature of 38.5 C and no diagnosis", [
  makePatient("p-a4-60", { birthDate: birthDaysAgo(60) }), makeObs("p-a4-60", TEMP, 38.5, today({ unit: "Cel" })),
], { "RA4 Young Infant": true, "Fever Recorded Today": true, "RA4 Fires": true });
test("RA4 negative: 91 days is out of range", [
  makePatient("p-a4-91", { birthDate: birthDaysAgo(91) }), dxToday("p-a4-91", FEVER_DX),
], { "RA4 Fires": false });
test("RA4 negative: 20-day-old with no fever", [
  makePatient("p-a4-nofever", { birthDate: birthDaysAgo(20) }), makeObs("p-a4-nofever", TEMP, 36.9, today({ unit: "Cel" })),
], { "RA4 Fires": false });
test("RA4 covered: emergency referral today", [
  makePatient("p-a4-cov", { birthDate: birthDaysAgo(45) }), dxToday("p-a4-cov", FEVER_DX), makeServiceReq("p-a4-cov", ER_REF),
], { "RA4 Eligible": true, "RA4 Covered By Record": true });

// ---------- A7 and A18: 1j extensions ----------
test("1j regression: viral URTI diagnosis + antibiotic still fires", [
  makePatient("p-1j-reg"), dxToday("p-1j-reg", VIRAL_J069), draft("p-1j-reg", AMOXICILLIN),
], { "R1j Fires": true });
test("1j A7 positive: acute sinusitis + antibiotic", [
  makePatient("p-1j-sin"), dxToday("p-1j-sin", SINUSITIS_DX), draft("p-1j-sin", AMOXICILLIN),
], { "R1j Sinusitis Arm": true, "R1j Fires": true });
test("1j A7 exempt: a bacterial feature is recorded", [
  makePatient("p-1j-sin-ex"), dxToday("p-1j-sin-ex", SINUSITIS_DX), draft("p-1j-sin-ex", AMOXICILLIN),
  makeObs("p-1j-sin-ex", SINUS_FEATURES, 1, today()),
], { "R1j Sinusitis Exempt": true, "R1j Sinusitis Arm": false, "R1j Fires": false });
test("1j A7 covered: antibiotic not in the draft", [
  makePatient("p-1j-sin-cov"), dxToday("p-1j-sin-cov", SINUSITIS_DX),
], { "R1j Fires": false });
test("1j A18 positive: acute diarrhoea + antibiotic, no fever recorded", [
  makePatient("p-1j-dia"), dxToday("p-1j-dia", DIARRHOEA_DX), draft("p-1j-dia", AMOXICILLIN),
], { "R1j Diarrhoea Arm": true, "R1j Fires": true });
test("1j A18 exempt: temperature 38.6 C recorded today", [
  makePatient("p-1j-dia-ex"), dxToday("p-1j-dia-ex", DIARRHOEA_DX), draft("p-1j-dia-ex", AMOXICILLIN), makeObs("p-1j-dia-ex", TEMP, 38.6, today({ unit: "Cel" })),
], { "R1j Diarrhoea Exempt": true, "R1j Fires": false });
test("1j A18 exempt: temperature 101.5 F recorded today is read as Fahrenheit", [
  makePatient("p-1j-dia-f"), dxToday("p-1j-dia-f", DIARRHOEA_DX), draft("p-1j-dia-f", AMOXICILLIN), makeObs("p-1j-dia-f", TEMP, 101.5, today({ unit: "[degF]" })),
], { "R1j Diarrhoea Exempt": true, "R1j Fires": false });
test("1j viral-urti clean-up: suppurative tonsillitis (SNOMED 10351008) no longer counts as viral", [
  makePatient("p-1j-bact1"), dxToday("p-1j-bact1", { system: "http://snomed.info/sct", code: "10351008", display: "Suppurative tonsillitis" }), draft("p-1j-bact1", AMOXICILLIN),
], { "R1j Viral Diagnosis Today": false, "R1j Fires": false });
test("1j viral-urti clean-up: acute bacterial pharyngitis (195658003) no longer counts as viral", [
  makePatient("p-1j-bact2"), dxToday("p-1j-bact2", { system: "http://snomed.info/sct", code: "195658003", display: "Acute bacterial pharyngitis" }), draft("p-1j-bact2", AMOXICILLIN),
], { "R1j Viral Diagnosis Today": false, "R1j Fires": false });
test("1j viral-urti clean-up: pneumococcal tonsillitis (111816002) no longer counts as viral", [
  makePatient("p-1j-bact3"), dxToday("p-1j-bact3", { system: "http://snomed.info/sct", code: "111816002", display: "Pneumococcal tonsillitis" }), draft("p-1j-bact3", AMOXICILLIN),
], { "R1j Viral Diagnosis Today": false, "R1j Fires": false });
test("1j viral-urti clean-up: viral pharyngitis (SNOMED 1532007) still counts", [
  makePatient("p-1j-viral"), dxToday("p-1j-viral", { system: "http://snomed.info/sct", code: "1532007", display: "Viral pharyngitis" }), draft("p-1j-viral", AMOXICILLIN),
], { "R1j Viral Diagnosis Today": true, "R1j Fires": true });

// ---------- A9 (with A12) ----------
test("RA9 positive: low back pain diagnosis today, age 45", [
  makePatient("p-a9-pos", { birthDate: "1981-01-01" }), dxToday("p-a9-pos", SPINE_DX),
], { "RA9 Fires": true, "RA9 Suppressed": false, "RA9 Eligible": true, "RA9 Covered By Record": false });
test("RA9 negative: age 15 is below 16", [
  makePatient("p-a9-young", { birthDate: "2011-06-01" }), dxToday("p-a9-young", SPINE_DX),
], { "RA9 Fires": false });
test("RA9 negative: back pain recorded last month, not today", [
  makePatient("p-a9-old", { birthDate: "1981-01-01" }), makeCondition("p-a9-old", SPINE_DX, { recordedDate: isoDaysAgo(30) }),
], { "RA9 Fires": false });
test("RA9 suppressed: palliative flag", [
  makePatient("p-a9-sup", { birthDate: "1981-01-01" }), dxToday("p-a9-sup", SPINE_DX), makeCondition("p-a9-sup", PALLIATIVE_DX),
], { "RA9 Fires": true, "RA9 Suppressed": true, "RA9 Eligible": false });
test("RA9 covered: spine MRI or specialist ordered today", [
  makePatient("p-a9-cov", { birthDate: "1981-01-01" }), dxToday("p-a9-cov", SPINE_DX), makeServiceReq("p-a9-cov", SPINE_ORDER),
], { "RA9 Eligible": true, "RA9 Covered By Record": true });

// ---------- A16 ----------
test("RA16 positive: dog bite diagnosis today", [
  makePatient("p-a16-pos"), dxToday("p-a16-pos", BITE_DX),
], { "RA16 Fires": true, "RA16 Suppressed": false, "RA16 Eligible": true, "RA16 Covered By Record": false });
test("RA16 negative: no bite diagnosis", [
  makePatient("p-a16-neg"),
], { "RA16 Fires": false });
test("RA16 covered: rabies immune globulin in the draft", [
  makePatient("p-a16-cov"), dxToday("p-a16-cov", BITE_DX), draft("p-a16-cov", RABIES_RIG),
], { "RA16 Eligible": true, "RA16 Covered By Record": true });
test("RA16 covered: emergency referral today", [
  makePatient("p-a16-er"), dxToday("p-a16-er", BITE_DX), makeServiceReq("p-a16-er", ER_REF),
], { "RA16 Covered By Record": true });

// ---------- A25 ----------
test("RA25 positive (a): nitrofurantoin in the draft with eGFR 24", [
  makePatient("p-a25-egfr"), makeObs("p-a25-egfr", EGFR_LOINC, 24, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(20) }), draft("p-a25-egfr", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Renal": true, "RA25 Fires": true, "RA25 Suppressed": false, "RA25 Eligible": true });
test("RA25 positive (b): pregnancy diagnosis, no period date", [
  makePatient("p-a25-preg", { gender: "female", birthDate: "1996-01-01" }), makeCondition("p-a25-preg", PREGNANT_DX), draft("p-a25-preg", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Pregnancy": true, "RA25 Fires": true });
test("RA25 positive (b): period 70 days ago", [
  makePatient("p-a25-lmp", { gender: "female", birthDate: "1996-01-01" }), makeLMP("p-a25-lmp", 70), draft("p-a25-lmp", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Pregnancy": true, "RA25 Fires": true });
test("RA25 negative (b): pregnancy diagnosis with a period date 200 days ago (past the first trimester)", [
  makePatient("p-a25-late", { gender: "female", birthDate: "1996-01-01" }), makeCondition("p-a25-late", PREGNANT_DX), makeLMP("p-a25-late", 200), draft("p-a25-late", NITROFURANTOIN, { doseValue: 100 }),
], { "LMP Days": 200, "RA25 Pregnancy": false, "RA25 Fires": false });
test("RA25 positive (c): temperature 38.2 C today", [
  makePatient("p-a25-fever"), makeObs("p-a25-fever", TEMP, 38.2, today({ unit: "Cel" })), draft("p-a25-fever", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Fever Or Pyelonephritis": true, "RA25 Fires": true });
test("RA25 negative: temperature 37.5 C, eGFR 80", [
  makePatient("p-a25-neg"), makeObs("p-a25-neg", TEMP, 37.5, today({ unit: "Cel" })),
  makeObs("p-a25-neg", EGFR_LOINC, 80, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(20) }), draft("p-a25-neg", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Fires": false });
test("RA25 resolved: eGFR 24 but nitrofurantoin not in the draft", [
  makePatient("p-a25-cov"), makeObs("p-a25-cov", EGFR_LOINC, 24, { unit: "mL/min/{1.73_m2}", issued: isoDaysAgo(20) }),
], { "RA25 Fires": false, "RA25 Covered By Record": false });

// ---------- A34 ----------
test("RA34 positive: levothyroxine new in the draft, TSH 6.2 last month", [
  makePatient("p-a34-pos"), makeObs("p-a34-pos", TSH_CODE, 6.2, { unit: "m[IU]/L", issued: isoDaysAgo(30) }), draft("p-a34-pos", LEVOTHYROXINE, { doseValue: 50 }),
], { "RA34 New Start": true, "RA34 Fires": true, "RA34 Suppressed": false, "RA34 Eligible": true });
test("RA34 negative: single TSH 15 (open question Q5, not built)", [
  makePatient("p-a34-q5"), makeObs("p-a34-q5", TSH_CODE, 15, { unit: "m[IU]/L", issued: isoDaysAgo(30) }), draft("p-a34-q5", LEVOTHYROXINE, { doseValue: 50 }),
], { "RA34 Fires": false });
test("RA34 negative: two TSH values above 10, 60 days apart, latest 8", [
  makePatient("p-a34-conf"), makeObs("p-a34-conf", TSH_CODE, 15, { unit: "m[IU]/L", issued: isoDaysAgo(120) }),
  makeObs("p-a34-conf", TSH_CODE, 12, { unit: "m[IU]/L", issued: isoDaysAgo(60) }), makeObs("p-a34-conf", TSH_CODE, 8, { unit: "m[IU]/L", issued: isoDaysAgo(5) }),
  draft("p-a34-conf", LEVOTHYROXINE, { doseValue: 50 }),
], { "Confirmed Raised TSH": true, "RA34 Fires": false });
test("RA34 negative: levothyroxine refill (prescribed 200 days ago)", [
  makePatient("p-a34-refill"), makeObs("p-a34-refill", TSH_CODE, 6.2, { unit: "m[IU]/L", issued: isoDaysAgo(30) }),
  makeMedReq("p-a34-refill", LEVOTHYROXINE, { status: "completed", authoredOn: isoDaysAgo(200), doseValue: 50 }), draft("p-a34-refill", LEVOTHYROXINE, { doseValue: 50 }),
], { "RA34 New Start": false, "RA34 Fires": false });
test("RA34 negative: hypothyroidism already diagnosed before today", [
  makePatient("p-a34-dx"), makeObs("p-a34-dx", TSH_CODE, 6.2, { unit: "m[IU]/L", issued: isoDaysAgo(30) }),
  makeCondition("p-a34-dx", HYPOTHYROID_DX, { recordedDate: isoDaysAgo(90) }), draft("p-a34-dx", LEVOTHYROXINE, { doseValue: 50 }),
], { "RA34 Fires": false });
test("RA34 suppressed: possible pregnancy", [
  makePatient("p-a34-preg", { gender: "female", birthDate: "1996-01-01" }), makeObs("p-a34-preg", TSH_CODE, 6.2, { unit: "m[IU]/L", issued: isoDaysAgo(30) }),
  makeCondition("p-a34-preg", PREGNANT_DX), draft("p-a34-preg", LEVOTHYROXINE, { doseValue: 50 }),
], { "RA34 Fires": true, "RA34 Suppressed": true, "RA34 Eligible": false });
test("RA34 resolved: no levothyroxine in the draft", [
  makePatient("p-a34-cov"), makeObs("p-a34-cov", TSH_CODE, 6.2, { unit: "m[IU]/L", issued: isoDaysAgo(30) }),
], { "RA34 Fires": false, "RA34 Covered By Record": false });

// ---------- A37 (V ruling 11) ----------
test("RA37 positive: woman aged 25, isotretinoin in the draft, no pregnancy test", [
  makePatient("p-a37-pos", { gender: "female", birthDate: "2001-01-01" }), draft("p-a37-pos", ISOTRETINOIN, { doseValue: 20 }),
], { "RA37 Fires": true, "RA37 Suppressed": false, "RA37 Eligible": true, "RA37 Covered By Record": false });
test("RA37 negative: pregnancy test result 3 days ago", [
  makePatient("p-a37-test", { gender: "female", birthDate: "2001-01-01" }), draft("p-a37-test", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("p-a37-test", PREG_TEST, 0, { issued: isoDaysAgo(3), interpretation: "NEG" }),   // v0.4.2: a value with no unit needs an interpretation
], { "Pregnancy Test Result 7d": true, "RA37 Fires": false });
test("RA37 fires: pregnancy test result 9 days ago is too old", [
  makePatient("p-a37-old", { gender: "female", birthDate: "2001-01-01" }), draft("p-a37-old", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("p-a37-old", PREG_TEST, 0, { issued: isoDaysAgo(9) }),
], { "RA37 Fires": true });
test("RA37 negative: man", [
  makePatient("p-a37-man", { gender: "male", birthDate: "2001-01-01" }), draft("p-a37-man", ISOTRETINOIN, { doseValue: 20 }),
], { "RA37 Fires": false });
test("RA37 negative: woman aged 55", [
  makePatient("p-a37-55", { gender: "female", birthDate: "1971-01-01" }), draft("p-a37-55", ISOTRETINOIN, { doseValue: 20 }),
], { "RA37 Fires": false });
test("RA37 suppressed: hysterectomy on record", [
  makePatient("p-a37-hyst", { gender: "female", birthDate: "1991-01-01" }), makeCondition("p-a37-hyst", HYSTERECTOMY_DX), draft("p-a37-hyst", ISOTRETINOIN, { doseValue: 20 }),
], { "RA37 Fires": true, "RA37 Suppressed": true, "RA37 Eligible": false });
test("RA37 covered: pregnancy test ordered today", [
  makePatient("p-a37-cov", { gender: "female", birthDate: "2001-01-01" }), draft("p-a37-cov", ISOTRETINOIN, { doseValue: 20 }), makeServiceReq("p-a37-cov", PREG_TEST),
], { "RA37 Eligible": true, "RA37 Covered By Record": true });

// ---------- 1b fallback lists (A28, A20) ----------
test("1b fallback (A28): primaquine in the draft with a possible pregnancy", [
  makePatient("p-1b-preg", { gender: "female", birthDate: "1996-01-01" }), makeCondition("p-1b-preg", PREGNANT_DX), draft("p-1b-preg", PRIMAQUINE, { doseValue: 15 }),
], { "R1b Pregnancy": true, "R1b Fires": true });
test("1b fallback (A20): loperamide in the draft for a 10-year-old", [
  makePatient("p-1b-child", { birthDate: "2016-06-01" }), draft("p-1b-child", LOPERAMIDE, { doseValue: 2 }),
], { "R1b Child": true, "R1b Fires": true });
test("1b fallback (A20): loperamide for a 30-year-old does not fire", [
  makePatient("p-1b-adult", { birthDate: "1996-01-01" }), draft("p-1b-adult", LOPERAMIDE, { doseValue: 2 }),
], { "R1b Child": false });

// ---------- C15 age cut-off 55 (V ruling 7) ----------
test("RC15 age 56: dyspepsia today fires on the age red flag", [
  makePatient("p-c15-56", { birthDate: "1970-06-01" }), dxToday("p-c15-56", DYSPEPSIA_DX),
], { "Age": 56, "RC15 Fires": true });
test("RC15 age 55: dyspepsia today no longer fires on age alone (was > 50)", [
  makePatient("p-c15-55", { birthDate: "1971-06-01" }), dxToday("p-c15-55", DYSPEPSIA_DX),
], { "Age": 55, "RC15 Fires": false });
test("RC15 age 52: dyspepsia today no longer fires on age alone", [
  makePatient("p-c15-52", { birthDate: "1974-06-01" }), dxToday("p-c15-52", DYSPEPSIA_DX),
], { "Age": 52, "RC15 Fires": false });

// ---------- A8 (V ruling 9) ----------
test("RA8 positive: pneumonia diagnosis, age 70 (the age point)", [
  makePatient("p-a8-age", { birthDate: "1956-01-01" }), dxToday("p-a8-age", PNEUMONIA_DX),
], { "RA8 CRB65 Points": 1, "RA8 Fires": true, "RA8 Suppressed": false, "RA8 Eligible": true, "RA8 Covered By Record": false });
test("RA8 positive: age 40 with BP 85/55", [
  makePatient("p-a8-bp", { birthDate: "1986-01-01" }), dxToday("p-a8-bp", PNEUMONIA_DX), makeBP("p-a8-bp", 85, 55),
], { "Low BP Today": true, "RA8 Fires": true });
test("RA8 positive: age 40 with oxygen saturation 89%", [
  makePatient("p-a8-spo2", { birthDate: "1986-01-01" }), dxToday("p-a8-spo2", PNEUMONIA_DX), makeObs("p-a8-spo2", SPO2, 89, today({ unit: "%" })),
], { "Low SpO2 Today": true, "RA8 Fires": true });
test("RA8 negative: age 40, BP 120/80, saturation 97%", [
  makePatient("p-a8-neg", { birthDate: "1986-01-01" }), dxToday("p-a8-neg", PNEUMONIA_DX), makeBP("p-a8-neg", 120, 80), makeObs("p-a8-neg", SPO2, 97, today({ unit: "%" })),
], { "RA8 CRB65 Points": 0, "RA8 Fires": false });
test("RA8 negative: age 64 is not the age point", [
  makePatient("p-a8-64", { birthDate: "1962-06-01" }), dxToday("p-a8-64", PNEUMONIA_DX),
], { "RA8 CRB65 Points": 0, "RA8 Fires": false });
test("RA8 suppressed: palliative flag", [
  makePatient("p-a8-sup", { birthDate: "1956-01-01" }), dxToday("p-a8-sup", PNEUMONIA_DX), makeCondition("p-a8-sup", PALLIATIVE_DX),
], { "RA8 Fires": true, "RA8 Suppressed": true, "RA8 Eligible": false });
test("RA8 covered: admission ordered today", [
  makePatient("p-a8-cov", { birthDate: "1956-01-01" }), dxToday("p-a8-cov", PNEUMONIA_DX), makeServiceReq("p-a8-cov", ADMISSION),
], { "RA8 Eligible": true, "RA8 Covered By Record": true });

// ---------- A17 (V ruling 7) ----------
test("RA17 positive: first dyspepsia diagnosis today, age 40", [
  makePatient("p-a17-pos", { birthDate: "1986-01-01" }), dxToday("p-a17-pos", DYSPEPSIA_DX),
], { "RA17 Fires": true, "RC15 Fires": false, "RA17 Suppressed": false, "RA17 Eligible": true, "RA17 Covered By Record": false });
test("RA17 negative: dyspepsia diagnosed 100 days ago as well", [
  makePatient("p-a17-rep", { birthDate: "1986-01-01" }), dxToday("p-a17-rep", DYSPEPSIA_DX), makeCondition("p-a17-rep", DYSPEPSIA_DX, { recordedDate: isoDaysAgo(100) }),
], { "Dyspepsia Dx Earlier 12m": true, "RA17 Fires": false });
test("RA17 suppressed: age 60 means C15 fires and owns the case", [
  makePatient("p-a17-c15", { birthDate: "1966-01-01" }), dxToday("p-a17-c15", DYSPEPSIA_DX),
], { "RC15 Fires": true, "RA17 Fires": true, "RA17 Suppressed": true, "RA17 Eligible": false });
test("RA17 suppressed: gastroenterology visit in the last 12 months", [
  makePatient("p-a17-gi", { birthDate: "1986-01-01" }), dxToday("p-a17-gi", DYSPEPSIA_DX), makeEncounter("p-a17-gi", GI_REF, 100),
], { "RA17 Suppressed": true });
test("RA17 covered: endoscopy ordered today", [
  makePatient("p-a17-cov", { birthDate: "1986-01-01" }), dxToday("p-a17-cov", DYSPEPSIA_DX), makeServiceReq("p-a17-cov", ENDO_REF),
], { "RA17 Eligible": true, "RA17 Covered By Record": true });

// ---------- A21 ----------
test("RA21 positive: headache diagnosis today", [
  makePatient("p-a21-pos"), dxToday("p-a21-pos", HEADACHE_DX),
], { "RA21 Fires": true, "RA21 Suppressed": false, "RA21 Eligible": true, "RA21 Covered By Record": false });
test("RA21 suppressed: migraine diagnosed 90 days ago", [
  makePatient("p-a21-mig"), dxToday("p-a21-mig", HEADACHE_DX), makeCondition("p-a21-mig", MIGRAINE_DX, { recordedDate: isoDaysAgo(90) }),
], { "RA21 Fires": true, "Migraine Dx Earlier 12m": true, "RA21 Suppressed": true, "RA21 Eligible": false });
test("RA21 covered: head imaging or neurology ordered today", [
  makePatient("p-a21-cov"), dxToday("p-a21-cov", HEADACHE_DX), makeServiceReq("p-a21-cov", HEAD_ORDER),
], { "RA21 Eligible": true, "RA21 Covered By Record": true });

// ---------- A24 (V ruling 8) ----------
test("RA24 positive: UTI + antibiotic in a man", [
  makePatient("p-a24-man", { gender: "male", birthDate: "1986-01-01" }), dxToday("p-a24-man", UTI_DX), draft("p-a24-man", AMOXICILLIN),
], { "RA24 Fires": true, "RA24 Suppressed": false, "RA24 Eligible": true, "RA24 Covered By Record": false });
test("RA24 negative (V ruling 8): uncomplicated cystitis in a non-pregnant woman aged 30", [
  makePatient("p-a24-f", { gender: "female", birthDate: "1996-01-01" }), dxToday("p-a24-f", UTI_DX), draft("p-a24-f", AMOXICILLIN),
], { "RA24 Complicated": false, "RA24 Recurrent": false, "RA24 Fires": false });
test("RA24 positive: UTI in a woman with diabetes (complicated)", [
  makePatient("p-a24-dm", { gender: "female", birthDate: "1986-01-01" }), dxToday("p-a24-dm", UTI_DX), draft("p-a24-dm", AMOXICILLIN), makeCondition("p-a24-dm", T2DM_DX),
], { "RA24 Complicated": true, "RA24 Fires": true });
test("RA24 positive: UTI in pregnancy", [
  makePatient("p-a24-preg", { gender: "female", birthDate: "1996-01-01" }), dxToday("p-a24-preg", UTI_DX), draft("p-a24-preg", AMOXICILLIN), makeCondition("p-a24-preg", PREGNANT_DX),
], { "RA24 Fires": true });
test("RA24 positive: recurrence (UTI diagnosed 60 days ago)", [
  makePatient("p-a24-rec", { gender: "female", birthDate: "1996-01-01" }), dxToday("p-a24-rec", UTI_DX), draft("p-a24-rec", AMOXICILLIN),
  makeCondition("p-a24-rec", UTI_DX, { recordedDate: isoDaysAgo(60) }),
], { "RA24 Recurrent": true, "RA24 Fires": true });
test("RA24 negative: a urine culture resulted 3 days ago", [
  makePatient("p-a24-cult", { gender: "male", birthDate: "1986-01-01" }), dxToday("p-a24-cult", UTI_DX), draft("p-a24-cult", AMOXICILLIN),
  makeObs("p-a24-cult", URINE_CULTURE, 1, { issued: isoDaysAgo(3) }),
], { "RA24 Culture Resulted 7d": true, "RA24 Fires": false });
test("RA24 covered: urine culture ordered today", [
  makePatient("p-a24-cov", { gender: "male", birthDate: "1986-01-01" }), dxToday("p-a24-cov", UTI_DX), draft("p-a24-cov", AMOXICILLIN), makeServiceReq("p-a24-cov", URINE_CULTURE),
], { "RA24 Eligible": true, "RA24 Covered By Record": true });
test("RA24 suppressed: palliative flag", [
  makePatient("p-a24-sup", { gender: "male", birthDate: "1986-01-01" }), dxToday("p-a24-sup", UTI_DX), draft("p-a24-sup", AMOXICILLIN), makeCondition("p-a24-sup", PALLIATIVE_DX),
], { "RA24 Fires": true, "RA24 Suppressed": true, "RA24 Eligible": false });

// ---------- A31 (V ruling 10) ----------
test("RA31a positive: 60,000 IU weekly in the draft, 25-OH D 45 ng/mL two months ago", [
  makePatient("p-a31a-pos"), makeObs("p-a31a-pos", VITD_LAB, 45, { unit: "ng/mL", issued: isoDaysAgo(60) }), weekly(draft("p-a31a-pos", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "Weekly 60K Vitamin D In Draft": true, "RA31a Fires": true, "RA31a Eligible": true, "RA31b Fires": false });
test("RA31a negative: level 25 ng/mL", [
  makePatient("p-a31a-low"), makeObs("p-a31a-low", VITD_LAB, 25, { unit: "ng/mL", issued: isoDaysAgo(60) }), weekly(draft("p-a31a-low", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": false });
test("RA31a negative: level 45 is older than 6 months", [
  makePatient("p-a31a-old"), makeObs("p-a31a-old", VITD_LAB, 45, { unit: "ng/mL", issued: isoDaysAgo(250) }), weekly(draft("p-a31a-old", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": false });
test("RA31a negative: 60,000 IU with no frequency parsed does not fire", [
  makePatient("p-a31a-nofreq"), makeObs("p-a31a-nofreq", VITD_LAB, 45, { unit: "ng/mL", issued: isoDaysAgo(60) }), draft("p-a31a-nofreq", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" }),
], { "RA31a Fires": false });
test("RA31a negative: no level on record (no 'no level' arm)", [
  makePatient("p-a31a-nolevel"), weekly(draft("p-a31a-nolevel", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": false });
test("RA31b positive: any vitamin D in the draft with level 120 ng/mL", [
  makePatient("p-a31b-pos"), makeObs("p-a31b-pos", VITD_LAB, 120, { unit: "ng/mL", issued: isoDaysAgo(60) }), draft("p-a31b-pos", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": true, "RA31b Suppressed": false, "RA31b Eligible": true });
test("RA31b negative: level 90 ng/mL", [
  makePatient("p-a31b-neg"), makeObs("p-a31b-neg", VITD_LAB, 90, { unit: "ng/mL", issued: isoDaysAgo(60) }), draft("p-a31b-neg", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": false });
test("RA31b resolved: level 120 but no vitamin D in the draft", [
  makePatient("p-a31b-cov"), makeObs("p-a31b-cov", VITD_LAB, 120, { unit: "ng/mL", issued: isoDaysAgo(60) }),
], { "RA31b Fires": false, "RA31b Covered By Record": false });

// ---------- A6 steroid arm (V ruling 13) ----------
test("RA6 positive: acute cough diagnosis + prednisolone in the draft", [
  makePatient("p-a6-pos"), dxToday("p-a6-pos", COUGH_DX), draft("p-a6-pos", PREDNISOLONE, { doseValue: 30 }),
], { "RA6 Fires": true, "RA6 Suppressed": false, "RA6 Eligible": true });
test("RA6 suppressed: asthma on record", [
  makePatient("p-a6-asthma"), dxToday("p-a6-asthma", COUGH_DX), draft("p-a6-asthma", PREDNISOLONE, { doseValue: 30 }), makeCondition("p-a6-asthma", ASTHMA_DX),
], { "RA6 Fires": true, "RA6 Suppressed": true, "RA6 Eligible": false });
test("RA6 negative: pneumonia diagnosed today as well", [
  makePatient("p-a6-pn"), dxToday("p-a6-pn", COUGH_DX), dxToday("p-a6-pn", PNEUMONIA_DX), draft("p-a6-pn", PREDNISOLONE, { doseValue: 30 }),
], { "RA6 Fires": false });
test("RA6 resolved: steroid not in the draft", [
  makePatient("p-a6-cov"), dxToday("p-a6-cov", COUGH_DX),
], { "RA6 Fires": false, "RA6 Covered By Record": false });

// ---------- A30 (V ruling 12) ----------
test("RA30 positive: pregnant woman at a GP consult", [
  makePatient("p-a30-pos", { gender: "female", birthDate: "1996-01-01" }), makeCondition("p-a30-pos", PREGNANT_DX),
], { "RA30 Fires": true, "RA30 Suppressed": false, "RA30 Eligible": true, "RA30 Covered By Record": false });
test("RA30 negative (V ruling 12): obstetrics consult", [
  makePatient("p-a30-obs", { gender: "female", birthDate: "1996-01-01" }), makeCondition("p-a30-obs", PREGNANT_DX),
], { "RA30 Fires": false }, { ConsultSpecialty: "OBG" });
test("RA30 negative: not pregnant", [
  makePatient("p-a30-neg", { gender: "female", birthDate: "1996-01-01" }),
], { "RA30 Fires": false });
test("RA30 covered: obstetric referral today", [
  makePatient("p-a30-cov", { gender: "female", birthDate: "1996-01-01" }), makeCondition("p-a30-cov", PREGNANT_DX), makeServiceReq("p-a30-cov", OBS_REF),
], { "RA30 Eligible": true, "RA30 Covered By Record": true });


// ================= v0.4.1 regression tests (refute of v0.4.0: D1-D6, F1-F5, daily-equivalent Freq) =================
const HCG_QUANT = vsCode("pregnancy-test", /Units\/volume\] in Serum/);
const DENGUE_IGM = vsCode("dengue-test", /IgM Ab \[Presence\] in Serum$/);
const EVEN_DDI_UNSAFE_PREG = vsCode("unsafe-pregnancy");           // stub standing for even-ddi's own list (test only)
const EVEN_DDI_AVOID_U18 = vsCode("avoid-under-18");               // stub standing for even-ddi's own list (test only)
const IGG_AB = { system: "http://loinc.org", code: "111338-0", display: "Dengue virus Ab [Measurement] in Serum" };
const OPEN_WOUND = { system: "http://hl7.org/fhir/sid/icd-10-cm", code: "T14.1", display: "Open wound of unspecified body region" };
const BITE_FOLLOWUP = { system: "http://hl7.org/fhir/sid/icd-10-cm", code: "W54.0XXD", display: "Bitten by dog, subsequent encounter" };
function withFreqPeriod(med, f, per, unit) {
  med.dosageInstruction[0].timing = { repeat: { frequency: f, period: per, periodUnit: unit } };
  return med;
}
function codesOf(slug) { return Object.values(valueSetMap["https://even.in/fhir/ValueSet/" + slug])[0].map((c) => c.code); }

// D1: a positive pregnancy test must not cover A37
test("D1 positive urine hCG 3 days ago + isotretinoin: RA37 fires and 1b Pregnancy fires", [
  makePatient("q-d1", { gender: "female", birthDate: "2001-01-01" }), draft("q-d1", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("q-d1", PREG_TEST, 1, { issued: isoDaysAgo(3), interpretation: "POS" }),
], { "Pregnancy Test Result 7d": false, "RA37 Fires": true, "Possible Pregnancy": true, "R1b Pregnancy": true });
test("D1b serum beta-hCG 5000 flagged H + isotretinoin: RA37 fires, 1b fires", [
  makePatient("q-d1b", { gender: "female", birthDate: "1996-01-01" }), draft("q-d1b", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("q-d1b", HCG_QUANT, 5000, { unit: "m[IU]/mL", issued: isoDaysAgo(2), interpretation: "H" }),
], { "RA37 Fires": true, "R1b Pregnancy": true });
test("D1c quantitative hCG 5000 with no interpretation is positive, not a negative test", [
  makePatient("q-d1c", { gender: "female", birthDate: "1996-01-01" }), draft("q-d1c", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("q-d1c", HCG_QUANT, 5000, { unit: "m[IU]/mL", issued: isoDaysAgo(2) }),
], { "Pregnancy Test Result 7d": false, "RA37 Fires": true, "Possible Pregnancy": true });
test("D1d interpretation NEG 3 days ago covers A37 and is not a pregnancy", [
  makePatient("q-d1d", { gender: "female", birthDate: "2001-01-01" }), draft("q-d1d", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("q-d1d", PREG_TEST, 1, { issued: isoDaysAgo(3), interpretation: "NEG" }),
], { "Pregnancy Test Result 7d": true, "RA37 Fires": false, "Possible Pregnancy": false });
test("D1e a positive hCG 100 days ago is not a possible pregnancy now", [
  makePatient("q-d1e", { gender: "female", birthDate: "2001-01-01" }),
  makeObs("q-d1e", PREG_TEST, 1, { issued: isoDaysAgo(100), interpretation: "POS" }),
], { "Possible Pregnancy": false });

// D2: only the most recent LMP counts
test("D2 latest LMP 12 days ago, older LMP 70 days ago: not pregnant, RA30 silent", [
  makePatient("q-d2", { gender: "female", birthDate: "1994-01-01" }), makeLMP("q-d2", 70), makeLMP("q-d2", 12),
], { "Possible Pregnancy": false, "RA30 Fires": false });
test("D2b same woman, nitrofurantoin for cystitis: RA25 pregnancy arm silent", [
  makePatient("q-d2b", { gender: "female", birthDate: "1994-01-01" }), makeLMP("q-d2b", 70), makeLMP("q-d2b", 12),
  dxToday("q-d2b", UTI_DX), draft("q-d2b", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Pregnancy": false, "RA25 Fires": false });
test("D2c only LMP is 60 days ago: still a possible pregnancy", [
  makePatient("q-d2c", { gender: "female", birthDate: "1994-01-01" }), makeLMP("q-d2c", 60),
], { "Possible Pregnancy": true });

// D3: vitamin D by unit
test("D3 40 nmol/L (16 ng/mL) + 60K weekly: RA31a silent", [
  makePatient("q-d3"), makeObs("q-d3", VITD_LAB, 40, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  weekly(draft("q-d3", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": false });
test("D3b 150 nmol/L (60 ng/mL) + vitamin D: RA31b silent", [
  makePatient("q-d3b"), makeObs("q-d3b", VITD_LAB, 150, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  draft("q-d3b", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": false });
test("D3c 100 nmol/L (40 ng/mL) + 60K weekly: RA31a fires after conversion", [
  makePatient("q-d3c"), makeObs("q-d3c", VITD_LAB, 100, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  weekly(draft("q-d3c", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": true });
test("D3d 300 nmol/L (120 ng/mL) + vitamin D: RA31b fires after conversion", [
  makePatient("q-d3d"), makeObs("q-d3d", VITD_LAB, 300, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  draft("q-d3d", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": true });
test("D3e any other unit fails closed (ug/dL 120)", [
  makePatient("q-d3e"), makeObs("q-d3e", VITD_LAB, 120, { unit: "ug/dL", issued: isoDaysAgo(30) }),
  draft("q-d3e", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": false });

// D4 and F2: animal bite
test("D4 open wound T14.1 alone: RA16 silent", [
  makePatient("q-d4"), dxToday("q-d4", OPEN_WOUND),
], { "RA16 Fires": false });
test("F2 subsequent-encounter dog bite code (W54.0XXD) no longer fires RA16", [
  makePatient("q-f2"), dxToday("q-f2", BITE_FOLLOWUP),
], { "RA16 Fires": false });

// D5: platelets by unit
test("D5 platelets 1.5 x 10*5/uL (1.5 lakh) do not fire A3", [
  makePatient("q-d5", { birthDate: "1990-01-01" }), dxToday("q-d5", DENGUE_DX), makeObs("q-d5", PLATELETS, 1.5, { unit: "10*5/uL", issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": false, "RA3 Fires": false });
test("D5b platelets 0.45 x 10*5/uL (45,000) fire A3", [
  makePatient("q-d5b", { birthDate: "1990-01-01" }), dxToday("q-d5b", DENGUE_DX), makeObs("q-d5b", PLATELETS, 0.45, { unit: "10*5/uL", issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": true, "RA3 Fires": true });
test("D5c platelets 150 x 10*3/uL do not fire", [
  makePatient("q-d5c", { birthDate: "1990-01-01" }), dxToday("q-d5c", DENGUE_DX), makeObs("q-d5c", PLATELETS, 150, { unit: "10*3/uL", issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": false });
test("D5d platelets 45000 with no unit fails closed", [
  makePatient("q-d5d", { birthDate: "1990-01-01" }), dxToday("q-d5d", DENGUE_DX), makeObs("q-d5d", PLATELETS, 45000, { issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": false });

// D6: dengue antibody codes
test("D6 old IgG-inclusive antibody result (111338-0, H) no longer counts as dengue today", [
  makePatient("q-d6", { birthDate: "1990-01-01" }), dxToday("q-d6", FEVER_DX),
  makeObs("q-d6", IGG_AB, 40, { unit: "U/mL", issued: isoDaysAgo(5), interpretation: "H" }), draft("q-d6", IBUPROFEN, { doseValue: 400 }),
], { "Dengue Today": false, "RA2 Fires": false });
test("D6b dengue IgM positive 5 days ago counts as dengue today", [
  makePatient("q-d6b", { birthDate: "1990-01-01" }), makeObs("q-d6b", DENGUE_IGM, 1, { issued: isoDaysAgo(5), interpretation: "POS" }),
], { "Dengue Today": true, "RA1 Fires": true });

// F1: dengue diagnosis in the last 10 days
test("F1 dengue diagnosed 3 days ago, ibuprofen today: RA2 fires", [
  makePatient("q-f1", { birthDate: "1990-01-01" }), makeCondition("q-f1", DENGUE_DX, { recordedDate: isoDaysAgo(3) }), draft("q-f1", IBUPROFEN, { doseValue: 400 }),
], { "Dengue Today": false, "Dengue For A2": true, "RA2 Fires": true, "RA1 Fires": false, "RA3 Fires": false });
test("F1b dengue diagnosed 12 days ago: A2 silent", [
  makePatient("q-f1b", { birthDate: "1990-01-01" }), makeCondition("q-f1b", DENGUE_DX, { recordedDate: isoDaysAgo(12) }), draft("q-f1b", IBUPROFEN, { doseValue: 400 }),
], { "Dengue Today": false, "Dengue For A2": false, "RA2 Fires": false });

// F2, F3, F4: value set content
// F2/F3/F4, D3, D4, D6 value-set content: a defect here stops the run at load time.
{
  const bad = [];
  for (const c of codesOf("animal-bite")) { if (/^[WT]\d\d\.\w*[DS]$/.test(c) || ["T14.1", "W54.1", "W55.89XA"].includes(c)) bad.push("animal-bite " + c); }
  for (const c of ["J20.0", "J20.1", "J20.2"]) if (codesOf("viral-urti").includes(c)) bad.push("viral-urti " + c);
  if (codesOf("fever-dx").includes("R50.83")) bad.push("fever-dx R50.83");
  if (codesOf("vitamin-d-25oh").includes("14635-7")) bad.push("vitamin-d-25oh 14635-7");
  for (const c of ["111338-0", "104595-4"]) if (codesOf("dengue-test").includes(c)) bad.push("dengue-test " + c);
  if (bad.length) throw new Error("value-set clean-up failed: " + bad.join(", "));
  console.log("Value-set clean-up check: clean (animal-bite, viral-urti, fever-dx, vitamin-d-25oh, dengue-test)");
}

// F5: the fallback lists are unioned with even-ddi's lists
test("F5 even-ddi's own unsafe-in-pregnancy list still works beside the Lemma fallback", [
  makePatient("q-f5a", { gender: "female", birthDate: "1996-01-01" }), makeCondition("q-f5a", PREGNANT_DX), draft("q-f5a", EVEN_DDI_UNSAFE_PREG, { doseValue: 10 }),
], { "R1b Pregnancy": true });
test("F5b Lemma fallback pregnancy list also fires (primaquine)", [
  makePatient("q-f5b", { gender: "female", birthDate: "1996-01-01" }), makeCondition("q-f5b", PREGNANT_DX), draft("q-f5b", PRIMAQUINE, { doseValue: 15 }),
], { "R1b Pregnancy": true });
test("F5c even-ddi's own avoid-under-18 list works beside the Lemma fallback", [
  makePatient("q-f5c", { birthDate: "2016-06-01" }), draft("q-f5c", EVEN_DDI_AVOID_U18, { doseValue: 2 }),
], { "R1b Child": true });
test("F5d Lemma fallback avoid-under-18 (loperamide) also fires", [
  makePatient("q-f5d", { birthDate: "2016-06-01" }), draft("q-f5d", LOPERAMIDE, { doseValue: 2 }),
], { "R1b Child": true });

// Freq: daily-equivalent
function rc9Case(pid, f1, p1, u1, f2, p2, u2) {
  return [
    makePatient(pid), makeCondition(pid, T2DM_DX),
    makeObs(pid, EGFR_LOINC, 52, { issued: isoDaysAgo(20) }), makeObs(pid, UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
    withFreqPeriod(makeMedReq(pid, METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }), f1, p1, u1),
    withFreqPeriod(makeMedReq(pid, METFORMIN, { status: "active", authoredOn: isoDaysAgo(30), doseValue: 500 }), f2, p2, u2),
  ];
}
test("Freq: once daily then once weekly of the same drug differ (change, RC9 suppressed)", rc9Case("q-fq1", 1, 1, "d", 1, 1, "wk"), { "RC9 Suppressed": true });
test("Freq: once daily and seven per week are the same regimen (no change)", rc9Case("q-fq2", 1, 1, "d", 7, 1, "wk"), { "RC9 Suppressed": false });
test("Freq: twice daily and once every 12 hours are the same regimen", rc9Case("q-fq3", 2, 1, "d", 1, 12, "h"), { "RC9 Suppressed": false });
test("Freq: once every 2 days vs once daily differ", rc9Case("q-fq4", 1, 2, "d", 1, 1, "d"), { "RC9 Suppressed": true });
test("Freq: unknown period unit is not evidence of a change", rc9Case("q-fq5", 1, 1, "d", 1, 1, "min"), { "RC9 Suppressed": false });


// ================= v0.4.2 regression tests (second refute of v0.4.1: N1, N3, N5, G1-G3; probes moved in from probes_refute_v041.js) =================
const UCUM = "http://unitsofmeasure.org";
const HCG_URINE = vsCode("pregnancy-test", /Urine/);
const HCG_SERUM = vsCode("pregnancy-test", /^Choriogonadotropin \[Units\/volume\] in Serum or Plasma$/);
const PREG_STUB = firstCodeByUrl["https://even.in/fhir/ValueSet/unsafe-pregnancy"];
const U18_STUB = firstCodeByUrl["https://even.in/fhir/ValueSet/avoid-under-18"];
function timing(med, rep) { med.dosageInstruction[0].timing = { repeat: rep }; return med; }
function qty(obs, q) { obs.valueQuantity = Object.assign({ system: UCUM }, q); return obs; }
function rc9(pid, rep1, rep2) {
  return [
    makePatient(pid), makeCondition(pid, T2DM_DX),
    makeObs(pid, EGFR_LOINC, 52, { issued: isoDaysAgo(20) }), makeObs(pid, UACR_LOINC, 45, { issued: isoDaysAgo(20) }),
    timing(makeMedReq(pid, METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }), rep1),
    timing(makeMedReq(pid, METFORMIN, { status: "active", authoredOn: isoDaysAgo(30), doseValue: 500 }), rep2),
  ];
}
const F = (pid, extra) => makePatient(pid, Object.assign({ gender: "female", birthDate: "1996-01-01" }, extra || {}));

// N1 Freq: the v0.4.0 contract was "frequency per 1 day"; an adapter that sends frequency only (no period/periodUnit) now gets null.
test("N1 Freq: OD -> BD sent as frequency only (no period, no periodUnit) is a change (RC9 suppressed)",
  rc9("r-n1", { frequency: 1 }, { frequency: 2 }), { "RC9 Suppressed": true });
test("N1b Freq: OD -> BD with period 1 but no periodUnit is a change",
  rc9("r-n1b", { frequency: 1, period: 1 }, { frequency: 2, period: 1 }), { "RC9 Suppressed": true });
test("INFO Freq: TDS (3/d) vs 1 per 8 h is the same regimen",
  rc9("r-n1c", { frequency: 3, period: 1, periodUnit: "d" }, { frequency: 1, period: 8, periodUnit: "h" }), { "RC9 Suppressed": false });

// N2 hCG comparator: "<5 mIU/mL" is the usual negative report. FHIRHelpers.ToQuantity raises an Error on any comparator.
test("N2 RA37: hCG '<5 m[IU]/mL' NEG 3 days ago + isotretinoin -> evaluates, covered (no ERROR)", [
  F("r-n2"), draft("r-n2", ISOTRETINOIN, { doseValue: 20 }),
  qty(makeObs("r-n2", HCG_SERUM, 5, { issued: isoDaysAgo(3), interpretation: "NEG" }), { value: 5, comparator: "<", unit: "m[IU]/mL", code: "m[IU]/mL" }),
], { "Pregnancy Test Result 7d": true, "RA37 Fires": false });
test("N2b any female: old hCG '<5' 60 days ago, no retinoid -> library still evaluates (Possible Pregnancy false)", [
  F("r-n2b"), qty(makeObs("r-n2b", HCG_SERUM, 5, { issued: isoDaysAgo(60), interpretation: "NEG" }), { value: 5, comparator: "<", unit: "m[IU]/mL", code: "m[IU]/mL" }),
], { "Possible Pregnancy": false, "RA30 Fires": false });

// N3 latest hCG wins (same principle as D2 for LMP): positive 60 d ago, negative 2 d ago (pregnancy ended).
test("N3 Possible Pregnancy: positive hCG 60 d ago, negative hCG 2 d ago -> not pregnant; RA37 covered", [
  F("r-n3"), draft("r-n3", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("r-n3", HCG_URINE, 1, { issued: isoDaysAgo(60), interpretation: "POS" }),
  makeObs("r-n3", HCG_URINE, 0, { issued: isoDaysAgo(2), interpretation: "NEG" }),
], { "Possible Pregnancy": false, "R1b Pregnancy": false, "RA37 Fires": false });
test("N3b Possible Pregnancy: positive hCG 80 d ago, latest LMP 10 d ago -> not pregnant (RA30 silent)", [
  F("r-n3b"), makeObs("r-n3b", HCG_URINE, 1, { issued: isoDaysAgo(80), interpretation: "POS" }), makeLMP("r-n3b", 10),
], { "Possible Pregnancy": false, "RA30 Fires": false });
test("N4 male with raised hCG (tumour marker) -> not pregnant", [
  makePatient("r-n4", { gender: "male", birthDate: "1990-01-01" }),
  makeObs("r-n4", HCG_SERUM, 800, { unit: "m[IU]/mL", issued: isoDaysAgo(5), interpretation: "H" }),
], { "Possible Pregnancy": false, "RA30 Fires": false });
test("G3 female 62 with raised hCG -> NOT Possible Pregnancy (age band 10-55)", [
  F("r-n4b", { birthDate: "1964-01-01" }), makeObs("r-n4b", HCG_SERUM, 800, { unit: "m[IU]/mL", issued: isoDaysAgo(5), interpretation: "H" }),
], { "Possible Pregnancy": false });

// N5 hCG unit: the negative cut-off "< 5" ignores the unit. 0.1 IU/mL = 100 IU/L (positive).
test("N5 RA37: hCG 0.1 [IU]/mL (=100 IU/L), no interpretation -> not a negative test; RA37 fires", [
  F("r-n5"), draft("r-n5", ISOTRETINOIN, { doseValue: 20 }),
  qty(makeObs("r-n5", HCG_SERUM, 0.1, { issued: isoDaysAgo(2) }), { value: 0.1, unit: "[IU]/mL", code: "[IU]/mL" }),
], { "Pregnancy Test Result 7d": false, "RA37 Fires": true });
test("G3 qualitative positive as valueCodeableConcept, no interpretation -> RA37 fires and Possible Pregnancy", [
  F("r-n5b"), draft("r-n5b", ISOTRETINOIN, { doseValue: 20 }),
  (() => { const o = makeObs("r-n5b", HCG_URINE, 0, { issued: isoDaysAgo(2) }); delete o.valueQuantity;
    o.valueCodeableConcept = { coding: [{ system: "http://snomed.info/sct", code: "10828004", display: "Positive" }] }; return o; })(),
], { "RA37 Fires": true, "Possible Pregnancy": true });

// N6 platelet unit gate
test("INFO RA3: 30 x 10*3/uL (code UCUM, display unit differs) -> low", [
  makePatient("r-n6", { birthDate: "1990-01-01" }), dxToday("r-n6", DENGUE_DX),
  qty(makeObs("r-n6", PLATELETS, 30, { issued: isoDaysAgo(1) }), { value: 30, unit: "x10^3/uL", code: "10*3/uL" }),
], { "RA3 Low Platelets": true });
test("G2 RA3: 30 x 10*9/L (SI, = 30,000/uL) -> low platelets", [
  makePatient("r-n6b", { birthDate: "1990-01-01" }), dxToday("r-n6b", DENGUE_DX),
  makeObs("r-n6b", PLATELETS, 30, { unit: "10*9/L", issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": true });
test("INFO RA3: 30000 with no unit -> silent (v0.4.0 fired)", [
  makePatient("r-n6c", { birthDate: "1990-01-01" }), dxToday("r-n6c", DENGUE_DX),
  makeObs("r-n6c", PLATELETS, 30000, { issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": false });

// N7 vitamin D unit gate
test("N7 RA31a: 40 ng/mL + 60K weekly -> fires (regression)", [
  makePatient("r-n7"), makeObs("r-n7", VITD_LAB, 40, { unit: "ng/mL", issued: isoDaysAgo(30) }),
  weekly(draft("r-n7", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": true });
test("N7b RA31b: 260 nmol/L (= 104 ng/mL) -> toxicity arm fires", [
  makePatient("r-n7b"), makeObs("r-n7b", VITD_LAB, 260, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  draft("r-n7b", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": true });
test("INFO RA31b: 120 'ng/ml' (lower-case l) -> silent (exact string match)", [
  makePatient("r-n7c"), makeObs("r-n7c", VITD_LAB, 120, { unit: "ng/ml", issued: isoDaysAgo(30) }),
  draft("r-n7c", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": false });

// N8 dengue IgM and the F1 window
test("N8 RA2: dengue IgM POS 5 days ago, fever today, ibuprofen -> fires", [
  makePatient("r-n8", { birthDate: "1990-01-01" }), dxToday("r-n8", FEVER_DX),
  makeObs("r-n8", DENGUE_IGM, 1, { issued: isoDaysAgo(5), interpretation: "POS" }), draft("r-n8", IBUPROFEN, { doseValue: 400 }),
], { "Dengue Today": true, "RA2 Fires": true });
test("N8b RA2: dengue dx 5 days ago marked refuted (verificationStatus) -> silent", [
  makePatient("r-n8b", { birthDate: "1990-01-01" }),
  (() => { const c = makeCondition("r-n8b", DENGUE_DX, { recordedDate: isoDaysAgo(5) });
    c.verificationStatus = { coding: [{ system: "http://terminology.hl7.org/CodeSystem/condition-ver-status", code: "refuted" }] }; return c; })(),
  draft("r-n8b", IBUPROFEN, { doseValue: 400 }),
], { "RA2 Fires": false });
test("INFO RA2: dengue dx 11 days ago -> silent; A1/A3 unchanged", [
  makePatient("r-n8c", { birthDate: "1990-01-01" }), makeCondition("r-n8c", DENGUE_DX, { recordedDate: isoDaysAgo(11) }),
  draft("r-n8c", IBUPROFEN, { doseValue: 400 }),
], { "RA2 Fires": false, "Dengue Today": false });

// N9 fallback union: both the even-ddi list and the Lemma fallback list feed 1b
test("N9 R1b Pregnancy: even-ddi list drug (stub) with pregnancy dx -> fires", [
  F("r-n9"), makeCondition("r-n9", PREGNANT_DX), draft("r-n9", PREG_STUB),
], { "R1b Pregnancy": true });
test("N9b R1b Pregnancy: fallback drug (primaquine) with pregnancy dx -> fires", [
  F("r-n9b"), makeCondition("r-n9b", PREGNANT_DX), draft("r-n9b", PRIMAQUINE, { doseValue: 15 }),
], { "R1b Pregnancy": true });
test("N9c R1b Child: even-ddi under-18 drug (stub) at 10 -> fires; loperamide at 10 -> fires", [
  makePatient("r-n9c", { birthDate: "2016-06-01" }), draft("r-n9c", U18_STUB), draft("r-n9c", LOPERAMIDE, { doseValue: 2 }),
], { "R1b Child": true });
test("N9d R1b Pregnancy: fallback drug, not pregnant (LMP 12 d) -> silent", [
  F("r-n9d"), makeLMP("r-n9d", 12), draft("r-n9d", PRIMAQUINE, { doseValue: 15 }),
], { "R1b Pregnancy": false });

// v0.4.2 additions
test("N1 Freq: period 1 d vs frequency-only same drug -> same regimen (no change)",
  rc9("r-n1d", { frequency: 2 }, { frequency: 2, period: 1, periodUnit: "d" }), { "RC9 Suppressed": false });
test("N3 latest hCG only: positive 60 d ago, then positive 2 d ago -> pregnant", [
  F("r-n3c"), makeObs("r-n3c", HCG_URINE, 1, { issued: isoDaysAgo(60), interpretation: "POS" }), makeObs("r-n3c", HCG_URINE, 1, { issued: isoDaysAgo(2), interpretation: "POS" }),
], { "Possible Pregnancy": true });
test("N3 hCG positive 20 d ago, LMP 40 d ago (older than the test) -> pregnant", [
  F("r-n3d"), makeObs("r-n3d", HCG_URINE, 1, { issued: isoDaysAgo(20), interpretation: "POS" }), makeLMP("r-n3d", 40),
], { "Possible Pregnancy": true });
test("N3 hCG positive 100 d ago -> out of the window, not pregnant", [
  F("r-n3e"), makeObs("r-n3e", HCG_URINE, 1, { issued: isoDaysAgo(100), interpretation: "POS" }),
], { "Possible Pregnancy": false });
test("G3 hCG positive, girl aged 9 -> arm off", [
  F("r-g3a", { birthDate: birthDaysAgo(9 * 365 + 100) }), makeObs("r-g3a", HCG_URINE, 1, { issued: isoDaysAgo(5), interpretation: "POS" }),
], { "Possible Pregnancy": false });
test("G3 hCG positive, girl aged 12 -> Possible Pregnancy", [
  F("r-g3b", { birthDate: birthDaysAgo(12 * 365 + 100) }), makeObs("r-g3b", HCG_URINE, 1, { issued: isoDaysAgo(5), interpretation: "POS" }),
], { "Possible Pregnancy": true });
test("N5 hCG 3 m[IU]/mL, no interpretation -> negative, covers RA37", [
  F("r-n5c"), draft("r-n5c", ISOTRETINOIN, { doseValue: 20 }),
  qty(makeObs("r-n5c", HCG_SERUM, 3, { issued: isoDaysAgo(2) }), { value: 3, unit: "m[IU]/mL", code: "m[IU]/mL" }),
], { "Pregnancy Test Result 7d": true, "RA37 Fires": false });
test("N5 hCG 3 [IU]/L, no interpretation -> negative (equivalent unit)", [
  F("r-n5d"), draft("r-n5d", ISOTRETINOIN, { doseValue: 20 }),
  qty(makeObs("r-n5d", HCG_SERUM, 3, { issued: isoDaysAgo(2) }), { value: 3, unit: "[IU]/L", code: "[IU]/L" }),
], { "Pregnancy Test Result 7d": true, "RA37 Fires": false });
test("N5 hCG 3 with no unit, no interpretation -> not negative; RA37 fires", [
  F("r-n5e"), draft("r-n5e", ISOTRETINOIN, { doseValue: 20 }), makeObs("r-n5e", HCG_SERUM, 3, { issued: isoDaysAgo(2) }),
], { "Pregnancy Test Result 7d": false, "RA37 Fires": true });
test("N5 hCG 3 [IU]/mL (other unit) with interpretation NEG -> negative", [
  F("r-n5f"), draft("r-n5f", ISOTRETINOIN, { doseValue: 20 }),
  qty(makeObs("r-n5f", HCG_SERUM, 3, { issued: isoDaysAgo(2), interpretation: "NEG" }), { value: 3, unit: "[IU]/mL", code: "[IU]/mL" }),
], { "Pregnancy Test Result 7d": true });
test("N5 hCG 800 m[IU]/mL, no interpretation -> positive, Possible Pregnancy", [
  F("r-n5g"), qty(makeObs("r-n5g", HCG_SERUM, 800, { issued: isoDaysAgo(2) }), { value: 800, unit: "m[IU]/mL", code: "m[IU]/mL" }),
], { "Possible Pregnancy": true });

// G1: refuted and entered-in-error conditions are ignored everywhere
function withVer(c, code) { c.verificationStatus = { coding: [{ system: "http://terminology.hl7.org/CodeSystem/condition-ver-status", code }] }; return c; }
test("G1 Diagnosed Today: refuted viral URTI diagnosis today -> R1j Viral Diagnosis Today false", [
  makePatient("r-g1a", { birthDate: "1990-01-01" }), withVer(dxToday("r-g1a", FEVER_DX), "refuted"),
], { "R1j Viral Diagnosis Today": false });
test("G1 Diagnosed Today: entered-in-error fever dx today -> ignored", [
  makePatient("r-g1b", { birthDate: "1990-01-01" }), withVer(dxToday("r-g1b", FEVER_DX), "entered-in-error"),
], { "R1j Viral Diagnosis Today": false });
test("G1 confirmed dx still counts", [
  makePatient("r-g1c", { birthDate: "1990-01-01" }), withVer(dxToday("r-g1c", FEVER_DX), "confirmed"),
], { "R1j Viral Diagnosis Today": true });
test("G1 Dengue Dx Last 10d: entered-in-error dengue dx 3 days ago -> false", [
  makePatient("r-g1d", { birthDate: "1990-01-01" }),
  withVer(makeCondition("r-g1d", DENGUE_DX, { recordedDate: isoDaysAgo(3) }), "entered-in-error"),
], { "Dengue Dx Last 10d": false });
test("G1 Active: refuted pregnancy dx -> not Possible Pregnancy", [
  F("r-g1e"), withVer(makeCondition("r-g1e", PREGNANT_DX), "refuted"),
], { "Possible Pregnancy": false });
test("G1 Active: refuted hypertension dx -> no Has Hypertension Dx", [
  makePatient("r-g1f", { birthDate: "1960-01-01" }), withVer(makeCondition("r-g1f", HTN_DX), "refuted"),
], { "Has Hypertension Dx": false });


// ================= v0.5.0 tests (ADA 2027 Section 9; V rulings 19 Dec 2026) =================
const GLP1 = vsCode("glp1ra", /semaglutide/);
const TIRZ = vsCode("glp1ra", /tirzepatide/);
const DPP4 = vsCode("dpp4i", /sitagliptin/);
const DPP4_TENE = vsCode("dpp4i", /Teneligliptin/);
const SAXA = vsCode("dpp4i-hf-risk", /saxagliptin/);
const PIO = vsCode("pioglitazone");
const GLIBEN = vsCode("glibenclamide");
const GLICLAZIDE = vsCode("sulfonylurea", /gliclazide/);
const GLIMEP = vsCode("sulfonylurea", /glimepiride/);
const INSULIN = vsCode("insulin", /glargine/);
const GLUCAGON = vsCode("glucagon");
const HF_ANY_DX = vsCode("heart-failure");
const GLUCOSE_CODE = vsCode("glucose");
const ENDO_VS = vsCode("endocrinology");
const IM_VS = vsCode("internal-medicine");
const SURG_VS = vsCode("surgery");
const intent = (pid, val) => ({ resourceType: "Observation", id: nextId("intent"), status: "final",
  code: { coding: [{ system: "http://loinc.org", code: "86645-9" }] }, subject: { reference: "Patient/" + pid }, issued: TODAY_IN_CONSULT, ...val });
const yesAns = { valueCodeableConcept: { coding: [{ system: "http://loinc.org", code: "LA33-6" }] } };
const noAns = { valueCodeableConcept: { coding: [{ system: "http://loinc.org", code: "LA32-8" }] } };
const stopped = (pid, c, o) => makeMedReq(pid, c, Object.assign({ status: "stopped", authoredOn: TODAY_IN_CONSULT }, o || {}));
const cur = (pid, c, o) => makeMedReq(pid, c, Object.assign({ status: "active", authoredOn: isoDaysAgo(150) }, o || {}));
const T2 = (pid, extra) => makePatient(pid, extra || {});
const a1c = (pid, v, days) => makeObs(pid, HBA1C_LOINC, v, { unit: "%", issued: isoDaysAgo(days || 10) });
const egfr = (pid, v, days) => makeObs(pid, EGFR_LOINC, v, { issued: isoDaysAgo(days || 20) });
const gluc = (pid, v, days) => makeObs(pid, GLUCOSE_CODE, v, { unit: "mg/dL", issued: isoDaysAgo(days || 3) });
const OLD = "1956-01-01";   // age 70

// ---- C9: confirmed CKD (V ruling 2) and GLP-1 RA does not stop it (V ruling 3)
test("v050 C9 single eGFR 52, no dx, no UACR -> not CKD for C9, no fire", [T2("c9a"), makeCondition("c9a", T2DM_DX), egfr("c9a", 52)], { "Confirmed CKD For C9": false, "RC9 Fires": false });
test("v050 C9 two eGFR under 60, 130 days apart -> fires", [T2("c9b"), makeCondition("c9b", T2DM_DX), egfr("c9b", 52, 20), egfr("c9b", 55, 150)], { "Confirmed Low eGFR": true, "RC9 Fires": true });
test("v050 C9 two eGFR under 60, 30 days apart -> not confirmed", [T2("c9c"), makeCondition("c9c", T2DM_DX), egfr("c9c", 52, 20), egfr("c9c", 55, 50)], { "Confirmed Low eGFR": false, "RC9 Fires": false });
test("v050 C9 N18 diagnosis + eGFR 52 -> fires", [T2("c9d"), makeCondition("c9d", T2DM_DX), makeCondition("c9d", CKD_DX), egfr("c9d", 52)], { "RC9 Fires": true });
test("v050 C9 UACR 25 with eGFR 70 -> fires", [T2("c9e"), makeCondition("c9e", T2DM_DX), egfr("c9e", 70), makeObs("c9e", UACR_LOINC, 25, { issued: isoDaysAgo(20) })], { "RC9 Fires": true });
test("v050 C9 eGFR floor kept: confirmed low eGFR but latest 15 -> no fire", [T2("c9f"), makeCondition("c9f", T2DM_DX), egfr("c9f", 15, 20), egfr("c9f", 40, 150)], { "RC9 Fires": false });
test("v050 C9 keeps firing on a GLP-1 RA (V ruling 3)", [T2("c9g"), makeCondition("c9g", T2DM_DX), egfr("c9g", 52), makeObs("c9g", UACR_LOINC, 45, { issued: isoDaysAgo(20) }), cur("c9g", GLP1)], { "RC9 Fires": true, "RC9 Eligible": true });

// ---- 5d covered-by-record fix (audit A1) and D11
function lowOn(pid, med, extra) { return [T2(pid), gluc(pid, 60), med].concat(extra || []); }
test("v050 5d fires on a low glucose with a current SU", lowOn("d5a", cur("d5a", GLICLAZIDE, { doseValue: 80 })), { "R5d Fires": true, "R5d Covered By Record": false, "R5d Open": true });
test("v050 5d NOT covered by a new SU in the draft", lowOn("d5b", cur("d5b", GLICLAZIDE, { doseValue: 80 }), [draft("d5b", GLIMEP, { doseValue: 2 })]), { "R5d Covered By Record": false });
test("v050 5d NOT covered by an up-titrated SU (80 -> 160)", lowOn("d5c", cur("d5c", GLICLAZIDE, { doseValue: 80 }), [draft("d5c", GLICLAZIDE, { doseValue: 160 })]), { "R5d Covered By Record": false, "R5d Open": true });
test("v050 5d covered by a lowered SU dose (80 -> 40)", lowOn("d5d", cur("d5d", GLICLAZIDE, { doseValue: 80 }), [draft("d5d", GLICLAZIDE, { doseValue: 40 })]), { "R5d Covered By Record": true, "R5d Open": false });
test("v050 5d covered by lower daily frequency (BD -> OD, same dose)", lowOn("d5e", withFreq(cur("d5e", GLICLAZIDE, { doseValue: 80 }), 2), [withFreq(draft("d5e", GLICLAZIDE, { doseValue: 80 }), 1)]), { "R5d Covered By Record": true });
test("v050 5d NOT covered by higher daily frequency (OD -> BD)", lowOn("d5f", withFreq(cur("d5f", GLICLAZIDE, { doseValue: 80 }), 1), [withFreq(draft("d5f", GLICLAZIDE, { doseValue: 80 }), 2)]), { "R5d Covered By Record": false });
test("v050 5d covered by a stop of the SU today", lowOn("d5g", cur("d5g", GLICLAZIDE, { doseValue: 80 }), [stopped("d5g", GLICLAZIDE)]), { "R5d Covered By Record": true });
test("v050 5d covered when SU stopped and metformin started (swap)", lowOn("d5h", cur("d5h", GLICLAZIDE), [stopped("d5h", GLICLAZIDE), draft("d5h", METFORMIN)]), { "R5d Covered By Record": true });
test("v050 5d NOT covered by metformin simply added", lowOn("d5i", cur("d5i", GLICLAZIDE), [draft("d5i", METFORMIN)]), { "R5d Covered By Record": false });
test("v050 5d dose unknown on both sides is not a fall", lowOn("d5j", cur("d5j", GLICLAZIDE), [draft("d5j", GLICLAZIDE)]), { "R5d Covered By Record": false });
const lvl2 = (pid, med, extra) => [T2(pid), gluc(pid, 50), med].concat(extra || []);
test("v050 D11 fires: glucose 50, current insulin, no glucagon", lvl2("d11a", cur("d11a", INSULIN)), { "R5d Is Level 2": true, "RD11 Fires": true, "RD11 Eligible": true, "RD11 Covered By Record": false });
test("v050 D11 covered: glucagon in the draft", lvl2("d11b", cur("d11b", INSULIN), [draft("d11b", GLUCAGON)]), { "RD11 Fires": true, "RD11 Covered By Record": true });
test("v050 D11 negative: glucagon prescribed 12 months ago", lvl2("d11c", cur("d11c", INSULIN), [makeMedReq("d11c", GLUCAGON, { status: "completed", authoredOn: isoDaysAgo(300) })]), { "RD11 Fires": false });
test("v050 D11 negative: glucose 60 (level 1 only)", lowOn("d11d", cur("d11d", INSULIN)), { "R5d Is Level 2": false, "RD11 Fires": false });
test("v050 D11 negative: level 2 on an SU, not insulin", lvl2("d11e", cur("d11e", GLICLAZIDE)), { "RD11 Fires": false });

// ---- D1
const d1p = (pid, extra) => [T2(pid), makeCondition(pid, T2DM_DX)].concat(extra || []);
test("v050 D1 fires: T2D + CVD, no SGLT2i or GLP-1 RA, any HbA1c", d1p("d1a", [makeCondition("d1a", CVD_DX), a1c("d1a", 6.2)]), { "RD1 Fires": true, "RD1 Suppressed": false, "RD1 Eligible": true });
test("v050 D1 fires: T2D + heart failure (any EF)", d1p("d1b", [makeCondition("d1b", HF_ANY_DX)]), { "RD1 Fires": true, "RD1 Eligible": true });
test("v050 D1 negative: T2D only", d1p("d1c"), { "RD1 Fires": false });
test("v050 D1 negative: CVD without diabetes", [T2("d1d"), makeCondition("d1d", CVD_DX)], { "RD1 Fires": false });
test("v050 D1 negative: on an SGLT2i", d1p("d1e", [makeCondition("d1e", CVD_DX), cur("d1e", SGLT2I)]), { "RD1 Fires": false });
test("v050 D1 negative: on tirzepatide", d1p("d1f", [makeCondition("d1f", CVD_DX), cur("d1f", TIRZ)]), { "RD1 Fires": false });
test("v050 D1 suppressed by an endocrinology visit in 12 months", d1p("d1g", [makeCondition("d1g", CVD_DX), makeEncounter("d1g", ENDO_VS, 100)]), { "RD1 Fires": true, "RD1 Suppressed": true, "RD1 Eligible": false });
test("v050 D1 suppressed by an internal medicine visit in 12 months", d1p("d1h", [makeCondition("d1h", CVD_DX), makeEncounter("d1h", IM_VS, 100)]), { "RD1 Suppressed": true });
test("v050 D1 suppressed by an internal medicine referral today", d1p("d1i", [makeCondition("d1i", CVD_DX), makeServiceReq("d1i", IM_VS)]), { "RD1 Suppressed": true });
test("v050 D1 NOT suppressed by a cardiology visit", d1p("d1j", [makeCondition("d1j", CVD_DX), makeEncounter("d1j", CARD_REF, 100)]), { "RD1 Suppressed": false, "RD1 Eligible": true });
test("v050 D1 covered: SGLT2i in the draft", d1p("d1k", [makeCondition("d1k", CVD_DX), draft("d1k", SGLT2I)]), { "RD1 Fires": false, "RD1 Covered By Record": true });
test("v050 D1 covered: GLP-1 RA in the draft", d1p("d1l", [makeCondition("d1l", CVD_DX), draft("d1l", GLP1)]), { "RD1 Covered By Record": true });
test("v050 D1 not covered when the draft holds neither", d1p("d1m", [makeCondition("d1m", CVD_DX), draft("d1m", METFORMIN)]), { "RD1 Fires": true, "RD1 Covered By Record": false });

// ---- D2
test("v050 D2 fires: diabetes + oral steroid in the draft, no glucose plan", [T2("d2a"), makeCondition("d2a", T2DM_DX), draft("d2a", PREDNISOLONE)], { "RD2 Fires": true, "RD2 Eligible": true, "RD2 Covered By Record": false });
test("v050 D2 negative: no diabetes", [T2("d2b"), draft("d2b", PREDNISOLONE)], { "RD2 Fires": false });
test("v050 D2 covered by a glucose order", [T2("d2c"), makeCondition("d2c", T2DM_DX), draft("d2c", PREDNISOLONE), makeServiceReq("d2c", GLUCOSE_CODE)], { "RD2 Covered By Record": true });
test("v050 D2 covered by a diabetes drug change (new SU in the draft)", [T2("d2d"), makeCondition("d2d", T2DM_DX), draft("d2d", PREDNISOLONE), draft("d2d", GLICLAZIDE)], { "RD2 Covered By Record": true });
test("v050 D2 NOT covered by an HbA1c order", [T2("d2e"), makeCondition("d2e", T2DM_DX), draft("d2e", PREDNISOLONE), makeServiceReq("d2e", HBA1C_LOINC)], { "RD2 Covered By Record": false });
test("v050 D2 not suppressed by palliative or relaxed goals", [T2("d2f"), makeCondition("d2f", T2DM_DX), makeCondition("d2f", PALLIATIVE_DX), draft("d2f", PREDNISOLONE)], { "RD2 Suppressed": false, "RD2 Eligible": true });

// ---- D3
test("v050 D3a fires: heart failure + pioglitazone", [T2("d3a"), makeCondition("d3a", HF_ANY_DX), cur("d3a", PIO)], { "RD3a Fires": true, "RD3a Eligible": true, "RD3a Covered By Record": false });
test("v050 D3a negative: no heart failure", [T2("d3b"), cur("d3b", PIO)], { "RD3a Fires": false });
test("v050 D3a covered: pioglitazone stopped today", [T2("d3c"), makeCondition("d3c", HF_ANY_DX), cur("d3c", PIO), stopped("d3c", PIO)], { "RD3a Fires": false, "RD3a Covered By Record": true });
test("v050 D3a not suppressed by a cardiology visit", [T2("d3d"), makeCondition("d3d", HF_ANY_DX), cur("d3d", PIO), makeEncounter("d3d", CARD_REF, 60)], { "RD3a Suppressed": false, "RD3a Eligible": true });
test("v050 D3b fires: heart failure + saxagliptin", [T2("d3e"), makeCondition("d3e", HF_ANY_DX), cur("d3e", SAXA)], { "RD3b Fires": true, "RD3b Eligible": true });
test("v050 D3b negative: heart failure + sitagliptin (not in the set)", [T2("d3f"), makeCondition("d3f", HF_ANY_DX), cur("d3f", DPP4)], { "RD3b Fires": false });
test("v050 D3b covered: saxagliptin stopped today", [T2("d3g"), makeCondition("d3g", HF_ANY_DX), cur("d3g", SAXA), stopped("d3g", SAXA)], { "RD3b Fires": false, "RD3b Covered By Record": true });

// ---- D4
test("v050 D4 fires: glibenclamide at age 70", [T2("d4a", { birthDate: OLD }), cur("d4a", GLIBEN)], { "RD4 Fires": true, "RD4 Eligible": true, "RD4 Covered By Record": false });
test("v050 D4 fires: age 50 with eGFR 55", [T2("d4b", { birthDate: "1976-01-01" }), cur("d4b", GLIBEN), egfr("d4b", 55)], { "RD4 Fires": true });
test("v050 D4 negative: age 50 with eGFR 80", [T2("d4c", { birthDate: "1976-01-01" }), cur("d4c", GLIBEN), egfr("d4c", 80)], { "RD4 Fires": false });
test("v050 D4 negative: age 50, no eGFR (fail safe)", [T2("d4d", { birthDate: "1976-01-01" }), cur("d4d", GLIBEN)], { "RD4 Fires": false });
test("v050 D4 negative: glimepiride at age 70", [T2("d4e", { birthDate: OLD }), cur("d4e", GLIMEP)], { "RD4 Fires": false });
test("v050 D4 NOT covered by a swap line alone (gliclazide added, glibenclamide not stopped)", [T2("d4f", { birthDate: OLD }), cur("d4f", GLIBEN), draft("d4f", GLICLAZIDE)], { "RD4 Fires": true, "RD4 Covered By Record": false });
test("v050 D4 covered: glibenclamide stopped today", [T2("d4g", { birthDate: OLD }), cur("d4g", GLIBEN), stopped("d4g", GLIBEN)], { "RD4 Fires": false, "RD4 Covered By Record": true });
test("v050 D4 not suppressed by palliative record", [T2("d4h", { birthDate: OLD }), makeCondition("d4h", PALLIATIVE_DX), cur("d4h", GLIBEN)], { "RD4 Suppressed": false, "RD4 Eligible": true });

// ---- D5
const met = (pid, dose, perDay, o) => withFreq(cur(pid, METFORMIN, Object.assign({ doseValue: dose }, o || {})), perDay);
test("v050 D5 fires: metformin 1000 mg BD at eGFR 38", [T2("d5k"), egfr("d5k", 38), met("d5k", 1000, 2)], { "Metformin Daily Mg": 2000, "RD5 Fires": true, "RD5 Eligible": true, "RD5 Covered By Record": false });
test("v050 D5 negative: 500 mg BD (1000 mg a day) at eGFR 38", [T2("d5l"), egfr("d5l", 38), met("d5l", 500, 2)], { "RD5 Fires": false });
test("v050 D5 fires: 850 mg BD at eGFR 30", [T2("d5m"), egfr("d5m", 30), met("d5m", 850, 2)], { "RD5 Fires": true });
test("v050 D5 negative: eGFR 45", [T2("d5n"), egfr("d5n", 45), met("d5n", 1000, 2)], { "RD5 Fires": false });
test("v050 D5 negative: eGFR 29 (C1 owns it)", [T2("d5o"), egfr("d5o", 29), met("d5o", 1000, 2)], { "RD5 Fires": false, "RC1 Fires": true });
test("v050 D5 fail safe: daily dose unknown (no frequency)", [T2("d5p"), egfr("d5p", 38), cur("d5p", METFORMIN, { doseValue: 2000 })], { "RD5 Fires": false });
test("v050 D5 fail safe: dose unit not mg", [T2("d5q"), egfr("d5q", 38), met("d5q", 2, 2, { doseUnit: "g" })], { "RD5 Fires": false });
test("v050 D5 suppressed: dialysis or ESKD", [T2("d5r"), egfr("d5r", 38), met("d5r", 1000, 2), makeCondition("d5r", ESKD_DX)], { "RD5 Fires": true, "RD5 Suppressed": true });
test("v050 D5 suppressed: metformin started today (C2 owns it)", [T2("d5s"), egfr("d5s", 38), withFreq(draft("d5s", METFORMIN, { doseValue: 1000 }), 2)], { "RD5 Fires": true, "RD5 Suppressed": true, "RC2 Fires": true });
test("v050 D5 covered: draft dose cut to 500 mg BD", [T2("d5t"), egfr("d5t", 38), met("d5t", 1000, 2), withFreq(draft("d5t", METFORMIN, { doseValue: 500 }), 2)], { "RD5 Fires": false, "RD5 Covered By Record": true });
test("v050 D5 covered: metformin stopped today", [T2("d5u"), egfr("d5u", 38), met("d5u", 1000, 2), stopped("d5u", METFORMIN)], { "RD5 Fires": false, "RD5 Covered By Record": true });
test("v050 D5 two active prescriptions are not double counted", [T2("d5v"), egfr("d5v", 38), met("d5v", 500, 2, { authoredOn: isoDaysAgo(100) }), met("d5v", 500, 2, { authoredOn: isoDaysAgo(40) })], { "Metformin Daily Mg": 1000, "RD5 Fires": false });

// ---- D6
const d6 = (pid, extra) => [T2(pid), makeCondition(pid, T2DM_DX)].concat(extra || []);
test("v050 D6 fires: new SGLT2i, SU continues, HbA1c 7.2", d6("d6a", [cur("d6a", GLICLAZIDE, { doseValue: 80 }), draft("d6a", SGLT2I), a1c("d6a", 7.2)]), { "RD6 Fires": true, "RD6 Eligible": true, "RD6 Covered By Record": false });
test("v050 D6 fires: no HbA1c on record", d6("d6b", [cur("d6b", GLICLAZIDE), draft("d6b", DPP4)]), { "RD6 Fires": true });
test("v050 D6 negative: HbA1c 8.5", d6("d6c", [cur("d6c", GLICLAZIDE), draft("d6c", SGLT2I), a1c("d6c", 8.5)]), { "RD6 Fires": false });
test("v050 D6 negative: SGLT2i already current, not new", d6("d6d", [cur("d6d", GLICLAZIDE), cur("d6d", SGLT2I), a1c("d6d", 7)]), { "RD6 Fires": false });
test("v050 D6 negative: new SGLT2i but only metformin continues", d6("d6e", [cur("d6e", METFORMIN), draft("d6e", SGLT2I), a1c("d6e", 7)]), { "RD6 Fires": false });
test("v050 D6 insulin + new GLP-1 RA fires at HbA1c exactly 8.0 (Table 9.3)", d6("d6f", [cur("d6f", INSULIN), draft("d6f", GLP1), a1c("d6f", 8.0)]), { "RD6 Insulin GLP Arm": true, "RD6 Fires": true });
test("v050 D6 insulin + new GLP-1 RA negative at 8.4", d6("d6g", [cur("d6g", INSULIN), draft("d6g", GLP1), a1c("d6g", 8.4)]), { "RD6 Fires": false });
test("v050 D6 insulin + new SGLT2i negative at HbA1c 8.0 (design cut is under 8)", d6("d6h", [cur("d6h", INSULIN), draft("d6h", SGLT2I), a1c("d6h", 8.0)]), { "RD6 Fires": false });
test("v050 D6 insulin + new tirzepatide fires", d6("d6i", [cur("d6i", INSULIN), draft("d6i", TIRZ), a1c("d6i", 7.5)]), { "RD6 Fires": true });
test("v050 D6 covered: SU dose lowered in the draft", d6("d6j", [cur("d6j", GLICLAZIDE, { doseValue: 80 }), draft("d6j", GLICLAZIDE, { doseValue: 40 }), draft("d6j", SGLT2I), a1c("d6j", 7)]), { "RD6 Fires": true, "RD6 Covered By Record": true });
test("v050 D6 covered: insulin stopped today", d6("d6k", [cur("d6k", INSULIN), stopped("d6k", INSULIN), draft("d6k", GLP1), a1c("d6k", 7)]), { "RD6 Covered By Record": true });
test("v050 D6 NOT covered: SU dose raised", d6("d6l", [cur("d6l", GLICLAZIDE, { doseValue: 40 }), draft("d6l", GLICLAZIDE, { doseValue: 80 }), draft("d6l", SGLT2I), a1c("d6l", 7)]), { "RD6 Covered By Record": false });
test("v050 D6 not suppressed by palliative record", d6("d6m", [cur("d6m", GLICLAZIDE), draft("d6m", SGLT2I), a1c("d6m", 7), makeCondition("d6m", PALLIATIVE_DX)]), { "RD6 Suppressed": false, "RD6 Eligible": true });
test("v050 D6 suppressed while 5d is open", d6("d6n", [cur("d6n", GLICLAZIDE), draft("d6n", SGLT2I), a1c("d6n", 7), gluc("d6n", 55)]), { "R5d Open": true, "RD6 Fires": true, "RD6 Suppressed": true, "RD6 Eligible": false });

// ---- D8 and the pregnancy-intention answer (audit M6)
const d8 = (pid, ans, extra) => [F(pid), makeCondition(pid, T2DM_DX), intent(pid, ans)].concat(extra || []);
test("v050 D8 fires: intends pregnancy + SGLT2i", d8("d8a", yesAns, [cur("d8a", SGLT2I)]), { "Planned Pregnancy Stated": true, "RD8 Fires": true, "RD8 Eligible": true, "RD8 Covered By Record": false });
test("v050 D8 negative: answer is No", d8("d8b", noAns, [cur("d8b", SGLT2I)]), { "Planned Pregnancy Stated": false, "RD8 Fires": false });
test("v050 D8 negative: observation present with no value", d8("d8c", {}, [cur("d8c", SGLT2I)]), { "Planned Pregnancy Stated": false, "RD8 Fires": false });
test("v050 D8 fires: valueBoolean true + pioglitazone", d8("d8d", { valueBoolean: true }, [cur("d8d", PIO)]), { "Planned Pregnancy Stated": true, "RD8 Fires": true });
test("v050 D8 negative: valueBoolean false", d8("d8e", { valueBoolean: false }, [cur("d8e", SGLT2I)]), { "Planned Pregnancy Stated": false });
test("v050 D8 negative: insulin only", d8("d8f", yesAns, [cur("d8f", INSULIN)]), { "RD8 Fires": false });
test("v050 D8 negative: age 52", [makePatient("d8g", { gender: "female", birthDate: "1974-01-01" }), makeCondition("d8g", T2DM_DX), intent("d8g", yesAns), cur("d8g", SGLT2I)], { "RD8 Fires": false });
test("v050 D8 suppressed: pregnancy diagnosis (1b owns it)", d8("d8h", yesAns, [cur("d8h", SGLT2I), makeCondition("d8h", PREGNANT_DX)]), { "RD8 Fires": true, "RD8 Suppressed": true, "RD8 Eligible": false });
test("v050 D8 covered: SGLT2i stopped today", d8("d8i", yesAns, [cur("d8i", SGLT2I), stopped("d8i", SGLT2I)]), { "RD8 Fires": false, "RD8 Covered By Record": true });
test("v050 D8 covered: obstetrics referral today", d8("d8j", yesAns, [cur("d8j", GLP1), makeServiceReq("d8j", OBS_REF)]), { "RD8 Fires": true, "RD8 Covered By Record": true });
test("v050 1g regression: statin + intention No -> 1g does not fire", [F("d8k"), draft("d8k", ATORVA), intent("d8k", noAns)], { "R1g Fires": false });
test("v050 1g: statin + intention Yes -> 1g fires", [F("d8l"), draft("d8l", ATORVA), intent("d8l", yesAns)], { "R1g Fires": true });

// ---- D9
const d9 = (pid, extra) => [T2(pid, { birthDate: OLD }), makeCondition(pid, T2DM_DX)].concat(extra || []);
test("v050 D9 fires: age 70, SU, HbA1c 6.5", d9("d9a", [cur("d9a", GLICLAZIDE, { doseValue: 80 }), a1c("d9a", 6.5)]), { "RD9 Fires": true, "RD9 Eligible": true, "RD9 Covered By Record": false });
test("v050 D9 negative: HbA1c 7.5, no frailty", d9("d9b", [cur("d9b", GLICLAZIDE), a1c("d9b", 7.5)]), { "RD9 Fires": false });
test("v050 D9 frailty widens the cut: HbA1c 7.5 fires", d9("d9c", [cur("d9c", GLICLAZIDE), a1c("d9c", 7.5), makeCondition("d9c", PALLIATIVE_DX)]), { "RD9 Cut": 8, "RD9 Fires": true, "RD9 Suppressed": false });
test("v050 D9 frailty: HbA1c 8.5 does not fire", d9("d9d", [cur("d9d", GLICLAZIDE), a1c("d9d", 8.5), makeCondition("d9d", PALLIATIVE_DX)]), { "RD9 Fires": false });
test("v050 D9 negative: age 60", [T2("d9e"), cur("d9e", GLICLAZIDE), a1c("d9e", 6.5)], { "RD9 Fires": false });
test("v050 D9 fires on insulin", d9("d9f", [cur("d9f", INSULIN), a1c("d9f", 6.8)]), { "RD9 Fires": true });
test("v050 D9 negative: metformin only", d9("d9g", [cur("d9g", METFORMIN), a1c("d9g", 6.5)]), { "RD9 Fires": false });
test("v050 D9 covered: SU dose lowered", d9("d9h", [cur("d9h", GLICLAZIDE, { doseValue: 80 }), draft("d9h", GLICLAZIDE, { doseValue: 40 }), a1c("d9h", 6.5)]), { "RD9 Covered By Record": true });
test("v050 D9 covered: SU stopped today", d9("d9i", [cur("d9i", GLICLAZIDE), stopped("d9i", GLICLAZIDE), a1c("d9i", 6.5)]), { "RD9 Fires": false, "RD9 Covered By Record": true });
test("v050 D9 suppressed while 5d is open", d9("d9j", [cur("d9j", GLICLAZIDE), a1c("d9j", 6.5), gluc("d9j", 55)]), { "RD9 Suppressed": true });
test("v050 D9 not suppressed by an unchanged-reason record (Futility)", d9("d9k", [cur("d9k", GLICLAZIDE), a1c("d9k", 6.5), makeObs("d9k", { system: "https://even.in/fhir/CodeSystem/test-stub", code: "no-change-reason" }, 1, { issued: TODAY_IN_CONSULT })]), { "RD9 Suppressed": false });

// ---- D10
test("v050 D10a fires: SGLT2i started today, no diabetes gate", [T2("d10a"), draft("d10a", SGLT2I)], { "RD10a Fires": true, "RD10a Eligible": true, "RD10a Covered By Record": false });
test("v050 D10a negative: SGLT2i already current", [T2("d10b"), cur("d10b", SGLT2I)], { "RD10a Fires": false });
test("v050 D10b fires: SGLT2i continuing + surgery advised today", [T2("d10c"), cur("d10c", SGLT2I), makeServiceReq("d10c", SURG_VS)], { "R2b Fires": true, "RD10b Fires": true, "RD10b Eligible": true, "RD10b Covered By Record": false });
test("v050 D10b negative: no surgery", [T2("d10d"), cur("d10d", SGLT2I)], { "RD10b Fires": false });
test("v050 D10b negative: surgery but no SGLT2i", [T2("d10e"), cur("d10e", METFORMIN), makeServiceReq("d10e", SURG_VS)], { "RD10b Fires": false });
test("v050 D10b covered: SGLT2i stopped today", [T2("d10f"), cur("d10f", SGLT2I), stopped("d10f", SGLT2I), makeServiceReq("d10f", SURG_VS)], { "RD10b Fires": false, "RD10b Covered By Record": true });

// ---- D12
test("v050 D12 fires: DPP-4i + GLP-1 RA", [T2("d12a"), cur("d12a", DPP4), cur("d12a", GLP1)], { "RD12 Fires": true, "RD12 Eligible": true, "RD12 Covered By Record": false });
test("v050 D12 fires: teneligliptin (SNOMED) + tirzepatide", [T2("d12b"), cur("d12b", DPP4_TENE), cur("d12b", TIRZ)], { "RD12 Fires": true });
test("v050 D12 negative: DPP-4i alone", [T2("d12c"), cur("d12c", DPP4)], { "RD12 Fires": false });
test("v050 D12 negative: GLP-1 RA alone", [T2("d12d"), cur("d12d", GLP1)], { "RD12 Fires": false });
test("v050 D12 covered: DPP-4i stopped today", [T2("d12e"), cur("d12e", DPP4), cur("d12e", GLP1), stopped("d12e", DPP4)], { "RD12 Fires": false, "RD12 Covered By Record": true });

// ---- D15
test("v050 D15 fires: insulin started, metformin stopped (eGFR 70)", [T2("d15a"), egfr("d15a", 70), cur("d15a", METFORMIN), stopped("d15a", METFORMIN), draft("d15a", INSULIN)], { "RD15 Fires": true, "RD15 Eligible": true });
test("v050 D15 fires: insulin started, SGLT2i stopped", [T2("d15b"), cur("d15b", SGLT2I), stopped("d15b", SGLT2I), draft("d15b", INSULIN)], { "RD15 Fires": true });
test("v050 D15 fires: insulin started, GLP-1 RA stopped", [T2("d15c"), cur("d15c", GLP1), stopped("d15c", GLP1), draft("d15c", INSULIN)], { "RD15 Fires": true });
test("v050 D15 negative: metformin stopped at eGFR 25 (C1 asks for it)", [T2("d15d"), egfr("d15d", 25), cur("d15d", METFORMIN), stopped("d15d", METFORMIN), draft("d15d", INSULIN)], { "RD15 Fires": false });
test("v050 D15 negative: insulin already current", [T2("d15e"), cur("d15e", INSULIN), cur("d15e", METFORMIN), stopped("d15e", METFORMIN), draft("d15e", INSULIN)], { "RD15 Fires": false });
test("v050 D15 negative: nothing stopped", [T2("d15f"), cur("d15f", METFORMIN), draft("d15f", INSULIN)], { "RD15 Fires": false });
test("v050 D15 negative: SGLT2i stopped but another SGLT2i drafted (switch)", [T2("d15g"), cur("d15g", SGLT2I), stopped("d15g", SGLT2I), draft("d15g", vsCode("sglt2", /dapagliflozin/)), draft("d15g", INSULIN)], { "RD15 Fires": false });
test("v050 D15 negative: insulin not started (stop only)", [T2("d15h"), egfr("d15h", 70), cur("d15h", METFORMIN), stopped("d15h", METFORMIN)], { "RD15 Fires": false });

// ---- v0.5.1 refute fixes (F1, F2, C9 latest eGFR, new codes)
const LOCAL_ING = "https://even.in/fhir/CodeSystem/pulse-ingredient";
const localCode = (code) => ({ coding: [{ system: LOCAL_ING, code }] });
test("v051 F1 5d NOT covered: SU stopped and re-drafted at a higher dose", lowOn("f1a", cur("f1a", GLIMEP, { doseValue: 2 }), [stopped("f1a", GLIMEP, { doseValue: 2 }), draft("f1a", GLIMEP, { doseValue: 4 })]), { "R5d Fires": true, "R5d Covered By Record": false });
test("v051 F1 5d covered: SU stopped, nothing drafted for it", lowOn("f1b", cur("f1b", GLIMEP, { doseValue: 2 }), [stopped("f1b", GLIMEP, { doseValue: 2 })]), { "R5d Covered By Record": true });
test("v051 F1 D6 NOT covered: SU stopped and re-drafted at a higher dose", d6("f1c", [cur("f1c", GLICLAZIDE, { doseValue: 40 }), stopped("f1c", GLICLAZIDE, { doseValue: 40 }), draft("f1c", GLICLAZIDE, { doseValue: 80 }), draft("f1c", SGLT2I), a1c("f1c", 7)]), { "RD6 Fires": true, "RD6 Covered By Record": false });
test("v051 F1 D9 NOT covered: SU stopped and re-drafted at a higher dose", [T2("f1d", { birthDate: "1950-01-01" }), makeCondition("f1d", T2DM_DX), cur("f1d", GLICLAZIDE, { doseValue: 40 }), stopped("f1d", GLICLAZIDE, { doseValue: 40 }), draft("f1d", GLICLAZIDE, { doseValue: 80 }), a1c("f1d", 6.5)], { "RD9 Fires": true, "RD9 Covered By Record": false });
test("v051 F2 D8 NOT covered: SU stopped, SGLT2i continues", d8("f2a", yesAns, [cur("f2a", SGLT2I), cur("f2a", GLICLAZIDE), stopped("f2a", GLICLAZIDE)]), { "RD8 Eligible": true, "RD8 Covered By Record": false });
test("v051 F2 D8 covered: the only drug stopped", d8("f2b", yesAns, [cur("f2b", SGLT2I), stopped("f2b", SGLT2I)]), { "RD8 Fires": false, "RD8 Covered By Record": true });
test("v051 F2 D8 covered: referral kept while a drug continues", d8("f2c", yesAns, [cur("f2c", SGLT2I), makeServiceReq("f2c", OBS_REF)]), { "RD8 Covered By Record": true });
test("v051 C9 two low eGFR long ago, latest eGFR 85 -> not confirmed", [T2("c9x"), makeCondition("c9x", T2DM_DX), egfr("c9x", 50, 700), egfr("c9x", 50, 500), egfr("c9x", 85, 20)], { "Confirmed CKD For C9": false, "RC9 Fires": false });
test("v051 C9 two low eGFR, latest still under 60 -> fires", [T2("c9y"), makeCondition("c9y", T2DM_DX), egfr("c9y", 50, 200), egfr("c9y", 52, 20)], { "Confirmed CKD For C9": true, "RC9 Fires": true });
test("v051 voglibose SNOMED 1163442006 counts as a diabetes medicine", [makePatient("vg1", { birthDate: "1975-01-01" }), cur("vg1", { system: "http://snomed.info/sct", code: "1163442006", display: "voglibose" })], { "Has Known Diabetes": true });
test("v051 voglibose local ingredient code counts as a diabetes medicine", [makePatient("vg2", { birthDate: "1975-01-01" }), cur("vg2", { system: LOCAL_ING, code: "voglibose", display: "voglibose" })], { "Has Known Diabetes": true });
test("v051 remogliflozin local ingredient code is an SGLT2 inhibitor (D10a on a start)", [T2("rg1"), draft("rg1", { system: LOCAL_ING, code: "remogliflozin", display: "remogliflozin" })], { "RD10a Fires": true });
test("v051 remogliflozin local ingredient code is a diabetes medicine", [makePatient("rg2", { birthDate: "1975-01-01" }), cur("rg2", { system: LOCAL_ING, code: "remogliflozin", display: "remogliflozin" })], { "Has Known Diabetes": true });
test("v051 insulin isophane RxNorm 1605101 counts as insulin (D9)", [T2("nph1", { birthDate: "1950-01-01" }), makeCondition("nph1", T2DM_DX), cur("nph1", { system: "http://www.nlm.nih.gov/research/umls/rxnorm", code: "1605101", display: "insulin isophane, human" }), a1c("nph1", 6.5)], { "RD9 Fires": true });
test("v051 NPH only, no diabetes diagnosis: Has Known Diabetes", [makePatient("nph2", { birthDate: "1975-01-01" }), cur("nph2", { system: "http://www.nlm.nih.gov/research/umls/rxnorm", code: "1605101", display: "insulin isophane, human" })], { "Has Diabetes Dx": false, "Has Known Diabetes": true });

runAll().catch((e) => { console.error(e); process.exit(1); });
