#!/usr/bin/env node
// Refuter probes for LemmaRules v0.5.0 (ADA 2027 S9; Opus 5.5, 19 Dec 2026). Harness copied from probes_refute_v042.js.
// Each probe asserts the SAFE expected behaviour; a FAIL marks a defect (see .bc/REFUTE-v050.md). INFO probes document built behaviour.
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

// ---------------- v0.5.0 refuter probes ----------------
const GLP1 = vsCode("glp1ra", /semaglutide/);
const TIRZ = vsCode("glp1ra", /tirzepatide/);
const DPP4 = vsCode("dpp4i", /sitagliptin/);
const SAXA = vsCode("dpp4i-hf-risk", /saxagliptin/);
const PIO = vsCode("pioglitazone");
const GLIBEN = vsCode("glibenclamide");
const GLICLAZIDE = vsCode("sulfonylurea", /gliclazide/);
const GLIMEP = vsCode("sulfonylurea", /glimepiride/);
const INSULIN = vsCode("insulin", /glargine/);
const GLUCAGON = vsCode("glucagon");
const HF_ANY_DX = vsCode("heart-failure");
const GLUCOSE_CODE = vsCode("glucose");
const IM_VS = vsCode("internal-medicine");
const SURG_VS = vsCode("surgery");
const PRED = vsCode("corticosteroid-oral", /prednisolone/);
const STATIN = vsCode("statin", /atorvastatin/i);
const intent = (pid, val) => ({ resourceType: "Observation", id: nextId("intent"), status: "final",
  code: { coding: [{ system: "http://loinc.org", code: "86645-9" }] }, subject: { reference: "Patient/" + pid }, issued: "2026-12-18T09:15:00+05:30", ...val });
const ans = (code, system) => ({ valueCodeableConcept: { coding: [{ system: system || "http://loinc.org", code }] } });
const TODAYC = "2026-12-18T09:15:00+05:30";
const dr = (pid, c, o) => makeMedReq(pid, c, Object.assign({ status: "draft", authoredOn: TODAYC }, o || {}));
const stopped = (pid, c, o) => makeMedReq(pid, c, Object.assign({ status: "stopped", authoredOn: TODAYC }, o || {}));
const cur = (pid, c, o) => makeMedReq(pid, c, Object.assign({ status: "active", authoredOn: isoDaysAgo(150) }, o || {}));
const fq = (m, n) => withFreq(m, n);
const weekly = (m) => { m.dosageInstruction[0].timing = { repeat: { frequency: 1, period: 1, periodUnit: "wk" } }; return m; };
const a1c = (pid, v, days) => makeObs(pid, HBA1C_LOINC, v, { unit: "%", issued: isoDaysAgo(days || 10) });
const egfr = (pid, v, days) => makeObs(pid, EGFR_LOINC, v, { issued: isoDaysAgo(days || 20) });
const glu = (pid, v, days) => makeObs(pid, GLUCOSE_CODE, v, { unit: "mg/dL", issued: isoDaysAgo(days || 5) });
const OLD = (pid) => makePatient(pid, { birthDate: "1950-01-01" });
const MID = (pid) => makePatient(pid, { birthDate: "1975-01-01" });
const FEM = (pid) => makePatient(pid, { gender: "female", birthDate: "1995-01-01" });
const t2 = (pid) => makeCondition(pid, T2DM_DX);

// ---- 5d dose-direction fix ----
test("P1 5d: glimepiride 2 mg stopped and re-written at 4 mg today -> NOT covered (dose rose)", [
  MID("p1"), t2("p1"), glu("p1", 60), fq(cur("p1", GLIMEP, { doseValue: 2 }), 1),
  stopped("p1", GLIMEP, { doseValue: 2 }), fq(dr("p1", GLIMEP, { doseValue: 4 }), 1),
], { "R5d Fires": true, "R5d Covered By Record": false });
test("P1b 5d: up-titration only -> not covered", [
  MID("p1b"), t2("p1b"), glu("p1b", 60), fq(cur("p1b", GLIMEP, { doseValue: 2 }), 1), fq(dr("p1b", GLIMEP, { doseValue: 4 }), 1),
], { "R5d Covered By Record": false });
test("P1c 5d: down-titration -> covered", [
  MID("p1c"), t2("p1c"), glu("p1c", 60), fq(cur("p1c", GLIMEP, { doseValue: 4 }), 1), fq(dr("p1c", GLIMEP, { doseValue: 2 }), 1),
], { "R5d Covered By Record": true });
test("P1d 5d: dose up, frequency down, daily amount up (2x1 -> 4x... 3mg x1 vs 1mg x2) -> not covered", [
  MID("p1d"), t2("p1d"), glu("p1d", 60), fq(cur("p1d", GLIMEP, { doseValue: 1 }), 2), fq(dr("p1d", GLIMEP, { doseValue: 3 }), 1),
], { "R5d Covered By Record": false });
test("P1e 5d: bare add of sitagliptin -> not covered", [
  MID("p1e"), t2("p1e"), glu("p1e", 60), fq(cur("p1e", GLIMEP, { doseValue: 2 }), 1), fq(dr("p1e", DPP4, { doseValue: 100 }), 1),
], { "R5d Covered By Record": false });
test("INFO P1f 5d: glimepiride stopped, insulin started (hypo-risk to hypo-risk) -> covered", [
  MID("p1f"), t2("p1f"), glu("p1f", 60), fq(cur("p1f", GLIMEP, { doseValue: 2 }), 1), stopped("p1f", GLIMEP, { doseValue: 2 }), fq(dr("p1f", INSULIN, { doseValue: 10, doseUnit: "[iU]" }), 1),
], { "R5d Covered By Record": true });

// ---- Planned Pregnancy Stated ----
test("P2 intent LA33-6 -> Planned true; statin draft -> 1g fires", [FEM("p2"), intent("p2", ans("LA33-6")), fq(dr("p2", STATIN, { doseValue: 10 }), 1)], { "Planned Pregnancy Stated": true, "R1g Fires": true });
test("P2b intent LA32-8 (No) -> Planned false; 1g silent", [FEM("p2b"), intent("p2b", ans("LA32-8")), fq(dr("p2b", STATIN, { doseValue: 10 }), 1)], { "Planned Pregnancy Stated": false, "R1g Fires": false });
test("P2c intent valueBoolean true -> Planned true", [FEM("p2c"), intent("p2c", { valueBoolean: true })], { "Planned Pregnancy Stated": true });
test("P2d intent valueBoolean false -> Planned false", [FEM("p2d"), intent("p2d", { valueBoolean: false })], { "Planned Pregnancy Stated": false });
test("P2e intent no value -> Planned false (not null)", [FEM("p2e"), intent("p2e", {})], { "Planned Pregnancy Stated": false });
test("P2f intent 'YES' upper case -> Planned true", [FEM("p2f"), intent("p2f", ans("YES", "https://pulse/x"))], { "Planned Pregnancy Stated": true });
test("P2g intent yes -> statin guard on (Statin Intolerance Or Contraindication)", [FEM("p2g"), intent("p2g", ans("yes", "https://pulse/x"))], { "Statin Intolerance Or Contraindication": true });

// ---- D8 ----
test("P3 D8: intends pregnancy, on dapagliflozin + glimepiride, glimepiride stopped, SGLT2i continues -> NOT covered", [
  FEM("p3"), t2("p3"), intent("p3", ans("LA33-6")), fq(cur("p3", SGLT2I, { doseValue: 10 }), 1), fq(cur("p3", GLIMEP, { doseValue: 2 }), 1), stopped("p3", GLIMEP, { doseValue: 2 }),
], { "RD8 Eligible": true, "RD8 Covered By Record": false });
test("P3b D8: answer No -> no fire", [FEM("p3b"), t2("p3b"), intent("p3b", ans("LA32-8")), fq(cur("p3b", SGLT2I, { doseValue: 10 }), 1)], { "RD8 Fires": false });
test("P3c D8: only drug stopped -> covered, fires false", [FEM("p3c"), t2("p3c"), intent("p3c", ans("LA33-6")), fq(cur("p3c", SGLT2I, { doseValue: 10 }), 1), stopped("p3c", SGLT2I, { doseValue: 10 })], { "RD8 Fires": false, "RD8 Covered By Record": true });

// ---- D1 ----
test("P4 D1: T2D + CVD, no SGLT2i/GLP-1 -> eligible", [MID("p4"), t2("p4"), makeCondition("p4", CVD_DX), fq(cur("p4", METFORMIN, { doseValue: 500 }), 2)], { "RD1 Eligible": true });
test("P4b D1: cardiology visit does NOT suppress", [MID("p4b"), t2("p4b"), makeCondition("p4b", CVD_DX), makeEncounter("p4b", CARD_REF, 30)], { "RD1 Eligible": true });
test("P4c D1: IM referral today suppresses", [MID("p4c"), t2("p4c"), makeCondition("p4c", CVD_DX), makeServiceReq("p4c", IM_VS)], { "RD1 Suppressed": true });
test("P4d D1: tirzepatide current -> no fire", [MID("p4d"), t2("p4d"), makeCondition("p4d", HF_ANY_DX), weekly(cur("p4d", TIRZ, { doseValue: 5 }))], { "RD1 Fires": false });
test("INFO P4e D1: sitagliptin added today -> suppressed by settling window (unruled C9 carry-over)", [MID("p4e"), t2("p4e"), makeCondition("p4e", CVD_DX), fq(dr("p4e", DPP4, { doseValue: 100 }), 1)], { "RD1 Fires": true, "RD1 Suppressed": true });
test("P4f D1: SGLT2i drafted -> fires false, covered true", [MID("p4f"), t2("p4f"), makeCondition("p4f", CVD_DX), fq(dr("p4f", SGLT2I, { doseValue: 10 }), 1)], { "RD1 Fires": false, "RD1 Covered By Record": true });

// ---- C9 confirmed CKD ----
test("P5 C9: single eGFR 50 -> no fire", [MID("p5"), t2("p5"), egfr("p5", 50, 20)], { "Confirmed CKD For C9": false, "RC9 Fires": false });
test("P5b C9: eGFR 50 at 200 d and 20 d -> fires", [MID("p5b"), t2("p5b"), egfr("p5b", 50, 200), egfr("p5b", 50, 20)], { "RC9 Fires": true });
test("P5c C9: eGFR 50 at 80 d and 20 d (60 d apart) -> no fire", [MID("p5c"), t2("p5c"), egfr("p5c", 50, 80), egfr("p5c", 50, 20)], { "RC9 Fires": false });
test("P5d C9: N18 dx + eGFR 70 -> fires", [MID("p5d"), t2("p5d"), makeCondition("p5d", CKD_DX), egfr("p5d", 70, 20)], { "RC9 Fires": true });
test("P5e C9: confirmed low but latest 15 -> no fire (floor)", [MID("p5e"), t2("p5e"), egfr("p5e", 40, 200), egfr("p5e", 15, 20)], { "RC9 Fires": false });
test("P5f C9: on GLP-1 RA still fires", [MID("p5f"), t2("p5f"), makeCondition("p5f", CKD_DX), egfr("p5f", 50, 20), weekly(cur("p5f", GLP1, { doseValue: 1 }))], { "RC9 Fires": true });
test("INFO P5g C9: two eGFR 50 at 700 and 500 d, latest 85 -> does not fire (v0.5.1 ruling: latest must be under 60)", [MID("p5g"), t2("p5g"), egfr("p5g", 50, 700), egfr("p5g", 50, 500), egfr("p5g", 85, 20)], { "RC9 Fires": false });

// ---- D5 ----
test("P6 D5: metformin 1000 x2 current, eGFR 40 -> fires", [MID("p6"), t2("p6"), egfr("p6", 40), fq(cur("p6", METFORMIN, { doseValue: 1000 }), 2)], { "RD5 Eligible": true, "RD5 Covered By Record": false });
test("P6b D5: draft 500 x2 -> fires false, covered", [MID("p6b"), t2("p6b"), egfr("p6b", 40), fq(cur("p6b", METFORMIN, { doseValue: 1000 }), 2), fq(dr("p6b", METFORMIN, { doseValue: 500 }), 2)], { "RD5 Fires": false, "RD5 Covered By Record": true });
test("P6c D5: dose in g -> no fire (fail-safe)", [MID("p6c"), t2("p6c"), egfr("p6c", 40), fq(cur("p6c", METFORMIN, { doseValue: 1, doseUnit: "g" }), 2)], { "RD5 Fires": false });
test("P6d D5: frequency unknown -> no fire, not null", [MID("p6d"), t2("p6d"), egfr("p6d", 40), cur("p6d", METFORMIN, { doseValue: 1000 })], { "RD5 Fires": false });
test("P6e D5: eGFR 50 -> no fire", [MID("p6e"), t2("p6e"), egfr("p6e", 50), fq(cur("p6e", METFORMIN, { doseValue: 1000 }), 2)], { "RD5 Fires": false });
test("P6f D5: draft 1000 x2 plus unknown-dose line -> fires (sum ignores the unknown)", [MID("p6f"), t2("p6f"), egfr("p6f", 40), fq(cur("p6f", METFORMIN, { doseValue: 1000 }), 2), fq(dr("p6f", METFORMIN, { doseValue: 1000 }), 2), dr("p6f", METFORMIN, { doseValue: 500 })], { "RD5 Fires": true, "RD5 Covered By Record": false });

// ---- D6 ----
test("P7 D6: glimepiride current, A1c 7.5, dapagliflozin started -> eligible", [MID("p7"), t2("p7"), a1c("p7", 7.5), fq(cur("p7", GLIMEP, { doseValue: 2 }), 1), fq(dr("p7", SGLT2I, { doseValue: 10 }), 1)], { "RD6 Eligible": true, "RD6 Covered By Record": false });
test("P7b D6: glimepiride up-titrated -> not covered", [MID("p7b"), t2("p7b"), a1c("p7b", 7.5), fq(cur("p7b", GLIMEP, { doseValue: 2 }), 1), fq(dr("p7b", SGLT2I, { doseValue: 10 }), 1), fq(dr("p7b", GLIMEP, { doseValue: 4 }), 1)], { "RD6 Covered By Record": false });
test("P7c D6: glimepiride lowered -> covered", [MID("p7c"), t2("p7c"), a1c("p7c", 7.5), fq(cur("p7c", GLIMEP, { doseValue: 2 }), 1), fq(dr("p7c", SGLT2I, { doseValue: 10 }), 1), fq(dr("p7c", GLIMEP, { doseValue: 1 }), 1)], { "RD6 Covered By Record": true });
test("P7d D6: insulin + semaglutide start, A1c 8.0 -> fires (<=8)", [MID("p7d"), t2("p7d"), a1c("p7d", 8.0), fq(cur("p7d", INSULIN, { doseValue: 20, doseUnit: "[iU]" }), 1), weekly(dr("p7d", GLP1, { doseValue: 0.25 }))], { "RD6 Fires": true });
test("P7e D6: SU + sitagliptin start, A1c 8.0 -> no fire (<8)", [MID("p7e"), t2("p7e"), a1c("p7e", 8.0), fq(cur("p7e", GLIMEP, { doseValue: 2 }), 1), fq(dr("p7e", DPP4, { doseValue: 100 }), 1)], { "RD6 Fires": false });
test("P7f D6: 5d open suppresses", [MID("p7f"), t2("p7f"), a1c("p7f", 7.0), glu("p7f", 60), fq(cur("p7f", GLIMEP, { doseValue: 2 }), 1), fq(dr("p7f", DPP4, { doseValue: 100 }), 1)], { "RD6 Suppressed": true });
test("P7g D6: frailty does not suppress", [OLD("p7g"), t2("p7g"), makeCondition("p7g", PALLIATIVE_DX), a1c("p7g", 7.0), fq(cur("p7g", GLIMEP, { doseValue: 2 }), 1), fq(dr("p7g", DPP4, { doseValue: 100 }), 1)], { "RD6 Eligible": true });

// ---- D9 ----
test("P8 D9: age 76, glimepiride, A1c 6.5 -> eligible", [OLD("p8"), t2("p8"), a1c("p8", 6.5), fq(cur("p8", GLIMEP, { doseValue: 2 }), 1)], { "RD9 Eligible": true });
test("P8b D9: A1c 7.5, no frailty -> no fire", [OLD("p8b"), t2("p8b"), a1c("p8b", 7.5), fq(cur("p8b", GLIMEP, { doseValue: 2 }), 1)], { "RD9 Fires": false });
test("P8c D9: A1c 7.5 with frailty -> eligible (not suppressed by futility)", [OLD("p8c"), t2("p8c"), makeCondition("p8c", PALLIATIVE_DX), a1c("p8c", 7.5), fq(cur("p8c", GLIMEP, { doseValue: 2 }), 1)], { "RD9 Eligible": true });
test("P8d D9: age 50 -> no fire", [MID("p8d"), t2("p8d"), a1c("p8d", 6.0), fq(cur("p8d", GLIMEP, { doseValue: 2 }), 1)], { "RD9 Fires": false });
test("P8e D9: no HbA1c -> false not null", [OLD("p8e"), t2("p8e"), fq(cur("p8e", GLIMEP, { doseValue: 2 }), 1)], { "RD9 Fires": false });

// ---- D2 ----
test("P9 D2: diabetic + prednisolone draft -> fires", [MID("p9"), t2("p9"), fq(dr("p9", PRED, { doseValue: 40 }), 1)], { "RD2 Eligible": true, "RD2 Covered By Record": false });
test("P9b D2: HbA1c order does not cover", [MID("p9b"), t2("p9b"), fq(dr("p9b", PRED, { doseValue: 40 }), 1), makeServiceReq("p9b", HBA1C_LOINC)], { "RD2 Covered By Record": false });
test("P9c D2: glucose order covers", [MID("p9c"), t2("p9c"), fq(dr("p9c", PRED, { doseValue: 40 }), 1), makeServiceReq("p9c", GLUCOSE_CODE)], { "RD2 Covered By Record": true });
test("P9d D2: metformin re-listed same dose does not cover", [MID("p9d"), t2("p9d"), fq(cur("p9d", METFORMIN, { doseValue: 500 }), 2), fq(dr("p9d", METFORMIN, { doseValue: 500 }), 2), fq(dr("p9d", PRED, { doseValue: 40 }), 1)], { "RD2 Covered By Record": false });
test("P9e D2: no diabetes -> no fire", [MID("p9e"), fq(dr("p9e", PRED, { doseValue: 40 }), 1)], { "RD2 Fires": false });

// ---- D3, D4 ----
test("P10 D3a: HF + pioglitazone -> fires", [MID("p10"), t2("p10"), makeCondition("p10", HF_ANY_DX), fq(cur("p10", PIO, { doseValue: 15 }), 1)], { "RD3a Eligible": true });
test("P10b D3a: pioglitazone stopped -> fires false, covered", [MID("p10b"), t2("p10b"), makeCondition("p10b", HF_ANY_DX), fq(cur("p10b", PIO, { doseValue: 15 }), 1), stopped("p10b", PIO, { doseValue: 15 })], { "RD3a Fires": false, "RD3a Covered By Record": true });
test("P10c D3a: stopped and re-drafted -> fires, not covered", [MID("p10c"), t2("p10c"), makeCondition("p10c", HF_ANY_DX), fq(cur("p10c", PIO, { doseValue: 15 }), 1), stopped("p10c", PIO, { doseValue: 15 }), fq(dr("p10c", PIO, { doseValue: 30 }), 1)], { "RD3a Fires": true, "RD3a Covered By Record": false });
test("P10d D3b: HF + saxagliptin -> fires", [MID("p10d"), t2("p10d"), makeCondition("p10d", HF_ANY_DX), fq(cur("p10d", SAXA, { doseValue: 5 }), 1)], { "RD3b Eligible": true });
test("P11 D4: age 76 glibenclamide -> fires", [OLD("p11"), t2("p11"), fq(cur("p11", GLIBEN, { doseValue: 5 }), 1)], { "RD4 Eligible": true });
test("P11b D4: swap to gliclazide -> covered, fires false", [OLD("p11b"), t2("p11b"), fq(cur("p11b", GLIBEN, { doseValue: 5 }), 1), stopped("p11b", GLIBEN, { doseValue: 5 }), fq(dr("p11b", GLICLAZIDE, { doseValue: 40 }), 1)], { "RD4 Fires": false, "RD4 Covered By Record": true });
test("P11c D4: age 50 no eGFR -> false not null", [MID("p11c"), t2("p11c"), fq(cur("p11c", GLIBEN, { doseValue: 5 }), 1)], { "RD4 Fires": false });
test("P11d D4: age 50 eGFR 55 -> fires", [MID("p11d"), t2("p11d"), egfr("p11d", 55), fq(cur("p11d", GLIBEN, { doseValue: 5 }), 1)], { "RD4 Fires": true });

// ---- D10, D11, D12, D15 ----
test("P12 D10b: SGLT2i current + surgery today -> fires", [MID("p12"), t2("p12"), fq(cur("p12", SGLT2I, { doseValue: 10 }), 1), makeServiceReq("p12", SURG_VS)], { "RD10b Eligible": true });
test("P12b D10a: SGLT2i started, no diabetes dx (HF use) -> fires", [MID("p12b"), makeCondition("p12b", HF_ANY_DX), fq(dr("p12b", SGLT2I, { doseValue: 10 }), 1)], { "RD10a Eligible": true });
test("P13 D11: insulin, glucose 50, no glucagon -> fires", [MID("p13"), t2("p13"), glu("p13", 50), fq(cur("p13", INSULIN, { doseValue: 20, doseUnit: "[iU]" }), 1)], { "RD11 Eligible": true });
test("P13b D11: glucagon 12 m ago -> no fire", [MID("p13b"), t2("p13b"), glu("p13b", 50), fq(cur("p13b", INSULIN, { doseValue: 20, doseUnit: "[iU]" }), 1), makeMedReq("p13b", GLUCAGON, { status: "completed", authoredOn: isoDaysAgo(365), doseValue: 1 })], { "RD11 Fires": false });
test("P13c D11: glucose 60 (level 1) -> no fire", [MID("p13c"), t2("p13c"), glu("p13c", 60), fq(cur("p13c", INSULIN, { doseValue: 20, doseUnit: "[iU]" }), 1)], { "RD11 Fires": false });
test("P14 D12: sitagliptin + tirzepatide -> fires", [MID("p14"), t2("p14"), fq(cur("p14", DPP4, { doseValue: 100 }), 1), weekly(cur("p14", TIRZ, { doseValue: 5 }))], { "RD12 Eligible": true });
test("P15 D15: insulin started, metformin stopped -> fires", [MID("p15"), t2("p15"), egfr("p15", 70), fq(cur("p15", METFORMIN, { doseValue: 500 }), 2), stopped("p15", METFORMIN, { doseValue: 500 }), fq(dr("p15", INSULIN, { doseValue: 10, doseUnit: "[iU]" }), 1)], { "RD15 Eligible": true });
test("P15b D15: metformin stop at eGFR 25 -> no fire", [MID("p15b"), t2("p15b"), egfr("p15b", 25), fq(cur("p15b", METFORMIN, { doseValue: 500 }), 2), stopped("p15b", METFORMIN, { doseValue: 500 }), fq(dr("p15b", INSULIN, { doseValue: 10, doseUnit: "[iU]" }), 1)], { "RD15 Fires": false });
test("P15c D15: insulin started, nothing stopped -> no fire", [MID("p15c"), t2("p15c"), fq(cur("p15c", METFORMIN, { doseValue: 500 }), 2), fq(dr("p15c", INSULIN, { doseValue: 10, doseUnit: "[iU]" }), 1)], { "RD15 Fires": false });

// ---- empty patient: no rule null where a guard reads it ----
test("P16 bare patient: all RD Fires false", [MID("p16")], { "RD1 Fires": false, "RD2 Fires": false, "RD3a Fires": false, "RD3b Fires": false, "RD4 Fires": false, "RD5 Fires": false, "RD6 Fires": false, "RD8 Fires": false, "RD9 Fires": false, "RD10a Fires": false, "RD10b Fires": false, "RD11 Fires": false, "RD12 Fires": false, "RD15 Fires": false, "R5d Open": false });

runAll().catch((e) => { console.error(e); process.exit(1); });
