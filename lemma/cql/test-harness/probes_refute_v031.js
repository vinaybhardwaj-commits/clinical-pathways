#!/usr/bin/env node
/**
 * Real cql-execution + cql-exec-fhir unit tests for LemmaRules-v0.5.0.elm.json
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
const TELMI = vsCode("arb", /telmisartan/i);
const TIA_SCT = vsCode("known-cvd", /^Transient cerebral ischemia$/);
const P = [];
function probe(name, resources, exprs, params) { P.push({ name, resources, exprs, params }); }
function noDose(r) { delete r.dosageInstruction; return r; }
function withUnit(r, v, u) { r.dosageInstruction[0].doseAndRate[0].doseQuantity = { value: v, unit: u, system: "http://unitsofmeasure.org", code: u }; return r; }

probe("A RC1 stop+re-add lower dose (expect Covered false)", [
  makePatient("pa"), makeObs("pa", EGFR_LOINC, 24, { issued: isoDaysAgo(15) }),
  makeMedReq("pa", METFORMIN, { status: "active", doseValue: 1000 }),
  makeMedReq("pa", METFORMIN, { status: "stopped", authoredOn: TODAY_IN_CONSULT, doseValue: 1000 }),
  makeMedReq("pa", METFORMIN, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 500 }),
], ["RC1 Fires", "RC1 Eligible", "RC1 Covered By Record"]);

probe("B RC4 swap ARB, ACEi kept (expect Covered false)", [
  makePatient("pb"),
  makeMedReq("pb", ENALAPRIL, { status: "active" }), makeMedReq("pb", LOSARTAN, { status: "active" }),
  makeMedReq("pb", LOSARTAN, { status: "stopped", authoredOn: TODAY_IN_CONSULT }),
  makeMedReq("pb", TELMI, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 40 }),
], ["RC4 Fires", "RC4 Eligible", "RC4 Covered By Record"]);

probe("C overlapping actives 10mg(60d)+5mg(20d), draft 10mg (expect Covered true)", [
  makePatient("pc", { birthDate: "1980-01-01" }), makeBP("pc", 150, 95), makeBP("pc", 152, 96),
  makeMedReq("pc", CCB, { status: "active", authoredOn: isoDaysAgo(60), doseValue: 10 }),
  makeMedReq("pc", CCB, { status: "active", authoredOn: isoDaysAgo(20), doseValue: 5 }),
  makeMedReq("pc", CCB, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 10 }),
], ["R5b Fires", "R5b Covered By Record"]);

probe("D draft dose unparsed, same drug current 5mg (expect Covered false: refill)", [
  makePatient("pd", { birthDate: "1980-01-01" }), makeBP("pd", 150, 95), makeBP("pd", 152, 96),
  makeMedReq("pd", CCB, { status: "active", authoredOn: isoDaysAgo(60), doseValue: 5 }),
  noDose(makeMedReq("pd", CCB, { status: "draft", authoredOn: TODAY_IN_CONSULT })),
], ["R5b Fires", "R5b Covered By Record"]);

probe("E refill both doses unparsed (expect R3c Fires true)", [
  makePatient("pe"), makeObs("pe", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  noDose(makeMedReq("pe", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120) })),
  noDose(makeMedReq("pe", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30) })),
], ["R3c Fires"]);

probe("F refill, latest dose unparsed (expect R3c Fires true)", [
  makePatient("pf"), makeObs("pf", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("pf", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  noDose(makeMedReq("pf", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30) })),
], ["R3c Fires"]);

probe("G first-ever Rx in record 45d ago, chronic drug (artefact: start)", [
  makePatient("pg"), makeObs("pg", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("pg", METFORMIN, { status: "active", authoredOn: isoDaysAgo(45), doseValue: 500 }),
  makeMedReq("pg", ENALAPRIL, { status: "active", authoredOn: isoDaysAgo(45), doseValue: 5 }),
], ["R3c Fires", "RAS Started Recently", "RC5 Fires"]);

probe("H metformin stopped 30d ago (same dose on stop line) (expect R3c Fires false)", [
  makePatient("ph"), makeObs("ph", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("ph", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  makeMedReq("ph", METFORMIN, { status: "stopped", authoredOn: isoDaysAgo(30), doseValue: 500 }),
], ["R3c Fires"]);

probe("H2 same stop, stop line without dose", [
  makePatient("ph2"), makeObs("ph2", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("ph2", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  noDose(makeMedReq("ph2", METFORMIN, { status: "stopped", authoredOn: isoDaysAgo(30) })),
], ["R3c Fires"]);

probe("I this consult is a nephrology encounter (today)", [
  makePatient("pi"), makeCondition("pi", CKD_DX),
  makeObs("pi", UACR_QUANT_LOINC, 1200, { unit: "mg/g", issued: isoDaysAgo(10) }),
  makeObs("pi", EGFR_LOINC, 24, { issued: isoDaysAgo(10) }),
  makeEncounter("pi", NEPH_REF, 0),
], ["Seen By Nephrology 12m", "Under Nephrology", "R5f Fires", "RC16 Fires", "RC16 Eligible"]);

probe("I2 this consult is a cardiology encounter, prior MI", [
  makePatient("pi2"), makeCondition("pi2", PRIOR_MI_DX), makeEncounter("pi2", CARD_REF, 0),
], ["Under Cardiology", "RC14 Suppressed", "RC14 Eligible"]);

probe("J AF + SNOMED 266257000 TIA, male 60 (expect score 2, RC8 fires)", [
  makePatient("pj", { birthDate: "1966-06-01" }), makeCondition("pj", AF_DX), makeCondition("pj", TIA_SCT),
], ["Has Stroke Or TIA", "Has Vascular Disease Not Stroke", "AF Stroke Risk Factors", "RC8 Fires"]);

probe("K AF + resolved I63 stroke, male 60 (expect score 2)", [
  makePatient("pk", { birthDate: "1966-06-01" }), makeCondition("pk", AF_DX),
  makeCondition("pk", STROKE_DX, { clinicalStatus: "resolved" }),
], ["Has Stroke Or TIA", "AF Stroke Risk Factors", "RC8 Fires"]);

probe("M AF score 3, cardiology seen 100d ago, no OAC (pre-existing: born covered)", [
  makePatient("pm"), makeCondition("pm", AF_DX), makeObs("pm", CHA2DS2_CODE, 3, { issued: isoDaysAgo(10) }),
  makeEncounter("pm", CARD_REF, 100),
], ["RC8 Eligible", "RC8 Covered By Record"]);

probe("O refill 500 mg then 0.5 g (expect R3c Fires true)", [
  makePatient("po"), makeObs("po", HBA1C_LOINC, 8.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("po", METFORMIN, { status: "completed", authoredOn: isoDaysAgo(120), doseValue: 500 }),
  withUnit(makeMedReq("po", METFORMIN, { status: "active", authoredOn: isoDaysAgo(30) }), 0.5, "g"),
], ["R3c Fires"]);

probe("V 3h partial draft: on metformin+glimepiride, draft only glimepiride, HbA1c repeat planned", [
  makePatient("pv"), makeObs("pv", HBA1C_LOINC, 9.6, { unit: "%", issued: isoDaysAgo(10) }),
  makeMedReq("pv", METFORMIN, { status: "active", authoredOn: isoDaysAgo(40), doseValue: 1000 }),
  makeMedReq("pv", OTHER_DM, { status: "active", authoredOn: isoDaysAgo(40), doseValue: 2 }),
  makeMedReq("pv", OTHER_DM, { status: "draft", authoredOn: TODAY_IN_CONSULT, doseValue: 2 }),
  makeServiceReq("pv", HBA1C_LOINC, { status: "active" }),
], ["Diabetes Classes After Draft", "R3h Fires"]);

probe("W RC16 referral today + 5f", [
  makePatient("pw"), makeCondition("pw", CKD_DX),
  makeObs("pw", UACR_QUANT_LOINC, 1200, { unit: "mg/g", issued: isoDaysAgo(10) }),
  makeObs("pw", EGFR_LOINC, 24, { issued: isoDaysAgo(10) }), makeServiceReq("pw", NEPH_REF),
], ["Under Nephrology", "R5f Fires", "RC16 Eligible", "RC16 Covered By Record"]);

probe("X RC1 no eGFR in 12m, stopped today", [
  makePatient("px"),
  makeMedReq("px", METFORMIN, { status: "active", doseValue: 1000 }),
  makeMedReq("px", METFORMIN, { status: "stopped", authoredOn: TODAY_IN_CONSULT, doseValue: 1000 }),
], ["RC1 Fires", "RC1 Covered By Record"]);

(async () => {
  for (const p of P) {
    try {
      const r = await runPatient(p.resources, p.params);
      console.log(p.name + " :: " + p.exprs.map(e => e + "=" + JSON.stringify(r[e])).join(" | "));
    } catch (e) { console.log("ERROR " + p.name + ": " + e.message); }
  }
})();
