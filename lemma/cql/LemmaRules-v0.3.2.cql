library LemmaRules version '0.3.2'   // 18 Dec 2026: v0.3.0 plus review fixes F1-F7 (change = new drug or dose change, never absence; current regimen = current union draft; covered checks reachable; adapter stubs fail closed; CHA2DS2-VASc stroke = 2; 3g BP from the panel; 1i repeat window)

using FHIR version '4.0.1'

include FHIRHelpers version '4.0.1' called FHIRHelpers

codesystem "LOINC": 'http://loinc.org'
codesystem "ConditionClinical": 'http://terminology.hl7.org/CodeSystem/condition-clinical'
codesystem "ObsInterpretation": 'http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation'
codesystem "EvenIssue": 'https://even.in/fhir/CodeSystem/detected-issue'

code "Active": 'active' from "ConditionClinical"
code "Systolic BP": '8480-6' from "LOINC"
code "Diastolic BP": '8462-4' from "LOINC"
code "Last Menstrual Period": '8665-2' from "LOINC"
code "Breastfeeding Status": '63895-7' from "LOINC"
code "Pregnancy Intention": '86645-9' from "LOINC"
code "Critical High": 'HH' from "ObsInterpretation"
code "Critical Low": 'LL' from "ObsInterpretation"
code "Drug Interaction": 'drug-interaction' from "EvenIssue"
code "QT Interaction": 'qt-interaction' from "EvenIssue"

// Diagnoses (ICD-10)
valueset "Hypertension": 'https://even.in/fhir/ValueSet/hypertension'            // I10-I15
valueset "Diabetes": 'https://even.in/fhir/ValueSet/diabetes'                    // E10-E14
valueset "Type 2 Diabetes": 'https://even.in/fhir/ValueSet/type-2-diabetes'      // E11
valueset "CKD": 'https://even.in/fhir/ValueSet/ckd'                              // N18
valueset "Liver Disease": 'https://even.in/fhir/ValueSet/liver-disease'          // K70-K77
valueset "Known CVD": 'https://even.in/fhir/ValueSet/known-cvd'                  // L10: I20-I25, I63, G45, I70.2, I73.9, Z95.1, Z95.5
valueset "Pregnancy": 'https://even.in/fhir/ValueSet/pregnancy'                  // Z33.1, O00-O9A
valueset "QT Risk Conditions": 'https://even.in/fhir/ValueSet/qt-risk'           // L9 conditions
valueset "Family History Early CVD": 'https://even.in/fhir/ValueSet/fh-early-cvd'
valueset "Treatment Unchanged Reasons": 'https://even.in/fhir/ValueSet/no-change-reason'

// Medicines
valueset "ACE Inhibitors": 'https://even.in/fhir/ValueSet/acei'
valueset "ARBs": 'https://even.in/fhir/ValueSet/arb'
valueset "Calcium Channel Blockers": 'https://even.in/fhir/ValueSet/ccb'
valueset "Beta Blockers": 'https://even.in/fhir/ValueSet/beta-blocker'
valueset "Thiazide Diuretics": 'https://even.in/fhir/ValueSet/thiazide'        // incl. chlorthalidone, indapamide
valueset "Loop Diuretics": 'https://even.in/fhir/ValueSet/loop-diuretic'
valueset "MRAs": 'https://even.in/fhir/ValueSet/mra'                            // spironolactone, eplerenone
valueset "Spironolactone": 'https://even.in/fhir/ValueSet/spironolactone'
valueset "Antihypertensives": 'https://even.in/fhir/ValueSet/antihypertensive'
valueset "Systemic NSAIDs": 'https://even.in/fhir/ValueSet/nsaid-systemic'      // L8, excludes aspirin and topicals
valueset "Aspirin": 'https://even.in/fhir/ValueSet/aspirin'
valueset "Sedatives Older Adults": 'https://even.in/fhir/ValueSet/sedative-60'  // L7
valueset "QT Drugs": 'https://even.in/fhir/ValueSet/qt-drugs'                   // L9 drugs
valueset "Domperidone": 'https://even.in/fhir/ValueSet/domperidone'
valueset "Statins": 'https://even.in/fhir/ValueSet/statin'                      // L11
valueset "Penicillins": 'https://even.in/fhir/ValueSet/penicillin'              // L6 v1
valueset "Penicillin Allergy": 'https://even.in/fhir/ValueSet/penicillin-allergy'
valueset "Unsafe In CKD": 'https://even.in/fhir/ValueSet/unsafe-ckd'            // L1
valueset "Unsafe In Liver Disease": 'https://even.in/fhir/ValueSet/unsafe-liver' // L2
valueset "Unsafe Under 8": 'https://even.in/fhir/ValueSet/unsafe-under-8'       // L3
valueset "Unsafe Under 12": 'https://even.in/fhir/ValueSet/unsafe-under-12'
valueset "Unsafe Under 16": 'https://even.in/fhir/ValueSet/unsafe-under-16'
valueset "Avoid Under 18": 'https://even.in/fhir/ValueSet/avoid-under-18'
valueset "Unsafe In Breastfeeding": 'https://even.in/fhir/ValueSet/unsafe-breastfeeding' // L4
valueset "Unsafe In Pregnancy": 'https://even.in/fhir/ValueSet/unsafe-pregnancy'   // L5
valueset "Diabetes Medicines": 'https://even.in/fhir/ValueSet/diabetes-medicine'
valueset "Hypoglycaemia Risk Drugs": 'https://even.in/fhir/ValueSet/hypo-risk'     // insulin, sulfonylureas, glinides
valueset "Lipid Lowering Drugs": 'https://even.in/fhir/ValueSet/lipid-lowering'

// Labs and vitals (LOINC)
valueset "HbA1c": 'https://even.in/fhir/ValueSet/hba1c'                    // 4548-4
valueset "eGFR": 'https://even.in/fhir/ValueSet/egfr'                      // 33914-3, 62238-1, 98979-8
valueset "UACR": 'https://even.in/fhir/ValueSet/uacr'                      // 9318-7, 14959-1
valueset "Creatinine": 'https://even.in/fhir/ValueSet/creatinine'          // 2160-0
valueset "Potassium": 'https://even.in/fhir/ValueSet/potassium'            // 2823-3
valueset "LDL": 'https://even.in/fhir/ValueSet/ldl'                        // 13457-7, 18262-6
valueset "Triglycerides": 'https://even.in/fhir/ValueSet/triglycerides'    // 2571-8
valueset "Total Cholesterol": 'https://even.in/fhir/ValueSet/total-chol'  // 2093-3
valueset "Glucose": 'https://even.in/fhir/ValueSet/glucose'                // 2345-7, 2339-0, 41653-7
valueset "Haemoglobin": 'https://even.in/fhir/ValueSet/haemoglobin'        // 718-7
valueset "BP Panel": 'https://even.in/fhir/ValueSet/bp-panel'              // 85354-9
valueset "Rule-Owned Labs": 'https://even.in/fhir/ValueSet/rule-owned-labs' // labs owned by 5d-5g

// Orders, referrals, specialties
valueset "Nephrology": 'https://even.in/fhir/ValueSet/nephrology'
valueset "Internal Medicine": 'https://even.in/fhir/ValueSet/internal-medicine'
valueset "Emergency Referral": 'https://even.in/fhir/ValueSet/emergency-referral'
valueset "Anaemia Workup": 'https://even.in/fhir/ValueSet/anaemia-workup'

// ---------- Additional value sets and codes ----------
valueset "Schedule H1 And X": 'https://even.in/fhir/ValueSet/schedule-h1-x'        // L12
valueset "Viral URTI": 'https://even.in/fhir/ValueSet/viral-urti'                   // J00, J06, J20
valueset "Undifferentiated Fever": 'https://even.in/fhir/ValueSet/fever-unspecified' // R50.9
valueset "Bacterial Focus": 'https://even.in/fhir/ValueSet/bacterial-focus'
valueset "Centor Score": 'https://even.in/fhir/ValueSet/centor-score'               // or McIsaac
valueset "FeverPAIN Score": 'https://even.in/fhir/ValueSet/feverpain-score'
valueset "BMI": 'https://even.in/fhir/ValueSet/bmi'                                 // LOINC 39156-5
valueset "HDL": 'https://even.in/fhir/ValueSet/hdl'                                 // LOINC 2085-9
valueset "FH Diabetes": 'https://even.in/fhir/ValueSet/fh-diabetes'                 // first-degree relative
valueset "PCOS": 'https://even.in/fhir/ValueSet/pcos'                               // E28.2
valueset "Physically Inactive": 'https://even.in/fhir/ValueSet/physically-inactive'
valueset "Systemic Antibiotics": 'https://even.in/fhir/ValueSet/antibiotic-systemic'
valueset "Surgical Procedures": 'https://even.in/fhir/ValueSet/surgery'
valueset "Diabetes Drug Classes": 'https://even.in/fhir/ValueSet/diabetes-class'     // one code per class
valueset "Due Screenings": 'https://even.in/fhir/ValueSet/preventive-screening'     // L14, pending
valueset "Due Vaccines": 'https://even.in/fhir/ValueSet/preventive-vaccine'         // L15, pending

parameter "ConsultPeriod" Interval<DateTime>
parameter "Now" DateTime
parameter "ConsultType" String default 'in-person'   // 'in-person' | 'teleconsult'
parameter "ConsultSpecialty" String default 'GP'       // 'GP' | 'IM' | other
parameter "DefaultLabWindow" System.Quantity default 90 days

// ================= v0.3.0 additions (18 Dec 2026) =================
// Codesystems used by the v0.3.0 rules and suppression guards
codesystem "AllergyClinical": 'http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical'
code "Allergy Active": 'active' from "AllergyClinical"
code "Abnormal": 'A' from "ObsInterpretation"
code "Very Abnormal": 'AA' from "ObsInterpretation"
code "High": 'H' from "ObsInterpretation"

// New medicine value sets (RxNorm ingredients via ATC; see valuesets/)
valueset "Metformin": 'https://even.in/fhir/ValueSet/metformin'                       // A10BA02
valueset "SGLT2 Inhibitors": 'https://even.in/fhir/ValueSet/sglt2'                     // A10BK
valueset "Oral Anticoagulants": 'https://even.in/fhir/ValueSet/anticoagulant-oral'     // B01AA, B01AF, dabigatran
valueset "DOACs": 'https://even.in/fhir/ValueSet/doac'                                 // B01AF, B01AE07
valueset "ARNI": 'https://even.in/fhir/ValueSet/arni'                                  // C09DX04 sacubitril/valsartan
valueset "Ezetimibe": 'https://even.in/fhir/ValueSet/ezetimibe'                        // C10AX09
valueset "PCSK9 Inhibitors": 'https://even.in/fhir/ValueSet/pcsk9'                     // C10AX13, C10AX14, C10AX16
valueset "Antiplatelets": 'https://even.in/fhir/ValueSet/antiplatelet'                 // oral B01AC agents
valueset "HF Beta Blockers": 'https://even.in/fhir/ValueSet/hf-beta-blocker'           // bisoprolol, carvedilol, metoprolol, nebivolol

// New diagnosis value sets (ICD-10-CM + SNOMED CT descendants; see valuesets/)
valueset "Atrial Fibrillation": 'https://even.in/fhir/ValueSet/atrial-fibrillation'    // I48
valueset "Heart Failure": 'https://even.in/fhir/ValueSet/heart-failure'                // I50
valueset "HFrEF": 'https://even.in/fhir/ValueSet/hfref'                                // I50.2
valueset "Prior MI": 'https://even.in/fhir/ValueSet/prior-mi'                          // I21, I22, I25.2
valueset "Dyspepsia": 'https://even.in/fhir/ValueSet/dyspepsia'                        // K30
valueset "Palliative Or Frailty": 'https://even.in/fhir/ValueSet/palliative-frailty'    // Z51.5, R54
valueset "GI Bleeding": 'https://even.in/fhir/ValueSet/gi-bleed'                       // K92.0-K92.2
valueset "Angioedema": 'https://even.in/fhir/ValueSet/angioedema'                      // T78.3
valueset "Hyperkalaemia": 'https://even.in/fhir/ValueSet/hyperkalemia'                 // E87.5
valueset "Weight Loss": 'https://even.in/fhir/ValueSet/weight-loss'                    // R63.4
valueset "Haematuria": 'https://even.in/fhir/ValueSet/haematuria'                      // R31, N02
valueset "Proteinuria": 'https://even.in/fhir/ValueSet/proteinuria'                    // R80
valueset "Dialysis Or ESKD": 'https://even.in/fhir/ValueSet/dialysis-or-eskd'          // Z99.2, N18.6
valueset "Stroke Or TIA": 'https://even.in/fhir/ValueSet/stroke-tia'                  // v0.3.1: I63, G45 (not G45.4) and SNOMED stroke/TIA; S2 in CHA2DS2-VASc
valueset "Anaemia": 'https://even.in/fhir/ValueSet/anaemia'                            // SNOMED 271737000 descendants; reference set for 5e

// New lab value sets (LOINC)
valueset "CPK": 'https://even.in/fhir/ValueSet/cpk'                                    // 2157-6
valueset "FOBT Or FIT": 'https://even.in/fhir/ValueSet/fobt-fit'                       // 2335-8, 29771-3, 80372-6
valueset "Urine ACR Quantitative": 'https://even.in/fhir/ValueSet/urine-acr-quant'     // 9318-7, 14959-1, 14585-4

// Value sets that Pulse or the clinical lead must still supply (valuesets/pharmacy_and_pulse_todo.json)
valueset "Cardiology": 'https://even.in/fhir/ValueSet/cardiology'
valueset "Endocrinology": 'https://even.in/fhir/ValueSet/endocrinology'
valueset "Gastroenterology": 'https://even.in/fhir/ValueSet/gastroenterology'
valueset "Upper GI Endoscopy": 'https://even.in/fhir/ValueSet/upper-gi-endoscopy'
valueset "Kidney Ultrasound": 'https://even.in/fhir/ValueSet/kidney-ultrasound'
valueset "CHA2DS2-VASc Score": 'https://even.in/fhir/ValueSet/cha2ds2-vasc'
valueset "LVEF": 'https://even.in/fhir/ValueSet/lvef'
valueset "ACE Inhibitor Cough": 'https://even.in/fhir/ValueSet/acei-cough'

// Shadow-tunable suppression parameters. Defaults are proposals for shadow mode, not guideline values.
parameter "Settling Window RAS" System.Quantity default 14 days            // C5, C10
parameter "Settling Window Diabetes" System.Quantity default 90 days       // C9, as in 3c
parameter "Settling Window Lipid" System.Quantity default 90 days          // C12, C13
parameter "Settling Window HF" System.Quantity default 30 days             // C11
parameter "HbA1c Improve Drop" System.Quantity default 1.0 '%'
parameter "LDL Improve Drop" System.Quantity default 30 '%'
parameter "BP Noise Band SBP" Integer default 5             // mmHg above target
parameter "BP Noise Band DBP" Integer default 3             // mmHg above target

context Patient

// ---------- Consult ----------
define "Consult Start": start of "ConsultPeriod"
define "Today": Interval[DateTime(year from "Consult Start", month from "Consult Start", day from "Consult Start", 0, 0, 0, 0, timezoneoffset from "Consult Start"), end of "ConsultPeriod"]
define "Minutes Into Consult": minutes between "Consult Start" and "Now"
define "Age": AgeInYearsAt(date from "Consult Start")
define "Is Female": Patient.gender = 'female'
define "Is Teleconsult": "ConsultType" = 'teleconsult'
define "Is GP Consult": "ConsultSpecialty" = 'GP'

// ---------- Diagnoses (G5: full record) ----------
define function "Active"(conds List<Condition>):
  conds C where FHIRHelpers.ToConcept(C.clinicalStatus) ~ "Active"

define "Has Hypertension Dx": exists "Active"([Condition: "Hypertension"])
define "Has Diabetes Dx": exists "Active"([Condition: "Diabetes"])
define "Has Type 2 Diabetes": exists "Active"([Condition: "Type 2 Diabetes"])
define "Has Known CVD": exists "Active"([Condition: "Known CVD"])
define "Has Liver Disease": exists "Active"([Condition: "Liver Disease"])
define "Has QT Risk Condition": exists "Active"([Condition: "QT Risk Conditions"])
define "Has Family History Early CVD": exists "Active"([Condition: "Family History Early CVD"])

// ---------- Medicines ----------
define function "Current"(meds List<MedicationRequest>):
  meds M where M.status = 'active' and M.intent = 'order'

define function "Draft"(meds List<MedicationRequest>):
  meds M where M.status = 'draft' and M.authoredOn during "ConsultPeriod"

define function "Med"(M MedicationRequest):
  FHIRHelpers.ToConcept(M.medication as FHIR.CodeableConcept)

define function "Dose"(M MedicationRequest):
  FHIRHelpers.ToQuantity(First(First(M.dosageInstruction).doseAndRate).dose as FHIR.SimpleQuantity)

// Started today: in the draft, not on the current list
define function "Started"(meds List<MedicationRequest>):
  ("Draft"(meds)) D where not exists (("Current"(meds)) C where "Med"(C) ~ "Med"(D))

// v0.3.1 (F1, F2). A Pulse prescription is not the full regimen: chronic drugs are re-listed
// only at chronic-care visits, and there is no stop marker (Pulse check, 18 Dec 2026).
// The FHIR adapter therefore marks a MedicationRequest 'active' while
// authoredOn + duration + 30 days grace covers the consult (90 days when duration is blank or
// "continue"), else 'completed'. A drug missing from a prescription is never read as stopped.
// A change is a drug that is new (no earlier prescription of it in 365 days) or whose dose differs
// from its previous prescription. "Stopped" is recorded only when the draft carries a stop
// instruction (status 'stopped' on the draft line), never inferred from absence.
define function "Previous Rx"(meds List<MedicationRequest>, M MedicationRequest):
  Last((meds P where "Med"(P) ~ "Med"(M)
                 and P.authoredOn before M.authoredOn
                 and P.authoredOn after (M.authoredOn - 365 days)
                 and P.status in {'active', 'completed', 'stopped'}) P
       sort by FHIRHelpers.ToDateTime(authoredOn))

// v0.3.1 refute D5: frequency is part of the regimen. The adapter normalises Pulse frequency
// ("1-0-1", "BD", "TDS") to timing.repeat frequency per 1 day.
define function "Freq"(M MedicationRequest):
  FHIRHelpers.ToInteger(First(M.dosageInstruction).timing.repeat.frequency)

// D4: an unknown dose or frequency on either side is not evidence of a change.
define function "Sig Differs"(A MedicationRequest, B MedicationRequest):
  Coalesce(("Dose"(A) is not null and "Dose"(B) is not null and not ("Dose"(A) ~ "Dose"(B)))
           or ("Freq"(A) is not null and "Freq"(B) is not null and "Freq"(A) != "Freq"(B)), false)

// D6: a first prescription only counts as new when Even's record is deep enough to have seen
// an earlier one: any Even prescription at least 180 days before it.
define function "Record Predates"(M MedicationRequest):
  exists ([MedicationRequest] X where X.status in {'active', 'completed', 'stopped'}
                                and X.authoredOn before (M.authoredOn - 180 days))

define function "Is Change"(meds List<MedicationRequest>, M MedicationRequest):
  M.status = 'stopped'                                                     // D7: a stop is a change
  or ("Previous Rx"(meds, M) is null and "Record Predates"(M))
  or ("Previous Rx"(meds, M) is not null and "Sig Differs"("Previous Rx"(meds, M), M))

// D3: compare a draft line with the latest current prescription of the same drug.
define function "Latest Current"(meds List<MedicationRequest>, D MedicationRequest):
  Last((("Current"(meds)) C where "Med"(C) ~ "Med"(D)) C sort by FHIRHelpers.ToDateTime(authoredOn))

// Regimen changed today: a draft drug that is new or has a new dose or frequency, or a stop written today.
define function "Regimen Changed"(meds List<MedicationRequest>):
  exists (("Draft"(meds)) D where "Latest Current"(meds, D) is null
                             or "Sig Differs"("Latest Current"(meds, D), D))
  or exists (meds M where M.status = 'stopped' and M.authoredOn during "ConsultPeriod")

// Changed in the lookback (3c reason): only new drugs and dose changes, not refills.
define function "Changed Within"(meds List<MedicationRequest>, lookback System.Quantity):
  exists (meds M where M.authoredOn after ("Consult Start" - lookback)
                   and M.authoredOn before "Consult Start"
                   and M.status in {'active', 'completed', 'stopped'}
                   and "Is Change"(meds, M))

// ---------- Labs (G1 recency, data guard) ----------
define function "Valid"(obs List<Observation>):
  obs O where O.status in {'final', 'amended', 'corrected'}
          and O.value is FHIR.Quantity
          and O.issued is not null

define function "Since"(obs List<Observation>, lookback System.Quantity):
  ("Valid"(obs)) O where O.issued after ("Consult Start" - lookback)

define function "Latest"(obs List<Observation>):
  Last(("Valid"(obs)) O sort by FHIRHelpers.ToDateTime(issued))

define function "Latest Within"(obs List<Observation>, lookback System.Quantity):
  Last(("Since"(obs, lookback)) O sort by FHIRHelpers.ToDateTime(issued))

define function "Num"(O Observation):
  FHIRHelpers.ToQuantity(O.value as FHIR.Quantity).value

// ---------- Orders and referrals in this consult ----------
define function "Ordered Today"(reqs List<ServiceRequest>):
  exists (reqs R where R.authoredOn during "ConsultPeriod"
                   and R.status in {'active', 'completed'})

define "Seen By Nephrology 12m":
  exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Nephrology")
                         and E.period starts after ("Consult Start" - 12 months))   // refute D8: includes today's consult

define "Under Nephrology":
  "Seen By Nephrology 12m" or "Ordered Today"([ServiceRequest: "Nephrology"])

define "Under Internal Medicine":
  exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Internal Medicine")
                         and E.period starts after ("Consult Start" - 12 months))
  or "Ordered Today"([ServiceRequest: "Internal Medicine"])

// ---------- Blood pressure (G6: vitals off in teleconsults) ----------
define "Today BP":
  [Observation: "BP Panel"] O
    where O.status in {'final', 'amended'} and O.issued during "Today"

define function "Component"(O Observation, c System.Code):
  FHIRHelpers.ToQuantity(
    (singleton from (O.component C where FHIRHelpers.ToConcept(C.code) ~ c)).value as FHIR.Quantity
  ).value

define function "Systolic"(O Observation): "Component"(O, "Systolic BP")
define function "Diastolic"(O Observation): "Component"(O, "Diastolic BP")

// ---------- Known conditions used across rules ----------
define "Has Known Hypertension":
  "Has Hypertension Dx" or exists "Current"([MedicationRequest: "Antihypertensives"])

define "Has Known Diabetes":
  "Has Diabetes Dx" or exists "Current"([MedicationRequest: "Diabetes Medicines"])

define "Has CKD":
  exists "Active"([Condition: "CKD"])
  or exists (("Since"([Observation: "eGFR"], 12 months)) O where "Num"(O) < 60)

define "Possible Pregnancy":
  exists "Active"([Condition: "Pregnancy"])
  or ("Is Female" and "Age" between 15 and 49
      and exists ([Observation: "Last Menstrual Period"] L
        where (L.value as FHIR.dateTime) is not null
          and days between FHIRHelpers.ToDateTime(L.value as FHIR.dateTime) and "Consult Start" between 36 and 90))

define "Planned Pregnancy Stated":
  exists ([Observation: "Pregnancy Intention"] P where P.issued during "ConsultPeriod")

define "Is Breastfeeding":
  exists ([Observation: "Breastfeeding Status"] B
    where B.status = 'final' and B.issued after ("Consult Start" - 6 months))

// ---------- 1a Serious drug clash ----------
// Source: EVEN:1591:opd_parameters[0] (O1), EVEN:1591:zero_tolerance[0] (Z1). Owned by even-ddi.
define "QT Drug Count":
  Count(("Current"([MedicationRequest: "QT Drugs"]) union "Draft"([MedicationRequest: "QT Drugs"])) M
          return "Med"(M))

define "QT Escalation":
  "Has QT Risk Condition"
  or "QT Drug Count" >= 3
  or ("Age" >= 60 and exists ("Current"([MedicationRequest: "Domperidone"])
                              union "Draft"([MedicationRequest: "Domperidone"])))

define "R1a Findings":
  [DetectedIssue] D
    where D.status in {'preliminary', 'final'}
      and D.severity = 'high'                        // contraindicated or major
      and D.identified during "ConsultPeriod"
      and (FHIRHelpers.ToConcept(D.code) ~ "Drug Interaction"
           or (FHIRHelpers.ToConcept(D.code) ~ "QT Interaction" and "QT Escalation"))

define "R1a Fires": exists "R1a Findings"

// Covered: a one-tap reason (Z1) or a Pulse block or flag, both sent as mitigation,
// or medaudit no longer reports the pair after the draft changes.
define "R1a Covered By Record":
  "R1a Fires" and not exists ("R1a Findings" D where not exists D.mitigation)

// ---------- 1b High-risk group ----------
define "R1b Pregnancy":   "Possible Pregnancy" and exists "Draft"([MedicationRequest: "Unsafe In Pregnancy"])
define "R1b CKD":         "Has CKD" and exists "Draft"([MedicationRequest: "Unsafe In CKD"])
define "R1b Liver":       "Has Liver Disease" and exists "Draft"([MedicationRequest: "Unsafe In Liver Disease"])
define "R1b Breastfeeding": "Is Breastfeeding" and exists "Draft"([MedicationRequest: "Unsafe In Breastfeeding"])
define "R1b Child":
  ("Age" < 8  and exists "Draft"([MedicationRequest: "Unsafe Under 8"]))
  or ("Age" < 12 and exists "Draft"([MedicationRequest: "Unsafe Under 12"]))
  or ("Age" < 16 and exists "Draft"([MedicationRequest: "Unsafe Under 16"]))
  or ("Age" < 18 and exists "Draft"([MedicationRequest: "Avoid Under 18"]))
define "R1b Allergy":
  exists (("Draft"([MedicationRequest])) M
    with [AllergyIntolerance] A
    such that FHIRHelpers.ToConcept(A.code) ~ "Med"(M))
  or (exists [AllergyIntolerance: "Penicillin Allergy"]
      and exists "Draft"([MedicationRequest: "Penicillins"]))

define "R1b Fires":
  "R1b Pregnancy" or "R1b CKD" or "R1b Liver" or "R1b Breastfeeding"
  or "R1b Child" or "R1b Allergy"

// Covered: the drug leaves the draft, so Fires turns false.

// ---------- 1c NSAID or sedative risk ----------
// Sources: EVEN:1591:red_flag_medicines[1]; NICE:1156:recommendation:prose-v3-c001-u25. Owned by even-ddi.
define "High Dose Aspirin In Draft":
  exists (("Draft"([MedicationRequest: "Aspirin"])) M
    where "Dose"(M) > 150 'mg')

define "R1c NSAID":
  ("Age" >= 60 or "Has CKD")
  and (exists "Draft"([MedicationRequest: "Systemic NSAIDs"]) or "High Dose Aspirin In Draft")

define "R1c Sedative":
  "Age" >= 60 and exists "Draft"([MedicationRequest: "Sedatives Older Adults"])

define "R1c Fires": "R1c NSAID" or "R1c Sedative"

// New start always shows. A refill follows the 30-day repeat rule (display layer).
define "R1c Is New Start":
  exists "Started"([MedicationRequest: "Systemic NSAIDs"])
  or exists "Started"([MedicationRequest: "Sedatives Older Adults"])

// Covered: the drug leaves the draft.

// ---------- 1d Kidney and potassium check ----------
// Sources: EVEN:1591:red_flag_medicines[2]; WHO:1207:recommendation:prose-v3-c014-u20. Note: NICE:1058:recommendation:prose-v3-c006-u53 adds a recheck 1-2 weeks after start (see C5).
define "R1d Started":
  exists "Started"([MedicationRequest: "ACE Inhibitors"])
  or exists "Started"([MedicationRequest: "ARBs"])
  or exists "Started"([MedicationRequest: "Thiazide Diuretics"])
  or exists "Started"([MedicationRequest: "Loop Diuretics"])
  or exists "Started"([MedicationRequest: "MRAs"])

define "Creatinine Current":
  exists "Since"([Observation: "Creatinine"], 12 months) or "Ordered Today"([ServiceRequest: "Creatinine"])
define "Potassium Current 12m":
  exists "Since"([Observation: "Potassium"], 12 months) or "Ordered Today"([ServiceRequest: "Potassium"])

define "R1d Fires":
  "R1d Started"
  and (not exists "Since"([Observation: "Creatinine"], 12 months)
       or not exists "Since"([Observation: "Potassium"], 12 months))

define "R1d Covered By Record":
  "R1d Fires" and "Creatinine Current" and "Potassium Current 12m"

// ---------- 1e Potassium on ACE inhibitor or ARB with spironolactone ----------
// Sources: EVEN:1552:protocol_lines[42]; NICE:996:recommendation:prose-v3-c009-u13. The 3-month window is not written in the Even protocol.
define "R1e Fires":
  (exists "Current"([MedicationRequest: "ACE Inhibitors"]) or exists "Current"([MedicationRequest: "ARBs"]))
  and exists "Current"([MedicationRequest: "Spironolactone"])
  and not exists "Since"([Observation: "Potassium"], 3 months)

define "R1e Covered By Record":
  "R1e Fires" and "Ordered Today"([ServiceRequest: "Potassium"])

// ---------- 1f Same BP drug twice ----------
define "R1f Fires":
  Count("Draft"([MedicationRequest: "ACE Inhibitors"])) >= 2
  or Count("Draft"([MedicationRequest: "ARBs"])) >= 2
  or Count("Draft"([MedicationRequest: "Calcium Channel Blockers"])) >= 2
  or Count("Draft"([MedicationRequest: "Beta Blockers"])) >= 2
  or Count("Draft"([MedicationRequest: "Thiazide Diuretics"])) >= 2
  or Count("Draft"([MedicationRequest: "Loop Diuretics"])) >= 2

// Covered: one entry leaves the draft.

// ---------- 1g Statin in pregnancy ----------
define "R1g Fires":
  exists "Draft"([MedicationRequest: "Statins"])
  and ("Possible Pregnancy" or "Planned Pregnancy Stated")

// Covered: the statin leaves the draft.

// ---------- 5a BP crisis ----------
// Sources: EVEN:1552:protocol_lines[9] (hypertensive crisis: BP > 180/120 in clinic); EVEN:1552:protocol_lines[34]; NICE:996:recommendation:prose-v3-c010-u8; ESC:628:recommendation:prose-v3-c019-u3.
// Discrepancy note: an earlier nudge implementation used 180/80; the CQL and Even use 180/120 (repeats averaging 180/110). Keep 180/120.
define "R5a Fires":
  not "Is Teleconsult"
  and (exists ("Today BP" O where "Systolic"(O) >= 180 or "Diastolic"(O) >= 120)
       or (Count("Today BP") >= 2
           and (Avg("Today BP" O return all "Systolic"(O)) >= 180
                or Avg("Today BP" O return all "Diastolic"(O)) >= 110)))

define "R5a Covered By Record":
  "R5a Fires"
  and ("Regimen Changed"([MedicationRequest: "Antihypertensives"])
       or "Ordered Today"([ServiceRequest: "Emergency Referral"]))

// ---------- 5b BP above target ----------
// Sources: EVEN:1552:protocol_lines[49]; WHO:1207:recommendation:prose-v3-c013-u12; ESC:632:recommendation:prose-v3-c068-u4.
define "Higher Risk":
  "Has Known Diabetes" or "Has CKD" or "Has Known CVD" or "Age" >= 65

define function "Above Target"(O Observation):
  if "Higher Risk" then ("Systolic"(O) >= 130 or "Diastolic"(O) >= 80)
  else ("Systolic"(O) >= 140 or "Diastolic"(O) >= 90)

define "Earlier Visit Above Target":
  exists ([Observation: "BP Panel"] O
    where O.status in {'final', 'amended'}
      and O.issued before start of "Today"
      and O.issued after ("Consult Start" - 12 months)
      and "Above Target"(O))

define "R5b Fires":
  not "Is Teleconsult"
  and not "R5a Fires"
  and exists "Today BP"
  and AllTrue("Today BP" O return all "Above Target"(O))
  and (Count("Today BP") >= 2 or "Earlier Visit Above Target")

define "R5b Is Treated": exists "Current"([MedicationRequest: "Antihypertensives"])

define "R5b Covered By Record":
  "R5b Fires" and "Regimen Changed"([MedicationRequest: "Antihypertensives"])

// ---------- 5c BP not recorded ----------
define "R5c Fires":
  not "Is Teleconsult"
  and "Has Known Hypertension"
  and not exists "Today BP"
  and "Minutes Into Consult" >= 5

// Covered: a BP enters today's vitals (or is read out and extracted), so Fires turns false.

// ---------- 5d Low sugar ----------
// Sources: EVEN:1551:protocol_lines[45]; WHO:1104:recommendation:prose-v3-c003-u55.
define "Low Glucose 30d":
  ("Since"([Observation: "Glucose"], 30 days)) O where "Num"(O) < 70

define "R5d Fires":
  exists "Low Glucose 30d"
  and exists "Current"([MedicationRequest: "Hypoglycaemia Risk Drugs"])

define "R5d Is Level 2": exists ("Low Glucose 30d" O where "Num"(O) < 54)

define "R5d Covered By Record":
  "R5d Fires" and "Regimen Changed"([MedicationRequest: "Hypoglycaemia Risk Drugs"])

// ---------- 5e Severe anaemia ----------
// Sources: EVEN:1578:image_lines[14], [15]; ESC:637:recommendation:prose-v3-c084-u5. Even puts severe anaemia below 70 g/L in pregnancy and children under 5.
define "Latest Hb": "Latest Within"([Observation: "Haemoglobin"], "DefaultLabWindow")

define "R5e Fires": "Num"("Latest Hb") < 8
define "R5e Below Transfusion Threshold": "Num"("Latest Hb") < 7

define "R5e Covered By Record":
  "R5e Fires" and "Ordered Today"([ServiceRequest: "Anaemia Workup"])

// ---------- 5f Kidney failure range ----------
// Sources: EVEN:1586:protocol_lines[15]; ICMR:98:recommendation:prose-v3-c001-u50.
define "Latest eGFR": "Latest Within"([Observation: "eGFR"], "DefaultLabWindow")

define "R5f Fires":
  "Num"("Latest eGFR") < 30 and not "Under Nephrology"

// Covered: a nephrology referral today makes "Under Nephrology" true, so Fires turns false.

// ---------- 5g Severe lipids ----------
// Sources: EVEN:1553:protocol_lines[47]; EVEN:1553:protocol_lines[2]; EVEN:1553:protocol_lines[18].
define "Latest TG": "Latest Within"([Observation: "Triglycerides"], "DefaultLabWindow")
define "Latest LDL": "Latest Within"([Observation: "LDL"], "DefaultLabWindow")
define "Latest Total Cholesterol": "Latest Within"([Observation: "Total Cholesterol"], "DefaultLabWindow")

define "R5g TG": "Num"("Latest TG") > 880
define "R5g LDL": "Num"("Latest LDL") > 190                 // fires even on a high-intensity statin
define "R5g Total": "Num"("Latest Total Cholesterol") > 290

define "R5g Fires": "R5g TG" or "R5g LDL" or "R5g Total"

define "R5g Covered By Record":
  "R5g Fires" and "Regimen Changed"([MedicationRequest: "Lipid Lowering Drugs"])

// ---------- 5h Other critical values (lab half) ----------
define "R5h Findings":
  ("Since"([Observation], "DefaultLabWindow")) O
    where exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Critical High"
                                     or FHIRHelpers.ToConcept(I) ~ "Critical Low")
      and not (FHIRHelpers.ToConcept(O.code) in "Rule-Owned Labs")   // 5d-5g own these

define "R5h Fires": exists "R5h Findings"

// Covered: spoken question only. The vitals half waits for the critical-tag check.

// ---------- 3a Diabetes not recorded ----------
// Sources: EVEN:1551:protocol_lines[9]; ICMR:439:1:node:m2. Note: EVEN:1551:protocol_lines[3] wants FBS plus a repeat HbA1c before diagnosis; wording should say "possible diabetes, confirm".
define "R3a Fires":
  exists (("Since"([Observation: "HbA1c"], 24 months)) O where "Num"(O) >= 6.5)
  and not "Has Diabetes Dx"

// Covered: diabetes added to the diagnosis list, so Fires turns false.

// ---------- 3b HbA1c due ----------
// Sources: EVEN:1551:protocol_lines[34]; ICMR:439:1:node:m9. V ruling 17 Dec: follow ICMR.
define "Latest HbA1c Ever": "Latest"([Observation: "HbA1c"])

define "R3b Fires":
  "Has Known Diabetes"
  and ("Latest HbA1c Ever" is null
       // V ruling 17 Dec: follow ICMR (ICMR:439:1:node:m9): 3-monthly if uncontrolled (7% or more, target per m7), else 6-monthly
       or ("Num"("Latest HbA1c Ever") >= 7 and "Latest HbA1c Ever".issued before ("Consult Start" - 90 days))
       or ("Num"("Latest HbA1c Ever") < 7 and "Latest HbA1c Ever".issued before ("Consult Start" - 6 months)))

define "R3b Covered By Record":
  "R3b Fires" and "Ordered Today"([ServiceRequest: "HbA1c"])

// ---------- 3c Treatment change due ----------
// Sources: EVEN:1551:protocol_lines[38]; SIGN:700:recommendation:prose-v3-c003-u16.
define "Latest HbA1c 90d": "Latest Within"([Observation: "HbA1c"], 90 days)

define "Unchanged Reason Recorded":
  exists ([Observation: "Treatment Unchanged Reasons"] R where R.issued during "ConsultPeriod")
  or exists "Active"([Condition: "Treatment Unchanged Reasons"])   // e.g. frailty, relaxed target

define "R3c Fires":
  "Num"("Latest HbA1c 90d") >= 8
  and not "Regimen Changed"([MedicationRequest: "Diabetes Medicines"])
  and not "Changed Within"([MedicationRequest: "Diabetes Medicines"], 90 days)
  and not "Unchanged Reason Recorded"

// Covered: a regimen change or a recorded reason, so Fires turns false.

// ---------- 3d Internal medicine care ----------
define "R3d Fires":
  "Is GP Consult"
  and "Num"("Latest HbA1c 90d") >= 8
  and not "Under Internal Medicine"

define "R3d Above 10": "Num"("Latest HbA1c 90d") > 10   // wording: "needed" vs "advised"

// Covered: an IM referral today makes "Under Internal Medicine" true.

// ---------- 3e Annual kidney screen ----------
// Sources: EVEN:1551:protocol_lines[42]; ICMR:439:1:node:m9; WHO:1104:recommendation:prose-v3-c005-u9.
define "R3e UACR Missing": not exists "Since"([Observation: "UACR"], 12 months)
define "R3e eGFR Missing": not exists "Since"([Observation: "eGFR"], 12 months)

define "R3e Fires":
  "Has Type 2 Diabetes" and ("R3e UACR Missing" or "R3e eGFR Missing")

define "R3e Covered By Record":
  "R3e Fires"
  and (not "R3e UACR Missing" or "Ordered Today"([ServiceRequest: "UACR"]))
  and (not "R3e eGFR Missing" or "Ordered Today"([ServiceRequest: "eGFR"])
                              or "Ordered Today"([ServiceRequest: "Creatinine"]))

// ---------- 3f Lipid target ----------
// Sources: EVEN:1553:protocol_lines[10], [11]; EVEN:1553:protocol_lines[53]; ESC:647:recommendation:prose-v3-c037-u14.
// Discrepancy: rule uses LDL >= 70 for all; Even uses 77 in established CVD and 100 without CVD.
define "R3f Fires":
  ("Has Known Diabetes" or "Has Known CVD")
  and ("Num"("Latest LDL") >= 70 or "Num"("Latest TG") >= 150)

define "R3f On Max Statin":   // wording: "consider ezetimibe"
  exists (("Current"([MedicationRequest: "Statins"])) M
    where ("Med"(M).display contains 'atorvastatin' and "Dose"(M) >= 80 'mg')
       or ("Med"(M).display contains 'rosuvastatin' and "Dose"(M) >= 40 'mg'))

define "R3f Covered By Record":
  "R3f Fires" and "Regimen Changed"([MedicationRequest: "Lipid Lowering Drugs"])

// ---------- 3g Screening due ----------
define "Latest BP Panel":
  Last(([Observation: "BP Panel"]) O
       where O.status in {'final', 'amended', 'corrected'} and O.issued is not null
       sort by FHIRHelpers.ToDateTime(issued))

// Sources: ICMR:439:1:node:m12; WHO:1104:recommendation:prose-v3-c006-au3. Even (EVEN:1551:protocol_lines[2]) screens all nonpregnant adults; V ruled 17 Dec to follow ICMR.
// V ruling 17 Dec: diabetes screening follows ICMR (ICMR:439:1:node:m12): overweight adults with a risk factor.
define "ICMR Screening Eligible":
  "Num"("Latest"([Observation: "BMI"])) >= 23
  and (exists "Active"([Condition: "FH Diabetes"])
       or "Has Known CVD"
       or "Has Known Hypertension"
       or "Systolic"("Latest BP Panel") >= 140      // v0.3.1 F6: BP is stored as panel components
       or "Diastolic"("Latest BP Panel") >= 90
       or "Num"("Latest TG") > 250
       or ("Sex" = 'male' and "Num"("Latest"([Observation: "HDL"])) < 40)
       or ("Sex" = 'female' and "Num"("Latest"([Observation: "HDL"])) < 50)
       or exists "Active"([Condition: "PCOS"])
       or exists "Active"([Condition: "Physically Inactive"]))

define "R3g HbA1c Due":
  Coalesce("ICMR Screening Eligible", false)
  and not exists "Since"([Observation: "HbA1c"], 24 months)

define "R3g Lipid Due":
  ("Age" >= 40 or "Has Known Hypertension" or "Has Family History Early CVD")
  and not exists "Valid"([Observation: "LDL"])
  and not exists "Valid"([Observation: "Total Cholesterol"])

define "R3g Fires":
  "Age" >= 18   // eligibility now sits in "ICMR Screening Eligible"
  and not "Has Known Diabetes"
  and ("R3g HbA1c Due" or "R3g Lipid Due")

define "R3g Covered By Record":
  "R3g Fires"
  and (not "R3g HbA1c Due" or "Ordered Today"([ServiceRequest: "HbA1c"]))
  and (not "R3g Lipid Due" or "Ordered Today"([ServiceRequest: "LDL"])
                           or "Ordered Today"([ServiceRequest: "Total Cholesterol"]))

// Pharmacy list L12 arrives as two terminology functions:
//   MaxDays(code)            -> Integer, the drug's maximum duration
//   IndicationOK(code, dxs)  -> Boolean, a diagnosis on the record matches
// Specialty investigations (L13) arrive as RequiredInvestigationPresent(procedure).
// They are external functions, not CQL, and are unit-tested separately.
// v0.2.0 adapter hook stubs (replaced at runtime by Pulse/pharmacy L12/L13 terminology adapter):
// v0.3.1 F4: stubs return null, so the clauses that use them cannot fire until the adapter
// supplies lists L12 and L13 (fail closed).
define function "MaxDays"(code System.Concept):
  null as Integer

define function "IndicationOK"(code System.Concept, dxs List<Condition>):
  null as Boolean

define function "RequiredInvestigationPresent"(procedure System.Concept):
  null as Boolean

// ---------- M1 Spoken medicine feed (pipeline, no nudge) ----------
define "M1 Spoken Not On Record":
  [MedicationStatement] S
    where S.dateAsserted during "ConsultPeriod"
      and not exists (([MedicationRequest] M where M.status in {'active', 'draft'}) M
        where "Med"(M) ~ FHIRHelpers.ToConcept(S.medication as FHIR.CodeableConcept))
// Each result is sent to even-ddi as a patient-reported medicine.

// ---------- 1i Scheduled drug review ----------
// Source: EVEN:1591:red_flag_medicines[1]. Needs Schedule H1 and X list (L12).
define "Scheduled In Draft": "Draft"([MedicationRequest: "Schedule H1 And X"])

define function "Duration Days"(M MedicationRequest):
  FHIRHelpers.ToQuantity(M.dispenseRequest.expectedSupplyDuration).value

define "R1i Repeat Pattern":
  Count(([MedicationRequest: "Schedule H1 And X"] M
          where M.status in {'active', 'completed'}
            and M.authoredOn before "Consult Start"
            and M.authoredOn after ("Consult Start" - 6 months)) M     // v0.3.1 F7: 6-month window
        return date from M.authoredOn) >= 2      // 2 of the last 3 visits, refined by the adapter

define "R1i Fires":
  exists "Scheduled In Draft"
  and ("Age" >= 60
       or exists ("Scheduled In Draft" M where "Duration Days"(M) > MaxDays("Med"(M)))
       or "R1i Repeat Pattern"
       or exists ("Scheduled In Draft" M where not IndicationOK("Med"(M), "Active"([Condition]))))

// Covered: the drug leaves the draft, the duration is cut, or a matching diagnosis is added.

// ---------- 1j Antibiotic for viral illness ----------
// Sources: EVEN:1570:protocol_lines[11]; EVEN:1591:opd_parameters[3]; EVEN:1591:zero_tolerance[3]; ICMR:68:1:node:m18.
define function "Diagnosed Today"(conds List<Condition>):
  conds C where C.recordedDate during "ConsultPeriod"

define "R1j Viral Diagnosis Today":
  exists "Diagnosed Today"([Condition: "Viral URTI"])
  or exists "Diagnosed Today"([Condition: "Undifferentiated Fever"])

define "R1j Antibiotic Not SOS":
  ("Draft"([MedicationRequest: "Systemic Antibiotics"])) M
    where not exists (M.dosageInstruction D
                      where D.asNeeded as FHIR.boolean = true and D.patientInstruction is not null)

// V ruling 17 Dec: sore throat with Centor 3+ or FeverPAIN 2+ is exempt (ICMR sore throat ICMR:68:1:node:m18, NICE NG84 NICE:1190:recommendation:prose-v3-c000-u9).
// A score said aloud and not recorded reaches the rule through the spoken check.
define "R1j Sore Throat Exempt":
  exists ([Observation: "Centor Score"] O where O.issued during "ConsultPeriod" and "Num"(O) >= 3)
  or exists ([Observation: "FeverPAIN Score"] O where O.issued during "ConsultPeriod" and "Num"(O) >= 2)

define "R1j Fires":
  exists "R1j Antibiotic Not SOS"
  and "R1j Viral Diagnosis Today"
  and not exists "Diagnosed Today"([Condition: "Bacterial Focus"])
  and not "R1j Sore Throat Exempt"

// Covered: antibiotic removed, made SOS with conditions, or a bacterial diagnosis added.

// ---------- 2a Surgery advised without urgency or indication ----------
// Sources: EVEN:1516:procedure_indications[0]; EVEN:1591:ipd_parameters[2]; EVEN:1591:zero_tolerance[4].
define "Surgery Advised Today":
  [ServiceRequest: "Surgical Procedures"] S
    where S.authoredOn during "ConsultPeriod" and S.status in {'draft', 'active'}

define "R2a Fires":
  exists ("Surgery Advised Today" S
    where S.priority is null                          // urgency category
       or not exists S.reasonCode and not exists S.reasonReference   // indication
       or not RequiredInvestigationPresent(FHIRHelpers.ToConcept(S.code)))

// Covered: the fields are filled or the investigation is ordered, so Fires turns false.

// ---------- 2b Surgical counselling ----------
// Sources: EVEN:1515:form_fields; EVEN:1591:opd_parameters[4].
define "R2b Fires": exists "Surgery Advised Today"

define "R2b Follow-up Date Set":
  exists ([Appointment] A where A.created during "ConsultPeriod" and A.start after "Consult Start")
// Items 1-4 (procedure, risks, stay and recovery, cost and insurance) are spoken-only.
// The display layer shows 2b 2 minutes after "Surgery Advised Today", listing uncovered items.

// ---------- 3h HbA1c above 9% standard ----------
// Sources: EVEN:1591:opd_parameters[1]; NICE:1130:recommendation:prose-v3-c023-u3.
define "Diabetes Classes After Draft":   // refute D12: whole regimen after today, not the draft alone
  Count(distinct (("After Today"([MedicationRequest: "Diabetes Medicines"])) M
          return "Med"(M)))     // the adapter maps each drug to its class code

define "Repeat HbA1c Planned":
  exists ([ServiceRequest: "HbA1c"] R
    where R.authoredOn during "ConsultPeriod"
      and R.status in {'draft', 'active'})

define "R3h Fires":
  "Num"("Latest HbA1c 90d") > 9
  and ("Diabetes Classes After Draft" < 2 or not "Repeat HbA1c Planned")

// When R3h fires, R3c is marked covered (display layer).

// ---------- 6a and 6b Preventive care (off until L14 and L15 arrive) ----------
// Eligibility, intervals and site availability come from the preventive protocol.
// Shape: Eligible(patient, item) and not exists result within Interval(item)
//        and SiteOffers(item) and not "Ordered Today"(item).


// ======================================================================
// v0.3.0: shared suppression guards
// Deterministic record guards only. Visit intent, specialist gating, snooze
// and telemetry quarantine live in the ranker (RANKER_AND_SUPPRESSION_SPEC.md).
// ======================================================================

// "Sex" is used by 3g in v0.2.0 but never defined there. Added so the library can compile.
define "Sex": FHIRHelpers.ToString(Patient.gender)

define "Has Draft Today": exists "Draft"([MedicationRequest])

// v0.3.1 F2: the regimen after today is the current list plus the draft, minus drugs stopped today.
// (Pulse drafts are not full regimens, so a drug missing from the draft is still current.)
define function "Stopped Today"(meds List<MedicationRequest>):
  meds M where M.status = 'stopped' and M.authoredOn during "ConsultPeriod"

define function "After Today"(meds List<MedicationRequest>):
  (("Current"(meds)) C where not exists (("Stopped Today"(meds)) S where "Med"(S) ~ "Med"(C)))
  union "Draft"(meds)

// Any prescription or spoken medicine, used for "ever on" checks.
define function "Ever On"(meds List<MedicationRequest>):
  exists (meds M where M.status in {'active', 'completed', 'stopped'})

// Futility, palliative care, frailty or a recorded relaxed target.
// Generalises 3c's "Unchanged Reason Recorded".
// Source: EVEN:1551:image_lines[14] (very complex/poor health: avoid reliance on A1C).
define "Futility Or Relaxed Goals":
  exists "Active"([Condition: "Palliative Or Frailty"])
  or exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Palliative Or Frailty")
                            and E.period starts after ("Consult Start" - 12 months))
  or "Unchanged Reason Recorded"

// A settling window after a regimen change. Generalises 3c's "Changed Within" (90 days).
// days is 14 to 90 per clinical axis (see the parameters above).
define function "Recently Changed Within"(meds List<MedicationRequest>, lookback System.Quantity):
  "Changed Within"(meds, lookback)       // v0.3.1 F1: new drugs and dose changes only, not refills
  or "Regimen Changed"(meds)

// ---------- Prior intolerance or contraindication ----------
define function "Allergy Or Intolerance To"(meds List<MedicationRequest>):
  exists ([AllergyIntolerance] A
    with meds M
    such that FHIRHelpers.ToConcept(A.code) ~ "Med"(M)
      and (A.clinicalStatus is null or exists (A.clinicalStatus.coding C where C.code = 'active')))

// ACEi: angioedema, ACEi cough, hyperkalaemia. Source: EVEN:1552:protocol_lines[57] (ACEIs have side effects of dry cough).
define "ACEi Intolerance":
  "Allergy Or Intolerance To"([MedicationRequest: "ACE Inhibitors"])
  or exists "Active"([Condition: "Angioedema"])
  or exists "Active"([Condition: "ACE Inhibitor Cough"])
  or exists "Active"([Condition: "Hyperkalaemia"])

define "ARB Intolerance":
  "Allergy Or Intolerance To"([MedicationRequest: "ARBs"])
  or exists "Active"([Condition: "Hyperkalaemia"])

define "RAS Blocker Contraindicated":
  ("ACEi Intolerance" and "ARB Intolerance")
  or "Possible Pregnancy"

// Statin: CPK > 5x ULN, pregnancy, breastfeeding.
// Sources: EVEN:1553:protocol_lines[38] (CPK > 5 times, do not start),
//          EVEN:1553:protocol_lines[40] (contraindicated in pregnancy and breastfeeding).
// The ULN comes from the lab's reference range on the Observation.
define "Latest CPK": "Latest"([Observation: "CPK"])

define "CPK Above 5x ULN":
  "Latest CPK" is not null
  and "Latest CPK".referenceRange is not null
  and "Num"("Latest CPK") > 5 * FHIRHelpers.ToQuantity(First("Latest CPK".referenceRange).high).value

define "Statin Intolerance Or Contraindication":
  "Allergy Or Intolerance To"([MedicationRequest: "Statins"])
  or "CPK Above 5x ULN"
  or "Possible Pregnancy"
  or "Planned Pregnancy Stated"
  or "Is Breastfeeding"

// Anticoagulation: active major bleeding or GI bleeding in the last 12 months.
define "Anticoagulation Bleed Risk Active":
  exists "Active"([Condition: "GI Bleeding"])
  or exists ([Observation: "FOBT Or FIT"] O
       where O.status in {'final', 'amended', 'corrected'}
         and O.issued after ("Consult Start" - 12 months)
         and exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Abnormal" or FHIRHelpers.ToConcept(I) ~ "Very Abnormal"
            or FHIRHelpers.ToConcept(I) ~ "High" or FHIRHelpers.ToConcept(I) ~ "Critical High"))

// Metformin: dialysis or end-stage kidney disease.
define "On Dialysis Or ESKD": exists "Active"([Condition: "Dialysis Or ESKD"])

// ---------- Improving trajectory (shadow-tunable) ----------
define "Latest HbA1c Any": "Latest"([Observation: "HbA1c"])

define "Prior HbA1c 180d":
  Last(("Since"([Observation: "HbA1c"], 180 days)) O
       where FHIRHelpers.ToDateTime(O.issued) before FHIRHelpers.ToDateTime("Latest HbA1c Any".issued) sort by FHIRHelpers.ToDateTime(issued))

define "HbA1c Improving":
  "Prior HbA1c 180d" is not null
  and "Latest HbA1c Any".issued after ("Consult Start" - 90 days)
  and ("Num"("Prior HbA1c 180d") - "Num"("Latest HbA1c Any")) >= "HbA1c Improve Drop".value

define "Latest LDL Any": "Latest"([Observation: "LDL"])

define "Prior LDL 365d":
  Last(("Since"([Observation: "LDL"], 365 days)) O
       where FHIRHelpers.ToDateTime(O.issued) before FHIRHelpers.ToDateTime("Latest LDL Any".issued) sort by FHIRHelpers.ToDateTime(issued))

define "LDL Improving":
  "Prior LDL 365d" is not null
  and "Latest LDL Any".issued after ("Consult Start" - 180 days)
  and "Num"("Latest LDL Any") <= "Num"("Prior LDL 365d") * (1 - "LDL Improve Drop".value / 100)

// ---------- Noise band (shadow-tunable) ----------
// BP above target only inside the noise band, e.g. target 140 and reading 141-145.
define function "Within Noise Band BP"(O Observation):
  "Above Target"(O)
  and (if "Higher Risk"
       then ("Systolic"(O) < 130 + "BP Noise Band SBP" and "Diastolic"(O) < 80 + "BP Noise Band DBP")
       else ("Systolic"(O) < 140 + "BP Noise Band SBP" and "Diastolic"(O) < 90 + "BP Noise Band DBP"))

// ---------- Therapeutic equivalents ----------
// ARNI stands in for ACEi/ARB in HFrEF.
define "On ARNI": exists "After Today"([MedicationRequest: "ARNI"])

define "On RAS Blocker Or ARNI":
  exists "After Today"([MedicationRequest: "ACE Inhibitors"])
  or exists "After Today"([MedicationRequest: "ARBs"])
  or "On ARNI"

// Ezetimibe or PCSK9 inhibitor stands in for a statin when the statin is not tolerated.
// Source: NICE:1098:recommendation:prose-v3-c007-u23 (offer ezetimibe instead of statin when contraindicated or not tolerated).
define "On Statin Or Equivalent":
  exists "After Today"([MedicationRequest: "Statins"])
  or exists "After Today"([MedicationRequest: "Ezetimibe"])
  or exists "After Today"([MedicationRequest: "PCSK9 Inhibitors"])

define "On Anticoagulant": exists "After Today"([MedicationRequest: "Oral Anticoagulants"])

// ---------- Specialty care (for coverage, and for ranker gating) ----------
define "Seen By Cardiology 12m":
  exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Cardiology")
                         and E.period starts after ("Consult Start" - 12 months))   // refute D8: includes today's consult

define "Under Cardiology":
  "Seen By Cardiology 12m" or "Ordered Today"([ServiceRequest: "Cardiology"])

define "Under Endocrinology":
  exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Endocrinology")
                         and E.period starts after ("Consult Start" - 12 months))
  or "Ordered Today"([ServiceRequest: "Endocrinology"])

// ---------- Shared facts for the new rules ----------
define "Latest eGFR Any": "Latest"([Observation: "eGFR"])
define "Latest eGFR 12m": "Latest Within"([Observation: "eGFR"], 12 months)
define "Latest Potassium": "Latest"([Observation: "Potassium"])
define "Latest UACR 12m": "Latest Within"([Observation: "UACR"], 12 months)
define "Has Atrial Fibrillation": exists "Active"([Condition: "Atrial Fibrillation"])
define "Has Heart Failure": exists "Active"([Condition: "Heart Failure"])
define "Has HFrEF":
  exists "Active"([Condition: "HFrEF"])
  or ("Has Heart Failure" and exists ([Observation: "LVEF"] O where "Num"(O) <= 40))
define "Has Prior MI": exists "Active"([Condition: "Prior MI"])

// Refute D10: CHA2DS2-VASc counts prior stroke/TIA and vascular disease ever, not only active entries.
define "Has Stroke Or TIA": exists [Condition: "Stroke Or TIA"]
define "Has Vascular Disease Not Stroke":
  exists ([Condition: "Known CVD"] C where not (FHIRHelpers.ToConcept(C.code) in "Stroke Or TIA"))

define "CHA2DS2-VASc Recorded": "Latest"([Observation: "CHA2DS2-VASc Score"])

// Fallback when no score is recorded: count the coded factors that the record can show.
// Vascular disease (V) and sex (Sc) are the only ones not fully coded; sex is included.
define "AF Stroke Risk Factors":
  (if "Has Heart Failure" then 1 else 0)
  + (if "Has Known Hypertension" then 1 else 0)
  + (if "Age" >= 75 then 2 else if "Age" >= 65 then 1 else 0)
  + (if "Has Known Diabetes" then 1 else 0)
  + (if "Has Stroke Or TIA" then 2 else 0)                  // v0.3.1 F5: S2
  + (if "Has Vascular Disease Not Stroke" then 1 else 0)     // V: MI, PAD, aortic plaque
  + (if "Is Female" then 1 else 0)

define "AF Anticoagulation Indicated":
  if "CHA2DS2-VASc Recorded" is not null then "Num"("CHA2DS2-VASc Recorded") >= 2
  else "AF Stroke Risk Factors" >= 2


// ======================================================================
// v0.3.0: KG-backed rules C1-C5, C7-C16
// C6 (rising creatinine on an ACE inhibitor or ARB during acute gastroenteritis,
// EVEN:1564:protocol_lines[16]) is omitted: it depends on the acute illness and
// the spoken plan, which the record does not hold.
// Each rule: Fires -> Suppressed -> Eligible = Fires and not Suppressed; Covered By Record.
// ======================================================================

// ---------- C1 Metformin at eGFR < 30 (T0) ----------
// Sources: EVEN:1551:protocol_lines[42] (Even: metformin can be used at eGFR >= 30);
//          ICMR:98:recommendation:prose-v3-c000-u49 (Do not use metformin if eGFR < 30).
// Rationale: lactic acidosis. Possible overlap with 1b CKD if metformin is on list L1 (even-ddi).
define "RC1 Fires":
  "Num"("Latest eGFR 12m") < 30
  and exists "After Today"([MedicationRequest: "Metformin"])

define "RC1 Suppressed": false   // no outcome-neutral exception while metformin continues; reasons are handled by snooze

define "RC1 Eligible": "RC1 Fires" and not "RC1 Suppressed"

// Covered: metformin stopped today. Its absence from a Pulse draft is not a stop (v0.3.1 F2).
// Stopping removes it from "After Today", so Covered cannot depend on Fires (F3).
define "RC1 Covered By Record":
  "Num"("Latest eGFR 12m") < 30
  and exists "Current"([MedicationRequest: "Metformin"])
  and exists "Stopped Today"([MedicationRequest: "Metformin"])
  and not exists "After Today"([MedicationRequest: "Metformin"])        // refute D1: no metformin left
// Spoken question: Did the doctor stop or change the metformin, or state why it continues?

// ---------- C2 New metformin start at eGFR < 45 (T1) ----------
// Source: EVEN:1551:protocol_lines[42] (do not initiate metformin at eGFR < 45; reassess below 45).
define "RC2 Fires":
  "Num"("Latest eGFR 12m") >= 30
  and "Num"("Latest eGFR 12m") < 45
  and exists "Started"([MedicationRequest: "Metformin"])

define "RC2 Suppressed": "On Dialysis Or ESKD"

define "RC2 Eligible": "RC2 Fires" and not "RC2 Suppressed"

// Covered: the new metformin leaves the draft, so "Started" and Fires turn false (v0.3.1 F3: no separate record check).
define "RC2 Covered By Record": false
// Spoken question: Did the doctor change the new metformin, or state why it is safe at this eGFR?

// ---------- C3 Anticoagulant started or dose-changed without renal function (T0) ----------
// Source: EVEN:1591:red_flag_medicines[0] (anticoagulants: renal function and weight on file for DOAC dosing).
define "RC3 Anticoagulant Changed":
  exists "Started"([MedicationRequest: "Oral Anticoagulants"])
  or (exists "Draft"([MedicationRequest: "Oral Anticoagulants"])
      and "Regimen Changed"([MedicationRequest: "Oral Anticoagulants"]))

define "RC3 Fires":
  "RC3 Anticoagulant Changed"
  and not exists "Since"([Observation: "Creatinine"], 12 months)
  and not exists "Since"([Observation: "eGFR"], 12 months)

define "RC3 Suppressed": false   // safety check: active bleeding does not remove the need for a renal-dose check

define "RC3 Eligible": "RC3 Fires" and not "RC3 Suppressed"

define "RC3 Covered By Record":
  "RC3 Eligible"
  and ("Ordered Today"([ServiceRequest: "Creatinine"]) or "Ordered Today"([ServiceRequest: "eGFR"]))
// Spoken question: Did the doctor order or review a creatinine or eGFR for the anticoagulant dose?

// ---------- C4 ACE inhibitor and ARB together (T0) ----------
// Sources: NICE:1058:recommendation:prose-v3-c006-u34 (do not offer combination of RAS antagonists);
//          ESC:632:recommendation:prose-v3-c065-u7 (hyperkalaemia and AKI without added benefit).
// 1f only catches two drugs of the same class.
define "RC4 Fires":
  exists "After Today"([MedicationRequest: "ACE Inhibitors"])
  and exists "After Today"([MedicationRequest: "ARBs"])

define "RC4 Suppressed": false   // no outcome-neutral exception; a recorded reason is handled by snooze

define "RC4 Eligible": "RC4 Fires" and not "RC4 Suppressed"

// Covered: one of the pair stopped today (v0.3.1 F2, F3).
define "RC4 Covered By Record":
  (exists "Current"([MedicationRequest: "ACE Inhibitors"]) or exists "Draft"([MedicationRequest: "ACE Inhibitors"]))
  and (exists "Current"([MedicationRequest: "ARBs"]) or exists "Draft"([MedicationRequest: "ARBs"]))
  and (exists "Stopped Today"([MedicationRequest: "ACE Inhibitors"]) or exists "Stopped Today"([MedicationRequest: "ARBs"]))
  and not (exists "After Today"([MedicationRequest: "ACE Inhibitors"]) and exists "After Today"([MedicationRequest: "ARBs"]))   // refute D2
// Spoken question: Did the doctor stop one of the ACE inhibitor or ARB, or state a reason to keep both?

// ---------- C5 Potassium and kidney check 1-2 weeks after starting an ACE inhibitor or ARB (T1) ----------
// Sources: EVEN:1552:protocol_lines[57] (within 1 to 2 weeks after initiation and 3 monthly);
//          NICE:1058:recommendation:prose-v3-c006-u53.
// Extends 1d, which checks only the 12 months before the start.
define "RAS Prescriptions":
  [MedicationRequest: "ACE Inhibitors"] union [MedicationRequest: "ARBs"]

// v0.3.1 F1: a start is a prescription with no ACE inhibitor or ARB of the same drug in the 365 days before it.
define "RAS New Starts":
  "RAS Prescriptions" M
    where M.status in {'active', 'completed'}
      and M.authoredOn after ("Consult Start" - 90 days)
      and M.authoredOn before ("Consult Start" - 14 days)
      and "Previous Rx"("RAS Prescriptions", M) is null
      and "Record Predates"(M)                 // refute D6: first prescription seen is a start only if Even's record is older

define "RAS Started Recently": exists "RAS New Starts"

define "RAS Start Date":
  Min("RAS New Starts" M return FHIRHelpers.ToDateTime(M.authoredOn))

define "RC5 Fires":
  "RAS Started Recently"
  and not exists ([Observation: "Potassium"] O where O.issued after "RAS Start Date")
  and not exists ([Observation: "Creatinine"] O where O.issued after "RAS Start Date")

define "RC5 Suppressed":
  not exists "After Today"([MedicationRequest: "ACE Inhibitors"])
  and not exists "After Today"([MedicationRequest: "ARBs"])

define "RC5 Eligible": "RC5 Fires" and not "RC5 Suppressed"

define "RC5 Covered By Record":
  "RC5 Eligible"
  and ("Ordered Today"([ServiceRequest: "Potassium"]) or "Ordered Today"([ServiceRequest: "Creatinine"]))
// Spoken question: Did the doctor order or plan a potassium or kidney test after the ACE inhibitor or ARB was started?

// ---------- C7 High potassium on a RAS blocker or MRA (T1) ----------
// Source: SIGN:690:recommendation:prose-v3-c009-u14 (serum potassium > 5.0 mmol/l).
// Overlaps 5h only when the lab flags the result as critical.
define "RC7 Fires":
  "Num"("Latest Within"([Observation: "Potassium"], "DefaultLabWindow")) > 5.0
  and (exists "After Today"([MedicationRequest: "ACE Inhibitors"])
       or exists "After Today"([MedicationRequest: "ARBs"])
       or exists "After Today"([MedicationRequest: "MRAs"])
       or "On ARNI")

// A later normal potassium becomes the latest value, so Fires turns false by itself.
define "RC7 Suppressed": "Latest Within"([Observation: "Potassium"], "DefaultLabWindow").issued before ("Consult Start" - 30 days)

define "RC7 Eligible": "RC7 Fires" and not "RC7 Suppressed"

define "RC7 Covered By Record":
  "RC7 Eligible"
  and ("Regimen Changed"([MedicationRequest: "ACE Inhibitors"])
       or "Regimen Changed"([MedicationRequest: "ARBs"])
       or "Regimen Changed"([MedicationRequest: "MRAs"])
       or "Ordered Today"([ServiceRequest: "Potassium"]))
// Spoken question: Did the doctor discuss the high potassium, repeat the test, or change the medicine?

// ---------- C8 Atrial fibrillation without anticoagulation (T2) ----------
// Sources: ICMR:1:1:node:m28 (anti-coagulants in all except limited period with reversible etiology and score < 2);
//          NICE:1047:recommendation:prose-v3-c002-u7 (offer DOAC at CHA2DS2-VASc >= 2).
define "RC8 Fires":
  "Has Atrial Fibrillation"
  and "AF Anticoagulation Indicated"
  and not "On Anticoagulant"

define "RC8 Suppressed":
  "Seen By Cardiology 12m"            // V ruling 18 Dec 2026 (Q1): a cardiology visit in the last year suppresses C8, C11, C12, C14
  or "Anticoagulation Bleed Risk Active"
  or "Allergy Or Intolerance To"([MedicationRequest: "Oral Anticoagulants"])
  or "Futility Or Relaxed Goals"

define "RC8 Eligible": "RC8 Fires" and not "RC8 Suppressed"

define "RC8 Covered By Record":
  "RC8 Eligible"
  and (exists "Draft"([MedicationRequest: "Oral Anticoagulants"]) or "Ordered Today"([ServiceRequest: "Cardiology"]))   // refute D13
// Spoken question: Did the doctor start or plan anticoagulation, or refer to cardiology?

// ---------- C9 Type 2 diabetes with kidney disease and no SGLT2 inhibitor (T2) ----------
// Sources: EVEN:1551:protocol_lines[42] (SGLT2 inhibitor at eGFR >= 20 and urinary albumin >= 20 mg/g);
//          NICE:1058:recommendation:prose-v3-c006-u25.
define "RC9 Fires":
  "Has Type 2 Diabetes"
  and "Num"("Latest eGFR 12m") >= 20
  and ("Has CKD" or "Num"("Latest UACR 12m") >= 20)
  and not exists "After Today"([MedicationRequest: "SGLT2 Inhibitors"])

define "RC9 Suppressed":
  "Allergy Or Intolerance To"([MedicationRequest: "SGLT2 Inhibitors"])
  or "Futility Or Relaxed Goals"
  or "Recently Changed Within"([MedicationRequest: "Diabetes Medicines"], "Settling Window Diabetes")
  or "On Dialysis Or ESKD"
  // V ruling 18 Dec 2026 (Q3): an improving HbA1c does not suppress C9 (SGLT2 is for kidney and heart protection)

define "RC9 Eligible": "RC9 Fires" and not "RC9 Suppressed"

define "RC9 Covered By Record":
  "RC9 Eligible" and exists "Draft"([MedicationRequest: "SGLT2 Inhibitors"])
// Spoken question: Did the doctor start or plan an SGLT2 inhibitor, or state why not?

// ---------- C10 Diabetes with hypertension and albuminuria, no ACE inhibitor or ARB (T2) ----------
// Sources: EVEN:1551:protocol_lines[42]; EVEN:1552:protocol_lines[64];
//          NICE:1058:recommendation:prose-v3-c005-u10.
define "RC10 Fires":
  "Has Known Diabetes"
  and "Has Known Hypertension"
  and "Num"("Latest UACR 12m") >= 30
  and not "On RAS Blocker Or ARNI"

define "RC10 Suppressed":
  "RAS Blocker Contraindicated"
  or "Futility Or Relaxed Goals"
  or "Recently Changed Within"([MedicationRequest: "Antihypertensives"], "Settling Window RAS")

define "RC10 Eligible": "RC10 Fires" and not "RC10 Suppressed"

define "RC10 Covered By Record":
  "RC10 Eligible"
  and (exists "Draft"([MedicationRequest: "ACE Inhibitors"]) or exists "Draft"([MedicationRequest: "ARBs"]))
// Spoken question: Did the doctor start or plan an ACE inhibitor or ARB, or state why not?

// ---------- C11 HFrEF missing a beta blocker or ACE inhibitor/ARB/ARNI (T2) ----------
// Source: EVEN:1552:protocol_lines[61] (established HF should already be taking a cardioselective beta blocker and an ACEi or ARB).
define "RC11 Missing RAS": not "On RAS Blocker Or ARNI"
define "RC11 Missing BB": not exists "After Today"([MedicationRequest: "HF Beta Blockers"])

define "RC11 Fires":
  "Has HFrEF" and ("RC11 Missing RAS" or "RC11 Missing BB")

define "RC11 Suppressed":
  "Seen By Cardiology 12m" or        // V ruling 18 Dec 2026 (Q1)
  ("RC11 Missing RAS" implies "RAS Blocker Contraindicated")
  and ("RC11 Missing BB" implies "Allergy Or Intolerance To"([MedicationRequest: "HF Beta Blockers"]))
  or "Recently Changed Within"([MedicationRequest: "ACE Inhibitors"] union [MedicationRequest: "ARBs"]
                               union [MedicationRequest: "ARNI"] union [MedicationRequest: "HF Beta Blockers"], "Settling Window HF")
  or "Futility Or Relaxed Goals"

define "RC11 Eligible": "RC11 Fires" and not "RC11 Suppressed"

define "RC11 Covered By Record":
  "RC11 Eligible"
  and ("Ordered Today"([ServiceRequest: "Cardiology"])   // refute D13
       
       or ((not "RC11 Missing RAS" or exists "Draft"([MedicationRequest: "ACE Inhibitors"])
                                     or exists "Draft"([MedicationRequest: "ARBs"]) or exists "Draft"([MedicationRequest: "ARNI"]))
           and (not "RC11 Missing BB" or exists "Draft"([MedicationRequest: "HF Beta Blockers"]))))
// Spoken question: Did the doctor start or plan the missing heart failure medicine, or refer to cardiology?

// ---------- C12 Known CVD on no statin (T2) ----------
// Sources: EVEN:1552:image_lines[21] (heart attack or stroke, ever: begin low-dose aspirin and statin);
//          NICE:1098:recommendation:prose-v3-c005-u6 (atorvastatin 80 mg for people with CVD).
// 3f fires only when LDL is measured and above target.
define "RC12 Fires":
  "Has Known CVD" and not "On Statin Or Equivalent"

define "RC12 Suppressed":
  "Seen By Cardiology 12m"            // V ruling 18 Dec 2026 (Q1)
  or "Statin Intolerance Or Contraindication"
  or "Futility Or Relaxed Goals"
  or "Recently Changed Within"([MedicationRequest: "Lipid Lowering Drugs"], "Settling Window Lipid")

define "RC12 Eligible": "RC12 Fires" and not "RC12 Suppressed"

define "RC12 Covered By Record":
  "RC12 Eligible"
  and (exists "Draft"([MedicationRequest: "Statins"]) or exists "Draft"([MedicationRequest: "Ezetimibe"]))
// Spoken question: Did the doctor start or plan a statin, or state why not?

// ---------- C13 Diabetes or CKD on no statin (T2) ----------
// Sources: EVEN:1553:protocol_lines[28] (CKD eGFR < 60 and/or albuminuria: statin indicated);
//          NICE:1098:recommendation:prose-v3-c007-u2 (atorvastatin 20 mg for CVD prevention in CKD).
define "RC13 Fires":
  ("Has Known Diabetes" or "Has CKD")
  and "Age" >= 40
  and not "Has Known CVD"
  and not "On Statin Or Equivalent"

define "RC13 Suppressed":
  "Statin Intolerance Or Contraindication"
  or "Futility Or Relaxed Goals"
  or "Age" >= 80
  or "LDL Improving"
  or "Recently Changed Within"([MedicationRequest: "Lipid Lowering Drugs"], "Settling Window Lipid")

define "RC13 Eligible": "RC13 Fires" and not "RC13 Suppressed"

define "RC13 Covered By Record":
  "RC13 Eligible"
  and (exists "Draft"([MedicationRequest: "Statins"]) or exists "Draft"([MedicationRequest: "Ezetimibe"]))
// Spoken question: Did the doctor start or plan a statin, or state why not?

// ---------- C14 Prior MI missing secondary prevention (T2) ----------
// Sources: EVEN:1552:protocol_lines[62] (post-MI: ACE inhibitor or ARB, beta blocker, aldosterone antagonist);
//          EVEN:1552:image_lines[21]; SIGN:728:recommendation:prose-v3-c010-u2 (aspirin);
//          SIGN:728:recommendation:prose-v3-c010-u3 (statin).
define "RC14 Missing Statin": not "On Statin Or Equivalent"
define "RC14 Missing Antiplatelet":
  not exists "After Today"([MedicationRequest: "Antiplatelets"]) and not "On Anticoagulant"
define "RC14 Missing RAS": not "On RAS Blocker Or ARNI"
// V ruling 18 Dec 2026 (Q2): after MI, a beta blocker is checked only with reduced heart function (HFrEF).
define "RC14 Missing BB": "Has HFrEF" and not exists "After Today"([MedicationRequest: "Beta Blockers"])

define "RC14 Fires":
  "Has Prior MI"
  and ("RC14 Missing Statin" or "RC14 Missing Antiplatelet" or "RC14 Missing RAS" or "RC14 Missing BB")

define "RC14 Suppressed":
  (not "RC14 Missing Statin" or "Statin Intolerance Or Contraindication")
  and (not "RC14 Missing Antiplatelet" or "Anticoagulation Bleed Risk Active"
       or "Allergy Or Intolerance To"([MedicationRequest: "Antiplatelets"]))
  and (not "RC14 Missing RAS" or "RAS Blocker Contraindicated")
  and (not "RC14 Missing BB" or "Allergy Or Intolerance To"([MedicationRequest: "Beta Blockers"]))
  or "Seen By Cardiology 12m"      // V ruling 18 Dec 2026 (Q1); a referral today is coverage, not suppression (F3)

define "RC14 Eligible": "RC14 Fires" and not "RC14 Suppressed"

define "RC14 Covered By Record":
  "RC14 Eligible"
  and ("Regimen Changed"([MedicationRequest: "Statins"])
       or "Regimen Changed"([MedicationRequest: "Antiplatelets"])
       or "Regimen Changed"([MedicationRequest: "ACE Inhibitors"])
       or "Regimen Changed"([MedicationRequest: "ARBs"])
       or "Regimen Changed"([MedicationRequest: "Beta Blockers"])
       or "Ordered Today"([ServiceRequest: "Cardiology"]))
// Spoken question: Did the doctor start or plan the missing post-MI medicine, or refer to cardiology?

// ---------- C15 Dyspepsia with a red flag and no endoscopy referral (T1) ----------
// Source: EVEN:1560:protocol_lines[26] (red flags: unintentional weight loss, stool occult blood +, age > 50 at onset;
//         refer to specialist for upper GI endoscopy).
// Age > 50 at onset cannot be read from the record, so the rule uses current age > 50.
define "RC15 Red Flag":
  exists ([Condition: "Weight Loss"] C where C.recordedDate after ("Consult Start" - 6 months))
  or exists ([Observation: "FOBT Or FIT"] O
       where O.issued after ("Consult Start" - 6 months)
         and exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Abnormal"
                                            or FHIRHelpers.ToConcept(I) ~ "Very Abnormal"))
  or ("Age" > 50 and exists "Diagnosed Today"([Condition: "Dyspepsia"]))

define "RC15 Fires":
  exists "Diagnosed Today"([Condition: "Dyspepsia"]) and "RC15 Red Flag"

// Prior endoscopy is not in the FHIR data model of v0.2.0; a recent endoscopy is handled by snooze.
define "RC15 Suppressed": "Futility Or Relaxed Goals"

define "RC15 Eligible": "RC15 Fires" and not "RC15 Suppressed"

define "RC15 Covered By Record":
  "RC15 Eligible"
  and ("Ordered Today"([ServiceRequest: "Upper GI Endoscopy"]) or "Ordered Today"([ServiceRequest: "Gastroenterology"]))
// Spoken question: Did the doctor refer the patient for upper GI endoscopy or to gastroenterology?

// ---------- C16 Nephrology referral for proteinuria or haematuria in CKD (T2) ----------
// Source: EVEN:1586:protocol_lines[14] (high-grade proteinuria >= 1 g and/or haematuria: nephrology consultation).
// UACR >= 1000 mg/g is used as the record proxy for >= 1 g/day. Extends 5f.
define "RC16 Fires":
  ("Num"("Latest Within"([Observation: "Urine ACR Quantitative"], 12 months)) >= 1000
   or exists ([Condition: "Haematuria"] C where C.recordedDate after ("Consult Start" - 6 months)))
  and "Has CKD"
  and not "Seen By Nephrology 12m"   // v0.3.1 F3

// A urinary infection as the cause of haematuria is judged by the spoken check.
define "RC16 Suppressed": "On Dialysis Or ESKD"

define "RC16 Eligible": "RC16 Fires" and not "RC16 Suppressed"

define "RC16 Covered By Record":
  "RC16 Eligible" and "Ordered Today"([ServiceRequest: "Nephrology"])
// Spoken question: Did the doctor refer the patient to nephrology or plan the kidney workup?
