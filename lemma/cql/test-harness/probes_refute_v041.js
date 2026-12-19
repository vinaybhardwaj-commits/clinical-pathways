#!/usr/bin/env node
// Second refuter probes for LemmaRules v0.4.1 (Opus 5.5, 19 Dec 2026). Harness copied from probes_refute_v040.js.
// Each probe asserts the SAFE expected behaviour; a FAIL or ERROR marks a defect (see .bc/REFUTE2-v041.md). INFO probes assert built behaviour.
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

runAll().catch((e) => { console.error(e); process.exit(1); });
