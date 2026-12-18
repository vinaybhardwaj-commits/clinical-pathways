#!/usr/bin/env node
// Refuter probes for LemmaRules v0.4.0 (Opus 5.5, 18 Dec 2026). Harness copied from run_tests.js.
// Each probe asserts the SAFE expected behaviour; a FAIL marks a defect (D-number in .bc/REFUTE-v040.md).
// INFO probes assert the built behaviour and document a spec-conformant gap.
const fs = require("fs");
const path = require("path");
const cql = require("cql-execution");
const cqlfhir = require("cql-exec-fhir");

const ROOT = path.resolve(__dirname, "..");
const VS_DIR = path.join(ROOT, "valuesets");

// 1. Load compiled ELM JSON libraries
const lemmaElm = JSON.parse(fs.readFileSync(path.join(ROOT, process.env.LEMMA_ELM || "LemmaRules-v0.4.2.elm.json"), "utf8"));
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

// ---------------- Refuter probes ----------------
const VITD_NMOL = VITD_LAB;   // v0.4.1: 14635-7 is gone; the unit on the Observation now decides (nmol/L converted)
const DENGUE_AB = { system: "http://loinc.org", code: "111338-0", display: "Dengue virus Ab [Measurement] in Serum" };   // v0.4.1: removed from the value set; must not count
const OPEN_WOUND = { system: "http://hl7.org/fhir/sid/icd-10-cm", code: "T14.1", display: "Open wound of unspecified body region" };   // v0.4.1: removed from the value set
const BITE_FOLLOWUP = { system: "http://hl7.org/fhir/sid/icd-10-cm", code: "W54.0XXD", display: "Bitten by dog, subsequent encounter" };   // v0.4.1: removed (F2)
const HCG_QUANT = vsCode("pregnancy-test", /Units\/volume\] in Serum/);

// D1: positive pregnancy test in the last 7 days, isotretinoin in the draft, no pregnancy diagnosis yet.
test("D1 RA37/1b: positive urine hCG 3 days ago + isotretinoin -> some T0 must fire", [
  makePatient("q-d1", { gender: "female", birthDate: "2001-01-01" }), draft("q-d1", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("q-d1", PREG_TEST, 1, { issued: isoDaysAgo(3), interpretation: "POS" }),
], { "RA37 Fires": true, "R1b Pregnancy": true });
test("D1b RA37: serum beta-hCG 5000 IU/L 2 days ago + isotretinoin -> RA37 must fire", [
  makePatient("q-d1b", { gender: "female", birthDate: "1996-01-01" }), draft("q-d1b", ISOTRETINOIN, { doseValue: 20 }),
  makeObs("q-d1b", HCG_QUANT, 5000, { unit: "m[IU]/mL", issued: isoDaysAgo(2), interpretation: "H" }),
], { "RA37 Fires": true });

// D2: stale LMP observations make "Possible Pregnancy" true for a woman whose latest period was 12 days ago.
test("D2 RA30: latest LMP 12 days ago, an older LMP record 70 days ago -> not pregnant, RA30 must not fire", [
  makePatient("q-d2", { gender: "female", birthDate: "1994-01-01" }), makeLMP("q-d2", 70), makeLMP("q-d2", 12),
], { "Possible Pregnancy": false, "RA30 Fires": false });
test("D2b RA25: same woman, nitrofurantoin for cystitis -> T0 pregnancy arm must not fire", [
  makePatient("q-d2b", { gender: "female", birthDate: "1994-01-01" }), makeLMP("q-d2b", 70), makeLMP("q-d2b", 12),
  dxToday("q-d2b", UTI_DX), draft("q-d2b", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Pregnancy": false, "RA25 Fires": false });

// D3: 25-OH vitamin D reported in nmol/L under 14635-7 is compared with ng/mL thresholds.
test("D3 RA31a: 40 nmol/L (= 16 ng/mL, deficient) + 60K weekly -> must not fire", [
  makePatient("q-d3"), makeObs("q-d3", VITD_NMOL, 40, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  weekly(draft("q-d3", VITAMIN_D, { doseValue: 60000, doseUnit: "[IU]" })),
], { "RA31a Fires": false });
test("D3b RA31b: 150 nmol/L (= 60 ng/mL) + vitamin D -> T1 toxicity must not fire", [
  makePatient("q-d3b"), makeObs("q-d3b", VITD_NMOL, 150, { unit: "nmol/L", issued: isoDaysAgo(30) }),
  draft("q-d3b", VITAMIN_D, { doseValue: 1000, doseUnit: "[IU]" }),
], { "RA31b Fires": false });

// D4: T14.1 (any open wound) triggers the rabies rule.
test("D4 RA16: open wound (T14.1) from a fall, no animal -> must not fire", [
  makePatient("q-d4"), dxToday("q-d4", OPEN_WOUND),
], { "RA16 Fires": false });

// D5: platelets reported in lakh/cumm (UCUM 10*5/uL) are scaled as thousands. (A non-UCUM unit string such as "lakh/cumm" throws in FHIRHelpers: adapter must normalise.)
test("D5 RA3: dengue, platelets 1.5 lakh/cumm (150,000) -> Low Platelets must be false", [
  makePatient("q-d5", { birthDate: "1990-01-01" }), dxToday("q-d5", DENGUE_DX),
  makeObs("q-d5", PLATELETS, 1.5, { unit: "10*5/uL", issued: isoDaysAgo(1) }),
], { "RA3 Low Platelets": false, "RA3 Fires": false });

// D6: dengue antibody result (IgG-inclusive code) with H marks "Dengue Today".
test("D6 RA2: past dengue (Ab measurement H, 5 days ago), fever today, ibuprofen -> Dengue Today must be false", [
  makePatient("q-d6", { birthDate: "1990-01-01" }), dxToday("q-d6", FEVER_DX),
  makeObs("q-d6", DENGUE_AB, 40, { unit: "U/mL", issued: isoDaysAgo(5), interpretation: "H" }), draft("q-d6", IBUPROFEN, { doseValue: 400 }),
], { "Dengue Today": false });

// ---------------- INFO / boundary probes (built behaviour) ----------------
test("INFO RA2 (F1, v0.4.1): dengue diagnosed 3 days ago, ibuprofen today -> RA2 fires", [
  makePatient("q-i1", { birthDate: "1990-01-01" }), makeCondition("q-i1", DENGUE_DX, { recordedDate: isoDaysAgo(3) }),
  dxToday("q-i1", FEVER_DX), draft("q-i1", IBUPROFEN, { doseValue: 400 }),
], { "Dengue Today": false, "RA2 Fires": true });
test("INFO R1j: 100.4 F recorded today counts as 38.0 C (diarrhoea exemption)", [
  makePatient("q-i2"), makeObs("q-i2", TEMP, 100.4, { unit: "[degF]", issued: TODAY_IN_CONSULT }),
], { "Fever Recorded Today": true });
test("INFO RA4: infant 60 days, 38.0 C today -> fires; ER referral covers", [
  makePatient("q-i3", { birthDate: birthDaysAgo(60) }), makeObs("q-i3", TEMP, 38.0, { unit: "Cel", issued: TODAY_IN_CONSULT }), makeServiceReq("q-i3", ER_REF),
], { "RA4 Fires": true, "RA4 Covered By Record": true });
test("INFO RA4: infant 91 days -> not fired", [
  makePatient("q-i4", { birthDate: birthDaysAgo(91) }), dxToday("q-i4", FEVER_DX),
], { "RA4 Fires": false });
test("INFO RA2: aspirin 75 mg in dengue -> silent; 325 mg -> fires; unitless 325 -> silent (fail closed)", [
  makePatient("q-i5"), dxToday("q-i5", DENGUE_DX), draft("q-i5", ASPIRIN, { doseValue: 75 }),
], { "RA2 Fires": false });
test("INFO RA2: aspirin 325 mg in dengue -> fires", [
  makePatient("q-i6"), dxToday("q-i6", DENGUE_DX), draft("q-i6", ASPIRIN, { doseValue: 325 }),
], { "RA2 Fires": true, "RA2 Eligible": true });
test("INFO RA25: nitrofurantoin, pregnancy dx, LMP 150 days ago -> pregnancy arm off (Even: first trimester only)", [
  makePatient("q-i7", { gender: "female", birthDate: "1996-01-01" }), makeCondition("q-i7", PREGNANT_DX), makeLMP("q-i7", 150),
  draft("q-i7", NITROFURANTOIN, { doseValue: 100 }),
], { "RA25 Pregnancy": false });
test("INFO RA16 (F2, v0.4.1): dog bite subsequent-encounter code no longer fires", [
  makePatient("q-i8"), dxToday("q-i8", BITE_FOLLOWUP),
], { "RA16 Fires": false });
test("INFO RA17: C15 fires (age 60) -> A17 suppressed", [
  makePatient("q-i9", { birthDate: "1966-01-01" }), dxToday("q-i9", DYSPEPSIA_DX),
], { "RC15 Fires": true, "RA17 Suppressed": true });
test("INFO C15: age 54 dyspepsia -> C15 silent at the 55 cut-off, A17 fires", [
  makePatient("q-i10", { birthDate: "1972-06-01" }), dxToday("q-i10", DYSPEPSIA_DX),
], { "RC15 Fires": false, "RA17 Fires": true, "RA17 Eligible": true });
test("INFO R1j: sinusitis with recorded bacterial feature is exempt; antibiotic -> silent", [
  makePatient("q-i11"), dxToday("q-i11", SINUSITIS_DX), draft("q-i11", AMOXICILLIN),
  makeObs("q-i11", SINUS_FEATURES, 1, { issued: TODAY_IN_CONSULT }),
], { "R1j Fires": false });
test("INFO R1j: diarrhoea, afebrile, antibiotic -> fires", [
  makePatient("q-i12"), dxToday("q-i12", DIARRHOEA_DX), draft("q-i12", AMOXICILLIN),
], { "R1j Fires": true });

runAll().catch((e) => { console.error(e); process.exit(1); });
