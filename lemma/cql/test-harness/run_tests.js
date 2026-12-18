#!/usr/bin/env node
/**
 * Real cql-execution + cql-exec-fhir unit tests for LemmaRules-v0.3.0.elm.json
 * Loads all 68 exported FHIR R4 ValueSets from ../valuesets/ plus test stubs
 * for pharmacy/Pulse-owned ValueSets in pharmacy_and_pulse_todo.json.
 */
const fs = require("fs");
const path = require("path");
const cql = require("cql-execution");
const cqlfhir = require("cql-exec-fhir");

const ROOT = path.resolve(__dirname, "..");
const VS_DIR = path.join(ROOT, "valuesets");

// 1. Load compiled ELM JSON libraries
const lemmaElm = JSON.parse(fs.readFileSync(path.join(ROOT, process.env.LEMMA_ELM || "LemmaRules-v0.3.2.elm.json"), "utf8"));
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

runAll().catch((e) => { console.error(e); process.exit(1); });
