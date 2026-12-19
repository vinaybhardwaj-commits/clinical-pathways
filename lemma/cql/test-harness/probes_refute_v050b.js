#!/usr/bin/env node
// Second refuter probes for LemmaRules v0.5.0 fix commit 34493ac (Opus 5.5, 19 Dec 2026). Harness copied from probes_refute_v050.js.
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

// ---- value-set files load ----
{
  const bad = [];
  for (const fn of fs.readdirSync(VS_DIR)) { if (!fn.endsWith(".json")) continue; try { JSON.parse(fs.readFileSync(path.join(VS_DIR, fn), "utf8")); } catch (e) { bad.push(fn); } }
  const need = { "insulin": ["1605101"], "hypo-risk": ["1605101"], "sglt2": ["remogliflozin"], "diabetes-medicine": ["1163442006", "voglibose", "remogliflozin"] };
  const miss = [];
  for (const [slug, codes] of Object.entries(need)) {
    const url = "https://even.in/fhir/ValueSet/" + slug; const v = valueSetMap[url]; const all = v ? Object.values(v)[0].map((c) => c.code) : [];
    for (const c of codes) if (!all.includes(c)) miss.push(slug + ":" + c);
  }
  console.log("VALUESET LOAD: unparseable=" + bad.length + " missing=" + (miss.join(",") || "none"));
}
const LOCAL_ING = "https://even.in/fhir/CodeSystem/pulse-ingredient";
const NPH = { system: "http://www.nlm.nih.gov/research/umls/rxnorm", code: "1605101", display: "insulin isophane, human" };
const REMO = { system: LOCAL_ING, code: "remogliflozin", display: "remogliflozin" };
const VOGLI_L = { system: LOCAL_ING, code: "voglibose", display: "voglibose" };
const VOGLI_S = { system: "http://snomed.info/sct", code: "1163442006", display: "voglibose" };
const uacr = (pid, v, days) => makeObs(pid, UACR_LOINC, v, { unit: "mg/g", issued: isoDaysAgo(days || 20) });
const U = { doseUnit: "[iU]" };

// ---- F1 Dropped Today ----
test("B1 5d: stop 4 mg + re-draft 2 mg -> covered (Dose Lowered)", [MID("b1"), t2("b1"), glu("b1", 60), fq(cur("b1", GLIMEP, { doseValue: 4 }), 1), stopped("b1", GLIMEP, { doseValue: 4 }), fq(dr("b1", GLIMEP, { doseValue: 2 }), 1)], { "R5d Fires": true, "R5d Covered By Record": true });
test("B2 5d: stop + same-dose re-draft -> not covered", [MID("b2"), t2("b2"), glu("b2", 60), fq(cur("b2", GLIMEP, { doseValue: 2 }), 1), stopped("b2", GLIMEP, { doseValue: 2 }), fq(dr("b2", GLIMEP, { doseValue: 2 }), 1)], { "R5d Covered By Record": false });
test("B3 5d: insulin stop + higher re-draft -> not covered", [MID("b3"), t2("b3"), glu("b3", 50), fq(cur("b3", INSULIN, { doseValue: 10, ...U }), 1), stopped("b3", INSULIN, { doseValue: 10, ...U }), fq(dr("b3", INSULIN, { doseValue: 14, ...U }), 1)], { "R5d Fires": true, "R5d Covered By Record": false });
test("B4 D6: SU stop + lower re-draft with new SGLT2i -> covered", [MID("b4"), t2("b4"), a1c("b4", 7), fq(cur("b4", GLICLAZIDE, { doseValue: 80 }), 1), stopped("b4", GLICLAZIDE, { doseValue: 80 }), fq(dr("b4", GLICLAZIDE, { doseValue: 40 }), 1), fq(dr("b4", SGLT2I, { doseValue: 10 }), 1)], { "RD6 Fires": true, "RD6 Covered By Record": true });
test("B5 D6: SU stopped outright with new SGLT2i -> covered", [MID("b5"), t2("b5"), a1c("b5", 7), fq(cur("b5", GLICLAZIDE, { doseValue: 80 }), 1), stopped("b5", GLICLAZIDE, { doseValue: 80 }), fq(dr("b5", SGLT2I, { doseValue: 10 }), 1)], { "RD6 Covered By Record": true });
test("B6 D9: SU stopped outright -> covered", [OLD("b6"), t2("b6"), a1c("b6", 6.5), fq(cur("b6", GLICLAZIDE, { doseValue: 80 }), 1), stopped("b6", GLICLAZIDE, { doseValue: 80 })], { "RD9 Covered By Record": true });
test("B7 D9: insulin stop + same re-draft -> not covered", [OLD("b7"), t2("b7"), a1c("b7", 6.5), fq(cur("b7", INSULIN, { doseValue: 10, ...U }), 1), stopped("b7", INSULIN, { doseValue: 10, ...U }), fq(dr("b7", INSULIN, { doseValue: 10, ...U }), 1)], { "RD9 Fires": true, "RD9 Covered By Record": false });
// ---- F2 D8 ----
test("B8 D8: SGLT2i stop + re-draft -> not covered", [FEM("b8"), t2("b8"), intent("b8", ans("LA33-6")), fq(cur("b8", SGLT2I, { doseValue: 10 }), 1), stopped("b8", SGLT2I, { doseValue: 10 }), fq(dr("b8", SGLT2I, { doseValue: 10 }), 1)], { "RD8 Eligible": true, "RD8 Covered By Record": false });
test("B9 D8: SGLT2i switched to insulin -> covered, fires false", [FEM("b9"), t2("b9"), intent("b9", ans("LA33-6")), fq(cur("b9", SGLT2I, { doseValue: 10 }), 1), stopped("b9", SGLT2I, { doseValue: 10 }), fq(dr("b9", INSULIN, { doseValue: 10, ...U }), 1)], { "RD8 Fires": false, "RD8 Covered By Record": true });
test("B10 D8: both drugs stopped -> covered", [FEM("b10"), t2("b10"), intent("b10", ans("LA33-6")), fq(cur("b10", SGLT2I, { doseValue: 10 }), 1), fq(cur("b10", GLIMEP, { doseValue: 2 }), 1), stopped("b10", SGLT2I, { doseValue: 10 }), stopped("b10", GLIMEP, { doseValue: 2 })], { "RD8 Fires": false, "RD8 Covered By Record": true });
test("B11 D8: IM referral while drug continues -> covered", [FEM("b11"), t2("b11"), intent("b11", ans("LA33-6")), fq(cur("b11", SGLT2I, { doseValue: 10 }), 1), makeServiceReq("b11", IM_VS)], { "RD8 Eligible": true, "RD8 Covered By Record": true });
test("B12 D8: SU stopped, new DPP-4i drafted -> not covered", [FEM("b12"), t2("b12"), intent("b12", ans("LA33-6")), fq(cur("b12", GLIMEP, { doseValue: 2 }), 1), stopped("b12", GLIMEP, { doseValue: 2 }), fq(dr("b12", DPP4, { doseValue: 100 }), 1)], { "RD8 Eligible": true, "RD8 Covered By Record": false });
// ---- C9 latest eGFR ----
test("B13 C9: N18 dx, latest eGFR 85 -> confirmed (dx arm unchanged)", [MID("b13"), t2("b13"), makeCondition("b13", CKD_DX), egfr("b13", 85, 20)], { "Confirmed CKD For C9": true, "RC9 Fires": true });
test("B14 C9: UACR 30, latest eGFR 85 -> confirmed (UACR arm unchanged)", [MID("b14"), t2("b14"), uacr("b14", 30), egfr("b14", 85, 20)], { "Confirmed CKD For C9": true, "RC9 Fires": true });
test("B15 C9: two low eGFR, latest exactly 60 -> not confirmed", [MID("b15"), t2("b15"), egfr("b15", 50, 400), egfr("b15", 50, 200), egfr("b15", 60, 20)], { "Confirmed CKD For C9": false, "RC9 Fires": false });
test("B16 C9: low 200 d and 100 d ago, latest 59 -> fires", [MID("b16"), t2("b16"), egfr("b16", 50, 200), egfr("b16", 50, 100), egfr("b16", 59, 10)], { "Confirmed CKD For C9": true, "RC9 Fires": true });
test("B17 C9: two low, latest 15 (below floor) -> no fire, not null", [MID("b17"), t2("b17"), egfr("b17", 30, 200), egfr("b17", 15, 10)], { "RC9 Fires": false });
// ---- new codes ----
test("B18 NPH 1605101 is hypo-risk: glucose 60 -> 5d fires", [MID("b18"), t2("b18"), glu("b18", 60), fq(cur("b18", NPH, { doseValue: 10, ...U }), 1)], { "R5d Fires": true });
test("B19 NPH is insulin: D11 fires at glucose 50", [MID("b19"), t2("b19"), glu("b19", 50), fq(cur("b19", NPH, { doseValue: 10, ...U }), 1)], { "RD11 Fires": true });
test("B20 NPH-only, no dx: Has Known Diabetes (ruling: 1605101 is in diabetes-medicine)", [MID("b20"), fq(cur("b20", NPH, { doseValue: 10, ...U }), 1)], { "Has Known Diabetes": true });
test("B21 remogliflozin current stops C9 (SGLT2 after today)", [MID("b21"), t2("b21"), makeCondition("b21", CKD_DX), egfr("b21", 50, 20), fq(cur("b21", REMO, { doseValue: 100 }), 2)], { "RC9 Fires": false });
test("B22 remogliflozin is D8 non-insulin drug", [FEM("b22"), t2("b22"), intent("b22", ans("LA33-6")), fq(cur("b22", REMO, { doseValue: 100 }), 2)], { "RD8 Fires": true });
test("B23 voglibose local code -> known diabetes", [MID("b23"), fq(cur("b23", VOGLI_L, { doseValue: 0.3 }), 3)], { "Has Known Diabetes": true });
test("B24 voglibose SNOMED -> known diabetes", [MID("b24"), fq(cur("b24", VOGLI_S, { doseValue: 0.3 }), 3)], { "Has Known Diabetes": true });

runAll().catch((e) => { console.error(e); process.exit(1); });
