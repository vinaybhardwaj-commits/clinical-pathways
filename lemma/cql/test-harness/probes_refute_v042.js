#!/usr/bin/env node
// Third refuter probes for LemmaRules v0.4.2 (Opus 5.5, 19 Dec 2026). Harness copied from probes_refute_v041.js.
// Each probe asserts the SAFE expected behaviour; a FAIL or ERROR marks a defect (see .bc/REFUTE3-v042.md).
// INFO probes assert the built behaviour and document a spec-conformant gap.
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

// ---------------- Second-refuter probes (v0.4.1) ----------------
const UCUM = "http://unitsofmeasure.org";
const DENGUE_IGM = vsCode("dengue-test", /^Dengue virus IgM Ab \[Presence\] in Serum$/);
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

// ---------------- Third-refuter probes (v0.4.2) ----------------
const VS_SYS = "http://terminology.hl7.org/CodeSystem/condition-ver-status";
function ver(cond, code) { cond.verificationStatus = { coding: [{ system: VS_SYS, code }] }; return cond; }
function cc(obs, system, code) { delete obs.valueQuantity; obs.valueCodeableConcept = { coding: [{ system, code }] }; return obs; }
const SCT = "http://snomed.info/sct";
const M = (pid, extra) => makePatient(pid, Object.assign({ gender: "male", birthDate: "1966-01-01" }, extra || {}));

// G1 "Not Refuted": conditions with no verificationStatus MUST be kept.
test("V1 HTN, no verificationStatus -> kept", [M("v1"), makeCondition("v1", HTN_DX)], { "Has Hypertension Dx": true });
test("V1b HTN confirmed -> kept", [M("v1b"), ver(makeCondition("v1b", HTN_DX), "confirmed")], { "Has Hypertension Dx": true });
test("V1c HTN unconfirmed/provisional -> kept", [M("v1c"), ver(makeCondition("v1c", HTN_DX), "provisional")], { "Has Hypertension Dx": true });
test("V1d HTN refuted -> dropped", [M("v1d"), ver(makeCondition("v1d", HTN_DX), "refuted")], { "Has Hypertension Dx": false });
test("V1e HTN entered-in-error -> dropped", [M("v1e"), ver(makeCondition("v1e", HTN_DX), "entered-in-error")], { "Has Hypertension Dx": false });
test("V1f HTN verificationStatus text only (no coding) -> kept",
  [M("v1f"), (() => { const c = makeCondition("v1f", HTN_DX); c.verificationStatus = { text: "confirmed" }; return c; })()], { "Has Hypertension Dx": true });
test("V1g Dengue dx today, no verificationStatus -> Dengue Today", [M("v1g"), dxToday("v1g", DENGUE_DX)], { "Dengue Today": true, "Dengue For A2": true });
test("V1h Dengue dx 5 d ago refuted -> not A2", [M("v1h"), ver(makeCondition("v1h", DENGUE_DX, { recordedDate: isoDaysAgo(5) }), "refuted")], { "Dengue For A2": false });
test("V1i Bite today, no verificationStatus -> RA16 fires", [M("v1i"), dxToday("v1i", BITE_DX)], { "RA16 Fires": true });
test("V1j Pregnancy dx, no verificationStatus -> Possible Pregnancy", [F("v1j"), makeCondition("v1j", PREGNANT_DX)], { "Possible Pregnancy": true });
test("V1k Stroke ever (inactive, no verificationStatus) -> counted", [M("v1k"), makeCondition("v1k", STROKE_DX, { clinicalStatus: "inactive" })], { "Has Stroke Or TIA": true });
test("V1l Hysterectomy no verificationStatus -> RA37 suppressed", [F("v1l"), makeCondition("v1l", HYSTERECTOMY_DX)], { "RA37 Suppressed": true });

// N1 Freq
test("V2 Freq: 1/d (period 1 d) vs frequency-only 1 -> same, no change",
  rc9("v2", { frequency: 1, period: 1, periodUnit: "d" }, { frequency: 1 }), { "RC9 Suppressed": false });
test("V2b Freq: frequency-only 1 vs 2 -> change", rc9("v2b", { frequency: 1 }, { frequency: 2 }), { "RC9 Suppressed": true });
test("INFO V2c Freq: 1 per period 2 (no unit, read as days) vs 1/d -> change",
  rc9("v2c", { frequency: 1, period: 1, periodUnit: "d" }, { frequency: 1, period: 2 }), { "RC9 Suppressed": true });
test("V2d Freq: unknown unit 'a' on one side -> no change", rc9("v2d", { frequency: 1, period: 1, periodUnit: "d" }, { frequency: 2, period: 1, periodUnit: "a" }), { "RC9 Suppressed": false });
test("V2e Freq: OD -> weekly is a change", rc9("v2e", { frequency: 1, period: 1, periodUnit: "d" }, { frequency: 1, period: 1, periodUnit: "wk" }), { "RC9 Suppressed": true });

// N5 / comparator handling
test("V3a RA37: hCG '<5 m[IU]/mL' with NO interpretation 3 d ago -> evaluates, covered",
  [F("v3a"), draft("v3a", ISOTRETINOIN, { doseValue: 20 }),
   qty(makeObs("v3a", HCG_SERUM, 5, { issued: isoDaysAgo(3) }), { value: 5, comparator: "<", unit: "m[IU]/mL", code: "m[IU]/mL" })],
  { "Pregnancy Test Result 7d": true, "RA37 Fires": false });
test("V3b any female: hCG '<5 m[IU]/mL' NEG 20 d ago -> evaluates, not pregnant",
  [F("v3b"), qty(makeObs("v3b", HCG_SERUM, 5, { issued: isoDaysAgo(20), interpretation: "N" }), { value: 5, comparator: "<", unit: "m[IU]/mL", code: "m[IU]/mL" })],
  { "Possible Pregnancy": false });
test("V3c hCG '>1000 m[IU]/mL' POS 20 d ago -> evaluates, pregnant",
  [F("v3c"), qty(makeObs("v3c", HCG_SERUM, 1000, { issued: isoDaysAgo(20), interpretation: "POS" }), { value: 1000, comparator: ">", unit: "m[IU]/mL", code: "m[IU]/mL" })],
  { "Possible Pregnancy": true });
test("V3d hCG 1200 m[IU]/mL (no interp) 20 d ago -> pregnant", [F("v3d"), qty(makeObs("v3d", HCG_SERUM, 1200, { issued: isoDaysAgo(20) }), { value: 1200, unit: "m[IU]/mL", code: "m[IU]/mL" })], { "Possible Pregnancy": true });
test("V3e hCG 2 [IU]/L (no interp) 3 d ago -> negative, RA37 covered", [F("v3e"), draft("v3e", ISOTRETINOIN, { doseValue: 20 }), qty(makeObs("v3e", HCG_SERUM, 2, { issued: isoDaysAgo(3) }), { value: 2, unit: "[IU]/L", code: "[IU]/L" })], { "RA37 Fires": false });
test("INFO V3f hCG 10 m[IU]/mL with interp N -> counted positive (numeric arm wins)", [F("v3f"), qty(makeObs("v3f", HCG_SERUM, 10, { issued: isoDaysAgo(20), interpretation: "N" }), { value: 10, unit: "m[IU]/mL", code: "m[IU]/mL" })], { "Possible Pregnancy": true });

// RA37 negative then later positive
test("V4 negative 6 d ago, positive 1 d ago, isotretinoin -> 1b pregnancy fires (T0 still blocks)", [
  F("v4"), draft("v4", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("v4", HCG_URINE, 0, { issued: isoDaysAgo(6), interpretation: "NEG" }),
  makeObs("v4", HCG_URINE, 1, { issued: isoDaysAgo(1), interpretation: "POS" }),
], { "Possible Pregnancy": true, "R1b Pregnancy": true });
test("INFO V4b same: RA37 counts the earlier negative (covered)", [
  F("v4b"), draft("v4b", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("v4b", HCG_URINE, 0, { issued: isoDaysAgo(6), interpretation: "NEG" }),
  makeObs("v4b", HCG_URINE, 1, { issued: isoDaysAgo(1), interpretation: "POS" }),
], { "RA37 Fires": false });

// N3 arm edges
test("V5 positive 20 d ago, LMP 40 d ago (consistent) -> pregnant", [F("v5"), makeObs("v5", HCG_URINE, 1, { issued: isoDaysAgo(20), interpretation: "POS" }), makeLMP("v5", 40)], { "Possible Pregnancy": true });
test("V5b positive 20 d ago, LMP 5 d ago -> off", [F("v5b"), makeObs("v5b", HCG_URINE, 1, { issued: isoDaysAgo(20), interpretation: "POS" }), makeLMP("v5b", 5)], { "Possible Pregnancy": false });
test("V5c positive 100 d ago only -> off", [F("v5c"), makeObs("v5c", HCG_URINE, 1, { issued: isoDaysAgo(100), interpretation: "POS" })], { "Possible Pregnancy": false });
test("V5d negative 60 d, positive 3 d -> pregnant (latest wins)", [F("v5d"), makeObs("v5d", HCG_URINE, 0, { issued: isoDaysAgo(60), interpretation: "NEG" }), makeObs("v5d", HCG_URINE, 1, { issued: isoDaysAgo(3), interpretation: "POS" })], { "Possible Pregnancy": true });
test("V5e preliminary positive 3 d -> ignored", [F("v5e"), makeObs("v5e", HCG_URINE, 1, { issued: isoDaysAgo(3), interpretation: "POS", status: "preliminary" })], { "Possible Pregnancy": false });
test("V5f male positive -> off", [M("v5f"), makeObs("v5f", HCG_URINE, 1, { issued: isoDaysAgo(3), interpretation: "POS" })], { "Possible Pregnancy": false });
test("INFO V5g female 56 positive -> off (age band)", [F("v5g", { birthDate: "1970-01-01" }), makeObs("v5g", HCG_URINE, 1, { issued: isoDaysAgo(3), interpretation: "POS" })], { "Possible Pregnancy": false });

// G3 coded positives
test("V6 urine hCG valueCodeableConcept SNOMED 10828004, no interp -> pregnant", [F("v6"), cc(makeObs("v6", HCG_URINE, 0, { issued: isoDaysAgo(3) }), SCT, "10828004")], { "Possible Pregnancy": true });
test("V6b urine hCG valueCodeableConcept SNOMED 260373001 -> pregnant", [F("v6b"), cc(makeObs("v6b", HCG_URINE, 0, { issued: isoDaysAgo(3) }), SCT, "260373001")], { "Possible Pregnancy": true });
test("V6c urine hCG valueCodeableConcept POS (v3) -> pregnant, RA37 not covered", [F("v6c"), draft("v6c", ISOTRETINOIN, { doseValue: 20 }), cc(makeObs("v6c", HCG_URINE, 0, { issued: isoDaysAgo(3) }), "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation", "POS")], { "Possible Pregnancy": true, "RA37 Fires": true });
test("V6d urine hCG coded negative 260385009 + interp NEG -> RA37 covered", [F("v6d"), draft("v6d", ISOTRETINOIN, { doseValue: 20 }), cc(makeObs("v6d", HCG_URINE, 0, { issued: isoDaysAgo(3), interpretation: "NEG" }), SCT, "260385009")], { "RA37 Fires": false, "Possible Pregnancy": false });
test("V6e urine hCG interp NEG, no value -> RA37 covered", [F("v6e"), draft("v6e", ISOTRETINOIN, { doseValue: 20 }), (() => { const o = makeObs("v6e", HCG_URINE, 0, { issued: isoDaysAgo(3), interpretation: "NEG" }); delete o.valueQuantity; return o; })()], { "RA37 Fires": false });

// G2 platelets 10*9/L
test("V7 platelets 30 10*9/L in 48h -> low (30,000)", [M("v7"), qty(makeObs("v7", PLATELETS, 30, { issued: isoDaysAgo(1) }), { value: 30, unit: "10*9/L", code: "10*9/L" })], { "RA3 Low Platelets": true });
test("V7b platelets 150 10*9/L -> not low", [M("v7b"), qty(makeObs("v7b", PLATELETS, 150, { issued: isoDaysAgo(1) }), { value: 150, unit: "10*9/L", code: "10*9/L" })], { "RA3 Low Platelets": false });

runAll().catch((e) => { console.error(e); process.exit(1); });
