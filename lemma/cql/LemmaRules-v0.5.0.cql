library LemmaRules version '0.5.0'   // 19 Dec 2026: v0.5.0 is v0.4.2 plus the ADA 2027 Section 9 changes ruled by V (D1-D6, D8-D12, D15; 5d covered-by-record tightened; C9 confirmed-CKD definition; Planned Pregnancy Stated reads the answer); v0.4.2 was the second-refute fixes; v0.4.1 refute fixes N1, N3, N5, G1-G3 (frequency per day default, latest hCG only, hCG unit gating, refuted conditions ignored, 10*9/L platelets); v0.4.1 was the v0.4.0 refute fixes D1-D6, F1-F5, daily-equivalent Freq; v0.4.0 (18 Dec 2026) was v0.3.2 plus the first acute-care batch (A1-A4, A6-A9, A12, A16-A18, A21, A24, A25, A30, A31, A34, A37) and V's rulings 1-13; v0.3.2 was v0.3.0 plus review fixes F1-F7 (change = new drug or dose change, never absence; current regimen = current union draft; covered checks reachable; adapter stubs fail closed; CHA2DS2-VASc stroke = 2; 3g BP from the panel; 1i repeat window)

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
valueset "Avoid Under 18 Fallback": 'https://even.in/fhir/ValueSet/lemma-avoid-under-18-fallback'   // Lemma additions (A20); own URL so it never shadows even-ddi's list
valueset "Unsafe In Breastfeeding": 'https://even.in/fhir/ValueSet/unsafe-breastfeeding' // L4
valueset "Unsafe In Pregnancy": 'https://even.in/fhir/ValueSet/unsafe-pregnancy'   // L5
valueset "Unsafe In Pregnancy Fallback": 'https://even.in/fhir/ValueSet/lemma-unsafe-pregnancy-fallback'   // Lemma additions (A28); own URL so it never shadows even-ddi's list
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


// ================= v0.4.0 additions (18 Dec 2026): acute-care batch =================
// Observation interpretation codes used by the dengue test
code "Positive": 'POS' from "ObsInterpretation"
code "Detected": 'DET' from "ObsInterpretation"
code "Negative": 'NEG' from "ObsInterpretation"
code "Normal": 'N' from "ObsInterpretation"

// Diagnoses (ICD-10-CM; INFERRED for Pulse, see valuesets/ descriptions)
valueset "Dengue": 'https://even.in/fhir/ValueSet/dengue'                              // A90, A91
valueset "Fever Dx": 'https://even.in/fhir/ValueSet/fever-dx'                           // R50.x
valueset "Acute Sinusitis": 'https://even.in/fhir/ValueSet/acute-sinusitis'            // J01.x (A7)
valueset "Acute Diarrhoea": 'https://even.in/fhir/ValueSet/diarrhoea-acute'            // A09, K52.9, R19.7 (A18)
valueset "Spine Pain": 'https://even.in/fhir/ValueSet/spine-pain'                      // M54.x, M50.x, M51.x (A9, A12)
valueset "Animal Bite Or Rabies Exposure": 'https://even.in/fhir/ValueSet/animal-bite' // W54, W55, T14.1, Z20.3 (A16)
valueset "Pneumonia Or LRTI": 'https://even.in/fhir/ValueSet/pneumonia'               // J12-J18, J22 (A8)
valueset "UTI": 'https://even.in/fhir/ValueSet/uti'                                    // N39.0, N30.x, N10-N12 (A24)
valueset "Pyelonephritis": 'https://even.in/fhir/ValueSet/pyelonephritis'              // N10, N12
valueset "Urinary Stone": 'https://even.in/fhir/ValueSet/urinary-stone'                // N20-N23
valueset "Headache": 'https://even.in/fhir/ValueSet/headache-dx'                       // R51, G44, G43 (A21)
valueset "Migraine": 'https://even.in/fhir/ValueSet/migraine'                          // G43
valueset "Acute Cough Or Bronchitis": 'https://even.in/fhir/ValueSet/acute-cough-bronchitis' // R05, J20, J40 (A6)
valueset "Asthma Or COPD": 'https://even.in/fhir/ValueSet/chronic-lung-disease'        // J41-J45, J47
valueset "Hypothyroidism": 'https://even.in/fhir/ValueSet/hypothyroidism'              // E02, E03, E89.0 (A34)
valueset "Thyroid Cancer Or Ablation": 'https://even.in/fhir/ValueSet/thyroid-cancer-ablation'
valueset "Sterilisation Or Hysterectomy": 'https://even.in/fhir/ValueSet/sterilisation-hysterectomy'
valueset "Active Bleeding": 'https://even.in/fhir/ValueSet/bleeding-dx'                // dengue bleeding (A3)

// Labs and vitals (LOINC)
valueset "Dengue Test": 'https://even.in/fhir/ValueSet/dengue-test'
valueset "Platelets": 'https://even.in/fhir/ValueSet/platelets'
valueset "Haematocrit": 'https://even.in/fhir/ValueSet/haematocrit'
valueset "AST Or ALT": 'https://even.in/fhir/ValueSet/ast-alt'
valueset "Body Temperature": 'https://even.in/fhir/ValueSet/body-temperature'          // 8310-5
valueset "Respiratory Rate": 'https://even.in/fhir/ValueSet/respiratory-rate'          // 9279-1
valueset "Oxygen Saturation": 'https://even.in/fhir/ValueSet/spo2'
valueset "TSH": 'https://even.in/fhir/ValueSet/tsh'
valueset "Vitamin D 25-OH": 'https://even.in/fhir/ValueSet/vitamin-d-25oh'
valueset "Pregnancy Test": 'https://even.in/fhir/ValueSet/pregnancy-test'              // result and order codes
valueset "Urine Culture": 'https://even.in/fhir/ValueSet/urine-culture'                // result and order codes

// Medicines (RxNorm ingredients)
valueset "Nitrofurantoin": 'https://even.in/fhir/ValueSet/nitrofurantoin'
valueset "Oral Retinoids": 'https://even.in/fhir/ValueSet/retinoid-oral'               // isotretinoin, acitretin
valueset "Levothyroxine": 'https://even.in/fhir/ValueSet/levothyroxine'
valueset "Vitamin D": 'https://even.in/fhir/ValueSet/vitamin-d'
valueset "Oral Corticosteroids": 'https://even.in/fhir/ValueSet/corticosteroid-oral'
valueset "Rabies Prophylaxis": 'https://even.in/fhir/ValueSet/rabies-prophylaxis'

// ADA 2027 Section 9 class sets (v0.5.0). RxNorm ingredients; teneligliptin and evogliptin by SNOMED; see build_valuesets_v050.py.
valueset "Sulfonylureas": 'https://even.in/fhir/ValueSet/sulfonylurea'
valueset "Glibenclamide": 'https://even.in/fhir/ValueSet/glibenclamide'
valueset "GLP-1 RA": 'https://even.in/fhir/ValueSet/glp1ra'                          // includes tirzepatide (V ruling 19 Dec 2026)
valueset "DPP-4 Inhibitors": 'https://even.in/fhir/ValueSet/dpp4i'
valueset "Saxagliptin Or Alogliptin": 'https://even.in/fhir/ValueSet/dpp4i-hf-risk'
valueset "Pioglitazone": 'https://even.in/fhir/ValueSet/pioglitazone'
valueset "Insulins": 'https://even.in/fhir/ValueSet/insulin'
valueset "Glucagon": 'https://even.in/fhir/ValueSet/glucagon'

// Orders and referrals Pulse must supply (valuesets/pharmacy_and_pulse_todo.json)
valueset "Inpatient Admission": 'https://even.in/fhir/ValueSet/inpatient-admission'
valueset "Sinusitis Bacterial Features": 'https://even.in/fhir/ValueSet/sinusitis-bacterial-features'
valueset "Spine Imaging Or Specialist": 'https://even.in/fhir/ValueSet/spine-imaging-or-specialist'
valueset "Head Imaging Or Neurology": 'https://even.in/fhir/ValueSet/head-imaging-or-neurology'
valueset "Obstetrics Referral": 'https://even.in/fhir/ValueSet/obstetrics-referral'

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
// v0.4.2 (refute G1): every condition read goes through "Not Refuted": verificationStatus refuted or entered-in-error is ignored.
define function "Not Refuted"(conds List<Condition>):
  conds C where not exists (C.verificationStatus.coding V where FHIRHelpers.ToString(V.code) in {'refuted', 'entered-in-error'})

define function "Active"(conds List<Condition>):
  conds C where FHIRHelpers.ToConcept(C.clinicalStatus) ~ "Active"

define "Has Hypertension Dx": exists "Active"(("Not Refuted"([Condition: "Hypertension"])))
define "Has Diabetes Dx": exists "Active"(("Not Refuted"([Condition: "Diabetes"])))
define "Has Type 2 Diabetes": exists "Active"(("Not Refuted"([Condition: "Type 2 Diabetes"])))
define "Has Known CVD": exists "Active"(("Not Refuted"([Condition: "Known CVD"])))
define "Has Liver Disease": exists "Active"(("Not Refuted"([Condition: "Liver Disease"])))
define "Has QT Risk Condition": exists "Active"(("Not Refuted"([Condition: "QT Risk Conditions"])))
define "Has Family History Early CVD": exists "Active"(("Not Refuted"([Condition: "Family History Early CVD"])))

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
// v0.4.1: "Freq" is daily-equivalent: frequency divided by the period in days (h, d, wk, mo), so daily and
// weekly dosing of the same drug differ. A missing frequency or an unknown period unit gives null (not evidence of a change).
define function "Period Unit Days"(M MedicationRequest):
  case FHIRHelpers.ToString(First(M.dosageInstruction).timing.repeat.periodUnit)
    when 'h'  then (1.0 / 24.0)
    when 'd'  then 1.0
    when 'wk' then 7.0
    when 'mo' then 30.0
    else null as Decimal
  end

// v0.4.2 (refute N1): a missing period and a missing periodUnit mean "per day" (frequency-only is per day). A period without a unit is read as days.
// Only a unit that is present but unknown gives null.
define function "Freq"(M MedicationRequest):
  ToDecimal(FHIRHelpers.ToInteger(First(M.dosageInstruction).timing.repeat.frequency))
  / ( Coalesce(FHIRHelpers.ToDecimal(First(M.dosageInstruction).timing.repeat.period), 1.0)
      * (if First(M.dosageInstruction).timing.repeat.periodUnit is null then 1.0 else "Period Unit Days"(M)) )

// D4: an unknown dose or frequency on either side is not evidence of a change.
define function "Sig Differs"(A MedicationRequest, B MedicationRequest):
  Coalesce(("Dose"(A) is not null and "Dose"(B) is not null and not ("Dose"(A) ~ "Dose"(B)))
           or ("Freq"(A) is not null and "Freq"(B) is not null and Abs("Freq"(A) - "Freq"(B)) > 0.0001), false)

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

// v0.5.0 dose direction (ADA audit A1). "Sig Differs" is direction-blind; this says whether the dose went DOWN.
// Compares the daily amount (dose times daily-equivalent frequency) when both are known, else the dose alone (same unit),
// else the frequency alone. Anything unknown is false (not evidence of a fall).
define function "Dose Falls"(Prev MedicationRequest, Cur MedicationRequest):
  Coalesce(
    if "Dose"(Prev) is not null and "Dose"(Cur) is not null and "Dose"(Prev).unit = "Dose"(Cur).unit
         and "Freq"(Prev) is not null and "Freq"(Cur) is not null
      then "Dose"(Cur).value * "Freq"(Cur) < "Dose"(Prev).value * "Freq"(Prev) - 0.0001
    else if "Dose"(Prev) is not null and "Dose"(Cur) is not null and "Dose"(Prev).unit = "Dose"(Cur).unit
      then "Dose"(Cur).value < "Dose"(Prev).value
    else if "Freq"(Prev) is not null and "Freq"(Cur) is not null
      then "Freq"(Cur) < "Freq"(Prev) - 0.0001
    else false, false)

// A draft line of a drug already current, with a lower dose than its latest current prescription.
define function "Dose Lowered Today"(meds List<MedicationRequest>):
  exists (("Draft"(meds)) D where "Latest Current"(meds, D) is not null
                             and "Dose Falls"("Latest Current"(meds, D), D))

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
  exists "Active"(("Not Refuted"([Condition: "CKD"])))
  or exists (("Since"([Observation: "eGFR"], 12 months)) O where "Num"(O) < 60)

// v0.4.2 (refute N3, G3): the hCG arm uses only the LATEST final hCG in 90 days, only if positive, only for females 10 to 55,
// and is off when the latest period date is more recent than that test ("LMP Days" less than the age of the test in days).
define "Possible Pregnancy":
  exists "Active"(("Not Refuted"([Condition: "Pregnancy"])))
  or "Positive hCG Arm"
  or ("Is Female" and "Age" between 15 and 49 and Coalesce("LMP Days" between 36 and 90, false))

// v0.5.0 (ADA refute M6): the answer value is read, not the mere presence of the observation. Intends pregnancy = a LOINC
// answer LA33-6 (Yes), a code 'yes' / 'y' / 'intends-pregnancy' / SNOMED 373066001 (Yes), or valueBoolean true. A "no", "unsure",
// a missing value or any other answer is false. The answer codes are INFERRED for Pulse (written from the LOINC 86645-9 answer list).
define "Intends Pregnancy Answer":
  exists ([Observation: "Pregnancy Intention"] P
    where P.issued during "ConsultPeriod"
      and (P.value as FHIR.boolean = true
           or exists (((P.value as FHIR.CodeableConcept).coding) Cd
                      where Lower(FHIRHelpers.ToString(Cd.code)) in {'la33-6', 'yes', 'y', 'intends-pregnancy', '373066001'})))

define "Planned Pregnancy Stated": "Intends Pregnancy Answer"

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
define "R1b Pregnancy":
  "Possible Pregnancy" and exists ("Draft"([MedicationRequest: "Unsafe In Pregnancy"]) union "Draft"([MedicationRequest: "Unsafe In Pregnancy Fallback"]))
define "R1b CKD":         "Has CKD" and exists "Draft"([MedicationRequest: "Unsafe In CKD"])
define "R1b Liver":       "Has Liver Disease" and exists "Draft"([MedicationRequest: "Unsafe In Liver Disease"])
define "R1b Breastfeeding": "Is Breastfeeding" and exists "Draft"([MedicationRequest: "Unsafe In Breastfeeding"])
define "R1b Child":
  ("Age" < 8  and exists "Draft"([MedicationRequest: "Unsafe Under 8"]))
  or ("Age" < 12 and exists "Draft"([MedicationRequest: "Unsafe Under 12"]))
  or ("Age" < 16 and exists "Draft"([MedicationRequest: "Unsafe Under 16"]))
  or ("Age" < 18 and exists ("Draft"([MedicationRequest: "Avoid Under 18"]) union "Draft"([MedicationRequest: "Avoid Under 18 Fallback"])))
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

// v0.5.0 (ADA audit A1, 9.17 A): covered only when a hypo-risk drug is stopped today or its dose falls. A new line or an up-titration
// is not coverage (ADA says reassess need and dose when a drug is added, which means reduce, stop or swap). A swap to a
// non-hypo-risk class is a stop of the hypo-risk drug plus a start, so the stop clause covers it; a bare add of a non-hypo-risk
// drug leaves 5d open.
define "R5d Covered By Record":
  "R5d Fires"
  and ("Dose Lowered Today"([MedicationRequest: "Hypoglycaemia Risk Drugs"])
       or exists "Dropped Today"([MedicationRequest: "Hypoglycaemia Risk Drugs"]))

// 5d is open when it fires and the record does not cover it (D6 and D9 stand down while it is open).
define "R5d Open": "R5d Fires" and not "R5d Covered By Record"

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
  or exists "Active"(("Not Refuted"([Condition: "Treatment Unchanged Reasons"])))   // e.g. frailty, relaxed target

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
  and (exists "Active"(("Not Refuted"([Condition: "FH Diabetes"])))
       or "Has Known CVD"
       or "Has Known Hypertension"
       or "Systolic"("Latest BP Panel") >= 140      // v0.3.1 F6: BP is stored as panel components
       or "Diastolic"("Latest BP Panel") >= 90
       or "Num"("Latest TG") > 250
       or ("Sex" = 'male' and "Num"("Latest"([Observation: "HDL"])) < 40)
       or ("Sex" = 'female' and "Num"("Latest"([Observation: "HDL"])) < 50)
       or exists "Active"(("Not Refuted"([Condition: "PCOS"])))
       or exists "Active"(("Not Refuted"([Condition: "Physically Inactive"]))))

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
       or exists ("Scheduled In Draft" M where not IndicationOK("Med"(M), "Active"(("Not Refuted"([Condition]))))))

// Covered: the drug leaves the draft, the duration is cut, or a matching diagnosis is added.

// ---------- 1j Antibiotic for viral illness ----------
// Sources: EVEN:1570:protocol_lines[11]; EVEN:1591:opd_parameters[3]; EVEN:1591:zero_tolerance[3]; ICMR:68:1:node:m18.
define function "Diagnosed Today"(conds List<Condition>):
  conds C where C.recordedDate during "ConsultPeriod"

define "R1j Viral Diagnosis Today":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Viral URTI"])))
  or exists "Diagnosed Today"(("Not Refuted"([Condition: "Undifferentiated Fever"])))

define "R1j Antibiotic Not SOS":
  ("Draft"([MedicationRequest: "Systemic Antibiotics"])) M
    where not exists (M.dosageInstruction D
                      where D.asNeeded as FHIR.boolean = true and D.patientInstruction is not null)

// V ruling 17 Dec: sore throat with Centor 3+ or FeverPAIN 2+ is exempt (ICMR sore throat ICMR:68:1:node:m18, NICE NG84 NICE:1190:recommendation:prose-v3-c000-u9).
// A score said aloud and not recorded reaches the rule through the spoken check.
define "R1j Sore Throat Exempt":
  exists ([Observation: "Centor Score"] O where O.issued during "ConsultPeriod" and "Num"(O) >= 3)
  or exists ([Observation: "FeverPAIN Score"] O where O.issued during "ConsultPeriod" and "Num"(O) >= 2)

// v0.4.0 extension A7 (acute sinusitis, J01.x). Sources: EVEN:1571:protocol_lines[1]-[6] (a bacterial cause is likely "if several of the
// following are present"; antibiotics are allowed for bacterial sinusitis); NICE:1172:recommendation:prose-v3-c000-u1 and u2.
// Exempt when a bacterial feature is recorded (Pulse supplies the code, as for the sore-throat scores). A feature said aloud and not
// recorded reaches the rule through the spoken check.
// Spoken question: Did the doctor say the symptoms have lasted more than 10 days, got worse after improving, or include severe one-sided face or tooth pain? (Yes covers the nudge; any one item counts.)
define "R1j Sinusitis Diagnosis Today": exists "Diagnosed Today"(("Not Refuted"([Condition: "Acute Sinusitis"])))
define "R1j Sinusitis Exempt":
  exists ([Observation: "Sinusitis Bacterial Features"] O where O.issued during "ConsultPeriod")

// v0.4.0 extension A18 (acute diarrhoea: A09, K52.9, R19.7). Sources: EVEN:1562:protocol_lines[6] (no routine tests in mild, afebrile,
// non-bloody diarrhoea), [14] (empirical antibiotics only with fever or blood), [24] (antibiotics reserved for specific scenarios).
// Exempt when a temperature of 38.0 C or more is recorded today. Blood or mucus in the stool and six or more stools a day are spoken only.
// Spoken question: Did the patient report fever, blood or mucus in the stool, or six or more stools a day? (Yes covers the nudge; any one item counts.)
define "R1j Diarrhoea Diagnosis Today": exists "Diagnosed Today"(("Not Refuted"([Condition: "Acute Diarrhoea"])))
define "R1j Diarrhoea Exempt": "Fever Recorded Today"

define "R1j Viral Arm":      "R1j Viral Diagnosis Today" and not "R1j Sore Throat Exempt"
define "R1j Sinusitis Arm":  "R1j Sinusitis Diagnosis Today" and not "R1j Sinusitis Exempt"
define "R1j Diarrhoea Arm":  "R1j Diarrhoea Diagnosis Today" and not "R1j Diarrhoea Exempt"

define "R1j Fires":
  exists "R1j Antibiotic Not SOS"
  and not exists "Diagnosed Today"(("Not Refuted"([Condition: "Bacterial Focus"])))
  and ("R1j Viral Arm" or "R1j Sinusitis Arm" or "R1j Diarrhoea Arm")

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

// v0.5.1 (refute F1): a stop counts only when the same drug is not drafted again (stop plus a new line is an up-titration, not a stop).
define function "Dropped Today"(meds List<MedicationRequest>):
  ("Stopped Today"(meds)) S where not exists (("Draft"(meds)) D where "Med"(D) ~ "Med"(S))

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
  exists "Active"(("Not Refuted"([Condition: "Palliative Or Frailty"])))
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
  or exists "Active"(("Not Refuted"([Condition: "Angioedema"])))
  or exists "Active"(("Not Refuted"([Condition: "ACE Inhibitor Cough"])))
  or exists "Active"(("Not Refuted"([Condition: "Hyperkalaemia"])))

define "ARB Intolerance":
  "Allergy Or Intolerance To"([MedicationRequest: "ARBs"])
  or exists "Active"(("Not Refuted"([Condition: "Hyperkalaemia"])))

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
  exists "Active"(("Not Refuted"([Condition: "GI Bleeding"])))
  or exists ([Observation: "FOBT Or FIT"] O
       where O.status in {'final', 'amended', 'corrected'}
         and O.issued after ("Consult Start" - 12 months)
         and exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Abnormal" or FHIRHelpers.ToConcept(I) ~ "Very Abnormal"
            or FHIRHelpers.ToConcept(I) ~ "High" or FHIRHelpers.ToConcept(I) ~ "Critical High"))

// Metformin: dialysis or end-stage kidney disease.
define "On Dialysis Or ESKD": exists "Active"(("Not Refuted"([Condition: "Dialysis Or ESKD"])))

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
define "Has Atrial Fibrillation": exists "Active"(("Not Refuted"([Condition: "Atrial Fibrillation"])))
define "Has Heart Failure": exists "Active"(("Not Refuted"([Condition: "Heart Failure"])))
define "Has HFrEF":
  exists "Active"(("Not Refuted"([Condition: "HFrEF"])))
  or ("Has Heart Failure" and exists ([Observation: "LVEF"] O where "Num"(O) <= 40))
define "Has Prior MI": exists "Active"(("Not Refuted"([Condition: "Prior MI"])))

// Refute D10: CHA2DS2-VASc counts prior stroke/TIA and vascular disease ever, not only active entries.
define "Has Stroke Or TIA": exists ("Not Refuted"([Condition: "Stroke Or TIA"]))
define "Has Vascular Disease Not Stroke":
  exists (("Not Refuted"([Condition: "Known CVD"])) C where not (FHIRHelpers.ToConcept(C.code) in "Stroke Or TIA"))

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
//          NICE:1058:recommendation:prose-v3-c006-u25; ADA 2027 S9 rec 9.10 (A, S217), 9.6 (A, S216).
// v0.5.0 (V ruling 2, ADA 9.10 A "confirmed" eGFR or albuminuria): CKD for C9 = an N18 diagnosis, or two eGFR values under 60 at least
// 90 days apart (within 24 months), or UACR 20 mg/g or more. A single low eGFR no longer counts. The eGFR floor of 20 is kept.
// V ruling 3: a GLP-1 RA does not stop C9 (ADA 9.6 "or their combination"; Even names an SGLT2 inhibitor).
define "Low eGFR Values 24m": ("Since"([Observation: "eGFR"], 24 months)) O where "Num"(O) < 60

define "Confirmed Low eGFR":
  exists ("Low eGFR Values 24m" A with "Low eGFR Values 24m" B
            such that days between FHIRHelpers.ToDateTime(A.issued) and FHIRHelpers.ToDateTime(B.issued) >= 90)

define "Confirmed CKD For C9":
  exists "Active"(("Not Refuted"([Condition: "CKD"])))
  or ("Confirmed Low eGFR" and Coalesce("Num"("Latest eGFR 12m") < 60, false))   // v0.5.1 (Orchestrator ruling): the latest eGFR must also be under 60
  or Coalesce("Num"("Latest UACR 12m") >= 20, false)

define "RC9 Fires":
  "Has Type 2 Diabetes"
  and "Num"("Latest eGFR 12m") >= 20
  and "Confirmed CKD For C9"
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
// Source: EVEN:1560:protocol_lines[26] (red flags: unintentional weight loss, stool occult blood +, age at onset;
//         refer to specialist for upper GI endoscopy).
// V ruling 18 Dec 2026 (v0.4.0, ruling 7): the dyspepsia age cut-off is 55 (EVEN:1560:protocol_lines[12] "Age> 55/60"); it was 50.
// Age at onset cannot be read from the record, so the rule uses current age > 55.
define "RC15 Red Flag":
  exists (("Not Refuted"([Condition: "Weight Loss"])) C where C.recordedDate after ("Consult Start" - 6 months))
  or exists ([Observation: "FOBT Or FIT"] O
       where O.issued after ("Consult Start" - 6 months)
         and exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Abnormal"
                                            or FHIRHelpers.ToConcept(I) ~ "Very Abnormal"))
  or ("Age" > 55 and exists "Diagnosed Today"(("Not Refuted"([Condition: "Dyspepsia"]))))

define "RC15 Fires":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Dyspepsia"]))) and "RC15 Red Flag"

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
   or exists (("Not Refuted"([Condition: "Haematuria"])) C where C.recordedDate after ("Consult Start" - 6 months)))
  and "Has CKD"
  and not "Seen By Nephrology 12m"   // v0.3.1 F3

// A urinary infection as the cause of haematuria is judged by the spoken check.
define "RC16 Suppressed": "On Dialysis Or ESKD"

define "RC16 Eligible": "RC16 Fires" and not "RC16 Suppressed"

define "RC16 Covered By Record":
  "RC16 Eligible" and "Ordered Today"([ServiceRequest: "Nephrology"])
// Spoken question: Did the doctor refer the patient to nephrology or plan the kidney workup?


// ======================================================================
// v0.4.0: acute-care rules (18 Dec 2026)
// Each rule: Fires on the record only -> Suppressed -> Eligible = Fires and not Suppressed; Covered By Record.
// Jev is used only for coverage, never to start a rule. The spoken question sits in a comment under each rule,
// in single-meaning wording ("any one item counts"). Source units are kg unit uids (EVEN:..., NICE:..., ACR:...).
// V's rulings of 18 Dec 2026 (1-13) are cited where they apply. Ranker side of the rulings: RANKER_AND_SUPPRESSION_SPEC.md.
// Not built (the brief's second list, in order, was all built; nothing is left out): see the notes in each section.
// ======================================================================

// ---------- Shared facts for the acute rules ----------
define "Age In Days": days between FHIRHelpers.ToDate(Patient.birthDate) and date from "Consult Start"

// Body temperature in Celsius. A value above 45 is read as Fahrenheit (the unit may be missing or inconsistent in Pulse).
define function "Celsius"(O Observation):
  if "Num"(O) > 45 then ("Num"(O) - 32.0) / 1.8 else "Num"(O)

define "Today Temps C":
  ("Valid"([Observation: "Body Temperature"])) O
    where O.issued during "Today"
    return all "Celsius"(O)

define "Max Temp Today C": Max("Today Temps C")

// 38.0 C or more recorded today (in-person consults only: vitals are off in teleconsults, G6)
define "Fever Recorded Today": Coalesce("Max Temp Today C" >= 38.0, false)

define "Admission Or Emergency Ordered Today":
  "Ordered Today"([ServiceRequest: "Inpatient Admission"]) or "Ordered Today"([ServiceRequest: "Emergency Referral"])

// v0.4.1 (refute D5): platelets are scaled by UCUM unit, never by the size of the number. Any other unit gives null (fail closed).
// The adapter must send a valid UCUM unit: 10*3/uL, 10*9/L, 10*5/uL (lakh), /uL, /mm3 or 10*3/mm3.
define function "Obs Unit"(O Observation):
  FHIRHelpers.ToQuantity(O.value as FHIR.Quantity).unit

define function "Platelets Per Cumm"(O Observation):
  case "Obs Unit"(O)
    when '10*3/uL'  then "Num"(O) * 1000
    when '10*3/mm3' then "Num"(O) * 1000
    when '10*9/L'   then "Num"(O) * 1000
    when '10*5/uL'  then "Num"(O) * 100000
    when '/uL'      then "Num"(O)
    when '/mm3'     then "Num"(O)
    else null as Decimal
  end

// Haematocrit is read as a percentage. A value of 1 or less is read as a fraction.
define function "Hct Percent"(O Observation):
  if "Num"(O) <= 1 then "Num"(O) * 100 else "Num"(O)

define "Seen By Gastroenterology 12m":
  exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Gastroenterology")
                         and E.period starts after ("Consult Start" - 12 months))

// Dengue today: a dengue diagnosis today, or a positive dengue test in the last 14 days.
// A positive result is read from Observation.interpretation (the lab sends POS, A, AA, H or DET).
define "Dengue Positive Test 14d":
  exists ([Observation: "Dengue Test"] O
    where O.status in {'final', 'amended', 'corrected'}
      and O.issued after ("Consult Start" - 14 days)
      and exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Positive"
                                        or FHIRHelpers.ToConcept(I) ~ "Detected"
                                        or FHIRHelpers.ToConcept(I) ~ "Abnormal"
                                        or FHIRHelpers.ToConcept(I) ~ "Very Abnormal"
                                        or FHIRHelpers.ToConcept(I) ~ "High"))

// v0.4.1 (F1, ruled): for A2 only, a dengue diagnosis recorded today or in the last 10 days also counts (a follow-up visit where it is not re-entered).
// A1 and A3 keep "Dengue Today" (diagnosis today, or a positive test in 14 days).
define "Dengue Dx Last 10d":
  exists (("Not Refuted"([Condition: "Dengue"])) C where C.recordedDate is not null
                                   and FHIRHelpers.ToDateTime(C.recordedDate)
                                       after ("Consult Start" - 10 days))

define "Dengue Today":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Dengue"]))) or "Dengue Positive Test 14d"

define "Dengue For A2": "Dengue Today" or "Dengue Dx Last 10d"

// ---------- A1 Dengue warning signs not asked (T1) ----------
// Sources: EVEN:1567:protocol_lines[9] (severe abdominal pain, persistent vomiting, cannot keep fluids), [10] (lethargy, restlessness,
//          syncope), [15] (active bleeding at any platelet count); WHO:1212:recommendation:prose-v3-c005-u1, u3, u5.
// Red-flag-not-asked nudge: V ruling 2 caps these at one per consult, highest risk first (ranker). A3 open suppresses A1 (ranker).
// Even lists these items in its hospitalisation list ([6]); A1 and A3 are one clinical question seen from two sides.
define "RA1 Fires": "Dengue Today"

define "RA1 Suppressed": "Futility Or Relaxed Goals"

define "RA1 Eligible": "RA1 Fires" and not "RA1 Suppressed"

// Covered by record: an admission or an emergency referral today.
define "RA1 Covered By Record":
  "RA1 Eligible" and "Admission Or Emergency Ordered Today"
// Spoken question: Did the doctor ask about any dengue warning sign, such as abdominal pain, vomiting, bleeding or drowsiness? (Yes covers the nudge; any one item counts.)

// ---------- A2 NSAID or aspirin in a dengue patient (T1, V ruling 5) ----------
// Sources: EVEN:1567:protocol_lines[46] ("Paracetamol , avoid NSAIDs"); WHO:1212:recommendation:prose-v3-c001-u5 (avoid NSAIDs).
// 1c does not cover this (it needs age 60 or more, or CKD). V ruling 5: low-dose aspirin (150 mg or less, for the heart) does not count,
// so only a systemic NSAID, or aspirin above 150 mg, fires. An aspirin line with no parsed dose does not fire (fail closed).
// Ranker: A2 subsumes 1c on the same drug.
define "RA2 Fires":
  "Dengue For A2"
  and (exists "Draft"([MedicationRequest: "Systemic NSAIDs"]) or "High Dose Aspirin In Draft")

define "RA2 Suppressed": false   // no outcome-neutral exception: an NSAID in dengue is avoided whatever the age

define "RA2 Eligible": "RA2 Fires" and not "RA2 Suppressed"

// Covered: the NSAID or high-dose aspirin leaves the draft, so Fires turns false (as for RC2).
define "RA2 Covered By Record": false
// Spoken question: Did the doctor stop the NSAID or switch to paracetamol? (Fires is record-only; no spoken start.)

// ---------- A3 Dengue with admission-range findings (T1; V rulings 3 and 4) ----------
// Sources: EVEN:1567:protocol_lines[14] (platelets < 50,000/cu.mm), [17] (haematocrit above 45% in men, 41% in women, and in children),
//          [67] and EVEN:1533:admission_criteria (SGOT/SGPT > 500), [28]-[30] (special category patients), EVEN:1567:protocol_lines[15] (active bleeding).
// V ruling 3: AST or ALT > 500. V ruling 4: platelets < 50,000 only, no "progressive fall" arm.
// Labs are read from the last 48 hours. The 10% haematocrit fall from baseline is not built (no reliable baseline in Pulse).
// "Platelets rising on two consecutive values" (candidate suppression) is not built.
// Special category (REFUTE.md A3 fix): age over 60 with diabetes, hypertension, CKD or heart disease, or an anticoagulant on record.
define "Latest Platelets 48h": "Latest Within"([Observation: "Platelets"], 2 days)
define "Latest Haematocrit 48h": "Latest Within"([Observation: "Haematocrit"], 2 days)

define "RA3 Low Platelets": Coalesce("Platelets Per Cumm"("Latest Platelets 48h") < 50000, false)

define "RA3 High Haematocrit":
  Coalesce("Hct Percent"("Latest Haematocrit 48h") > (if "Is Female" or "Age" < 12 then 41 else 45), false)

define "RA3 High Liver Enzymes":
  exists (("Since"([Observation: "AST Or ALT"], 2 days)) O where "Num"(O) > 500)

define "RA3 Active Bleeding": exists "Diagnosed Today"(("Not Refuted"([Condition: "Active Bleeding"])))

define "RA3 Special Category":
  ("Age" > 60 and ("Has Known Diabetes" or "Has Known Hypertension" or "Has CKD" or "Has Known CVD"))
  or "On Anticoagulant"

define "RA3 Fires":
  "Dengue Today"
  and ("RA3 Low Platelets" or "RA3 High Haematocrit" or "RA3 High Liver Enzymes"
       or "RA3 Active Bleeding" or "RA3 Special Category")

define "RA3 Suppressed": "Futility Or Relaxed Goals"

define "RA3 Eligible": "RA3 Fires" and not "RA3 Suppressed"

define "RA3 Covered By Record":
  "RA3 Eligible" and "Admission Or Emergency Ordered Today"
// Spoken question: Did the doctor advise admission or same-day hospital review? (Yes covers the nudge.)

// ---------- A4 Febrile infant under 91 days (T1; V ruling 6) ----------
// Sources: EVEN:1566:protocol_lines[42] ("Every child in this group should be hospitalised", 0-1 month), [49] (1-3 months: evaluate for sepsis,
//          risk-stratify), [59]-[68] (Pittsburgh low-risk criteria); NICE:1002:recommendation:prose-v3-c000-u18 (under 3 months with 38 C or more is high risk).
// V ruling 6: age 28 days or less -> admission advised; 29-90 days -> same-day in-person assessment advised. T1 (T0 is for drugs).
// Fires: age 90 days or less, and a fever diagnosis today (R50.x) or a temperature of 38.0 C or more recorded today.
define "RA4 Neonate": "Age In Days" <= 28
define "RA4 Young Infant": "Age In Days" between 29 and 90

define "RA4 Fever Today":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Fever Dx"])))
  or exists "Diagnosed Today"(("Not Refuted"([Condition: "Undifferentiated Fever"])))
  or "Fever Recorded Today"

define "RA4 Fires": ("RA4 Neonate" or "RA4 Young Infant") and "RA4 Fever Today"

define "RA4 Suppressed": false   // no outcome-neutral exception for a febrile infant

define "RA4 Eligible": "RA4 Fires" and not "RA4 Suppressed"

define "RA4 Covered By Record":
  "RA4 Eligible" and "Admission Or Emergency Ordered Today"
// Spoken question, age 28 days or less: Did the doctor advise hospital admission? (Yes covers the nudge.)
// Spoken question, age 29 to 90 days: Did the doctor advise a same-day in-person assessment with blood and urine tests? (Yes covers the nudge.)

// ---------- A8 Pneumonia: CRB65 or low oxygen, no hospital advice (T1; V ruling 9) ----------
// Sources: EVEN:1572:protocol_lines[13] (oxygen saturation < 92%), [17] (confusion), [19] (low BP: diastolic 60 or less, or systolic < 90),
//          [20] (age 65 or more scores 1), [25] (CRB65 1-2: hospital).
// V ruling 9: age 65 or more counts as one point. Confusion is spoken only and is not counted here. A respiratory rate of 30 or more counts
// when Pulse sends it (it does not today). Works in person for BP and oxygen; at a teleconsult only the age point is available.
define "Low BP Today":
  exists ("Today BP" O where "Systolic"(O) < 90 or "Diastolic"(O) <= 60)

define "High Resp Rate Today":
  exists (("Valid"([Observation: "Respiratory Rate"])) O where O.issued during "Today" and "Num"(O) >= 30)

define "Low SpO2 Today":
  exists (("Valid"([Observation: "Oxygen Saturation"])) O where O.issued during "Today" and "Num"(O) < 92)

define "RA8 CRB65 Points":
  (if "Age" >= 65 then 1 else 0)
  + (if "Low BP Today" then 1 else 0)
  + (if "High Resp Rate Today" then 1 else 0)

define "RA8 Fires":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Pneumonia Or LRTI"])))
  and ("RA8 CRB65 Points" >= 1 or "Low SpO2 Today")

define "RA8 Suppressed": "Futility Or Relaxed Goals"

define "RA8 Eligible": "RA8 Fires" and not "RA8 Suppressed"

define "RA8 Covered By Record":
  "RA8 Eligible" and "Admission Or Emergency Ordered Today"
// Spoken question: Did the doctor advise same-day hospital assessment? (Yes covers the nudge.)
// Second spoken question, breathlessness at rest (EVEN:1572:protocol_lines[11], [12]): Did the doctor ask about breathlessness at rest? (Yes covers the nudge.)

// ---------- A9 Spine red flags not asked (T1; A9 merged with A12) ----------
// Sources: EVEN:1577:protocol_lines[8], [10] (radiculopathy with urinary retention, saddle anaesthesia, bilateral signs: urgent MRI);
//          EVEN:1576:protocol_lines[26]-[30] (myelopathy: leg weakness, gait, bladder or bowel, upper motor neuron signs); ACR:429:v4:proc:2 (MRI lumbar spine, rating 9).
// Red-flag-not-asked nudge: V ruling 2 caps these at one per consult (ranker).
define "RA9 Fires":
  "Age" >= 16 and exists "Diagnosed Today"(("Not Refuted"([Condition: "Spine Pain"])))

define "RA9 Suppressed": "Futility Or Relaxed Goals"

define "RA9 Eligible": "RA9 Fires" and not "RA9 Suppressed"

define "RA9 Covered By Record":
  "RA9 Eligible" and "Ordered Today"([ServiceRequest: "Spine Imaging Or Specialist"])
// Spoken question: Did the doctor ask about bladder or bowel trouble, numbness in the saddle area, or leg weakness? (Yes covers the nudge; any one item counts.)

// ---------- A16 Animal bite: rabies not addressed (T1) ----------
// Sources: EVEN:1584:protocol_lines[8] (wash 15 minutes), [11] (tetanus), [16] (do not suture a bite at once), [18] (rabies prophylaxis).
// Rabies is the single spoken item; tetanus and washing are secondary (REFUTE.md A16). The draft holds a vaccine only if Pulse prescribes it:
// the vaccine codes are for pharmacy to add to "Rabies Prophylaxis".
define "RA16 Fires": exists "Diagnosed Today"(("Not Refuted"([Condition: "Animal Bite Or Rabies Exposure"])))

define "RA16 Suppressed": false   // fatal if missed: no outcome-neutral exception

define "RA16 Eligible": "RA16 Fires" and not "RA16 Suppressed"

define "RA16 Covered By Record":
  "RA16 Eligible"
  and (exists "Draft"([MedicationRequest: "Rabies Prophylaxis"]) or "Ordered Today"([ServiceRequest: "Emergency Referral"]))
// Spoken question: Did the doctor discuss the rabies vaccine? (Yes covers the nudge.)

// ---------- A17 Dyspepsia alarm signs not asked (T1; V ruling 7) ----------
// Sources: EVEN:1560:protocol_lines[12]-[16] (age over 55/60, weight loss, persistent vomiting, family history, melaena), [26].
// First dyspepsia diagnosis in 12 months only. C15 owns the cases with a red flag in the record (C15 uses age over 55 since V ruling 7),
// so A17 is suppressed whenever C15 fires; it is the spoken screen for the rest.
// Red-flag-not-asked nudge: V ruling 2 caps these at one per consult (ranker). C15 open suppresses A17 (ranker).
define "Dyspepsia Dx Earlier 12m":
  exists (("Not Refuted"([Condition: "Dyspepsia"])) C
    where C.recordedDate before start of "Today" and C.recordedDate after ("Consult Start" - 12 months))

define "RA17 Fires":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Dyspepsia"]))) and not "Dyspepsia Dx Earlier 12m"

define "RA17 Suppressed":
  "RC15 Fires" or "Seen By Gastroenterology 12m" or "Futility Or Relaxed Goals"

define "RA17 Eligible": "RA17 Fires" and not "RA17 Suppressed"

define "RA17 Covered By Record":
  "RA17 Eligible"
  and ("Ordered Today"([ServiceRequest: "Upper GI Endoscopy"]) or "Ordered Today"([ServiceRequest: "Gastroenterology"]))
// Spoken question: Did the doctor ask about any alarm sign such as weight loss, vomiting, black stools or a family history of stomach cancer? (Yes covers the nudge; any one item counts.)

// ---------- A21 Headache red flags not asked (T1) ----------
// Sources: EVEN:1589:protocol_lines[2], [6], [7] (serious causes: meningitis, SAH, subdural, glaucoma, tumour, temporal arteritis);
//          ACR:422:v1 (CT head, rating 9, sudden severe headache); ACR:422:v7 (red flags).
// Suppressed when a migraine diagnosis was recorded at an earlier visit in 12 months.
// Red-flag-not-asked nudge: V ruling 2 caps these at one per consult (ranker).
define "Migraine Dx Earlier 12m":
  exists (("Not Refuted"([Condition: "Migraine"])) C
    where C.recordedDate before start of "Today" and C.recordedDate after ("Consult Start" - 12 months))

define "RA21 Fires": exists "Diagnosed Today"(("Not Refuted"([Condition: "Headache"])))

define "RA21 Suppressed": "Migraine Dx Earlier 12m" or "Futility Or Relaxed Goals"

define "RA21 Eligible": "RA21 Fires" and not "RA21 Suppressed"

define "RA21 Covered By Record":
  "RA21 Eligible"
  and ("Ordered Today"([ServiceRequest: "Head Imaging Or Neurology"]) or "Ordered Today"([ServiceRequest: "Emergency Referral"]))
// Spoken question: Did the doctor ask whether the headache started suddenly and severely, or about fever, neck stiffness, weakness or vision change? (Yes covers the nudge; any one item counts.)

// ---------- A24 Antibiotic for a UTI that needs a culture (T2; V ruling 8) ----------
// Source: EVEN:1573:protocol_lines[125] ("Urine R/M and C&S indicated in India as drug resistnace is high"), inside the UTI block [88]-[154];
//         ICMR:112:1:node:m3 (when not to culture, heading only).
// V ruling 8: only a complicated UTI, a man, pregnancy, or a recurrence. Uncomplicated cystitis in a non-pregnant woman does not fire.
// Complicated (EVEN:1537:admission_criteria): pyelonephritis, age over 65, diabetes, CKD, or a urinary stone.
// Recurrent: a UTI diagnosis at an earlier visit in the last 6 months, or two in the last 12 months.
define "RA24 UTI Dx Earlier 6m":
  Count(("Not Refuted"([Condition: "UTI"])) C
    where C.recordedDate before start of "Today" and C.recordedDate after ("Consult Start" - 6 months))

define "RA24 UTI Dx Earlier 12m":
  Count(("Not Refuted"([Condition: "UTI"])) C
    where C.recordedDate before start of "Today" and C.recordedDate after ("Consult Start" - 12 months))

define "RA24 Recurrent": "RA24 UTI Dx Earlier 6m" >= 1 or "RA24 UTI Dx Earlier 12m" >= 2

define "RA24 Complicated":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Pyelonephritis"])))
  or "Age" > 65
  or "Has Known Diabetes"
  or "Has CKD"
  or exists "Active"(("Not Refuted"([Condition: "Urinary Stone"])))

define "RA24 Culture Resulted 7d":
  exists ([Observation: "Urine Culture"] O
    where O.status in {'final', 'amended', 'corrected'} and O.issued after ("Consult Start" - 7 days))

define "RA24 Fires":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "UTI"])))
  and exists "R1j Antibiotic Not SOS"
  and ("Sex" = 'male' or "Possible Pregnancy" or "RA24 Complicated" or "RA24 Recurrent")
  and not "RA24 Culture Resulted 7d"

define "RA24 Suppressed": "Futility Or Relaxed Goals"

define "RA24 Eligible": "RA24 Fires" and not "RA24 Suppressed"

define "RA24 Covered By Record":
  "RA24 Eligible" and "Ordered Today"([ServiceRequest: "Urine Culture"])
// Spoken question: Did the doctor order or plan a urine culture? (Yes covers the nudge.)

// ---------- A25 Nitrofurantoin where it should not be used (T0) ----------
// Sources: EVEN:1573:protocol_lines[132] (avoid if early pyelonephritis is suspected or creatinine clearance is < 30 mL/minute), [91] (fever above 99.9 F),
//          [139] (pregnant, 1st trimester: prefer amoxicillin or cephalexin; avoid nitrofurantoin).
// Arms: (a) eGFR < 30 in the last 12 months (eGFR stands in for creatinine clearance; weight is often missing);
//       (b) possible pregnancy with the last menstrual period 91 days or less ago, or no period date recorded (first trimester not excluded);
//       (c) a temperature above 37.7 C (99.9 F) recorded today, or a pyelonephritis diagnosis today.
// Whether nitrofurantoin is already on even-ddi's "Unsafe In CKD" list (1b fires at eGFR < 60) is not known here.
define "LMP Days": Min(([Observation: "Last Menstrual Period"] L where (L.value as FHIR.dateTime) is not null) L
                       return all days between FHIRHelpers.ToDateTime(L.value as FHIR.dateTime) and "Consult Start")

define "RA25 Renal": Coalesce("Num"("Latest eGFR 12m") < 30, false)

define "RA25 Pregnancy":
  "Possible Pregnancy" and ("LMP Days" is null or "LMP Days" <= 91)

define "RA25 Fever Or Pyelonephritis":
  Coalesce("Max Temp Today C" > 37.7, false) or exists "Diagnosed Today"(("Not Refuted"([Condition: "Pyelonephritis"])))

define "RA25 Fires":
  exists "Draft"([MedicationRequest: "Nitrofurantoin"])
  and ("RA25 Renal" or "RA25 Pregnancy" or "RA25 Fever Or Pyelonephritis")

define "RA25 Suppressed": false   // T0: no outcome-neutral exception

define "RA25 Eligible": "RA25 Fires" and not "RA25 Suppressed"

// Covered: nitrofurantoin leaves the draft, so Fires turns false (as for RC2).
define "RA25 Covered By Record": false
// Spoken question: Did the doctor stop or change the nitrofurantoin, or state why it is suitable? (Yes covers the nudge.)
// For arm (c) the spoken question is: Did the doctor ask about fever or flank pain? (Yes covers the nudge; any one item counts.)

// ---------- A31 Vitamin D (V ruling 10) ----------
// Sources: EVEN:1580:protocol_lines[25]-[26] (60,000 IU weekly for six to eight weeks when 25(OH)D < 12), [31], [33]-[34] (20-30 ng/mL: 600-800 IU daily or monthly 60K), [14] (toxicity risk at > 100 ng/mL).
// A31a (T3): a 60,000 IU or higher weekly dose in the draft and the latest 25(OH)D within 6 months above 30 ng/mL. No "no level" arm.
//   The weekly frequency is read from timing.repeat period unit 'wk'; a line with no parsed frequency does not fire.
// A31b (T1): any vitamin D in the draft and the latest 25(OH)D within 12 months above 100 ng/mL (V ruling 10 says "latest level"; the 12-month window is mine).
define function "Period Unit"(M MedicationRequest):
  FHIRHelpers.ToString(First(M.dosageInstruction).timing.repeat.periodUnit)

// v0.4.1 (refute D3): 25-OH vitamin D is converted by unit. ng/mL as is; nmol/L divided by 2.496; any other unit gives null (fail closed).
define function "Vitamin D ng/mL"(O Observation):
  case "Obs Unit"(O)
    when 'ng/mL'  then "Num"(O)
    when 'nmol/L' then "Num"(O) / 2.496
    else null as Decimal
  end

define "Weekly 60K Vitamin D In Draft":
  exists (("Draft"([MedicationRequest: "Vitamin D"])) M
    where "Dose"(M).value >= 60000 and "Period Unit"(M) = 'wk')

define "Latest 25-OH D 6m": "Latest Within"([Observation: "Vitamin D 25-OH"], 6 months)
define "Latest 25-OH D 12m": "Latest Within"([Observation: "Vitamin D 25-OH"], 12 months)

define "RA31a Fires":
  "Weekly 60K Vitamin D In Draft" and Coalesce("Vitamin D ng/mL"("Latest 25-OH D 6m") > 30, false)

define "RA31a Suppressed": false

define "RA31a Eligible": "RA31a Fires" and not "RA31a Suppressed"

// Covered: the dose is cut to the maintenance range or the drug leaves the draft, so Fires turns false.
define "RA31a Covered By Record": false
// Spoken question: Did the doctor change the vitamin D dose, or state why the loading dose is needed? (Yes covers the nudge.)

define "RA31b Fires":
  exists "Draft"([MedicationRequest: "Vitamin D"]) and Coalesce("Vitamin D ng/mL"("Latest 25-OH D 12m") > 100, false)

define "RA31b Suppressed": false   // toxicity risk: no outcome-neutral exception

define "RA31b Eligible": "RA31b Fires" and not "RA31b Suppressed"

define "RA31b Covered By Record": false   // the vitamin D leaves the draft, so Fires turns false
// Spoken question: Did the doctor stop the vitamin D or state why it is still needed? (Yes covers the nudge.)

// ---------- A6 (steroid arm only) Oral steroid for acute cough or bronchitis (T3; V ruling 13) ----------
// Source: NICE:972:recommendation:prose-v3-c000-u11 ("Do not offer oral or inhaled corticosteroid"); Even is silent.
// The antibiotic arm is not built: 1j already covers J20.x, and R05 (cough) is for the viral-urti owner to add (REFUTE.md A6).
// The corticosteroid ingredient codes carry no route, so an injection of the same drug also matches.
define "RA6 Fires":
  exists "Diagnosed Today"(("Not Refuted"([Condition: "Acute Cough Or Bronchitis"])))
  and exists "Draft"([MedicationRequest: "Oral Corticosteroids"])
  and not exists "Diagnosed Today"(("Not Refuted"([Condition: "Pneumonia Or LRTI"])))

define "RA6 Suppressed":
  exists "Active"(("Not Refuted"([Condition: "Asthma Or COPD"]))) or "Futility Or Relaxed Goals"

define "RA6 Eligible": "RA6 Fires" and not "RA6 Suppressed"

// Covered: the steroid leaves the draft, so Fires turns false.
define "RA6 Covered By Record": false
// Spoken question: Did the doctor stop the steroid or state why it is needed? (Yes covers the nudge.)

// ---------- A30 Pregnancy danger signs not asked (T1; V ruling 12) ----------
// Sources: ICMR:123:recommendation:prose-v3-c000-u16, u17 (bleeding per vaginum: refer); NICE:992:recommendation:prose-v3-c000-u1, u3 (severe headache, severe pain below the ribs).
// V ruling 12: GP consults only, not obstetrics. Uses "Possible Pregnancy" (pregnancy diagnosis, or a period 36-90 days ago in a woman of 15-49).
// Red-flag-not-asked nudge: V ruling 2 caps these at one per consult (ranker).
define "RA30 Fires": "Is GP Consult" and "Possible Pregnancy"

define "RA30 Suppressed": false

define "RA30 Eligible": "RA30 Fires" and not "RA30 Suppressed"

define "RA30 Covered By Record":
  "RA30 Eligible"
  and ("Ordered Today"([ServiceRequest: "Obstetrics Referral"]) or "Ordered Today"([ServiceRequest: "Emergency Referral"]))
// Spoken question: Did the doctor ask about any danger sign such as bleeding, severe headache, or reduced baby movement? (Yes covers the nudge; any one item counts.)

// ---------- A34 Levothyroxine started without a confirmed raised TSH (T2) ----------
// Sources: EVEN:1557:protocol_lines[3] ("TREATMENT NOT TO BE STARTED UNLESS TSH >10 (confirm TSH>10 with repeat before starting treatment)");
//          NICE:1006:recommendation:prose-v3-c001-u23 (consider levothyroxine for TSH 10 or more on 2 occasions).
// Fires: a new levothyroxine line in the draft (none in the last 365 days), no hypothyroidism diagnosis before today (the doctor adds E03 today),
// a TSH in the last 12 months that is 10 mIU/L or less, and no two raised TSH values (above 10) at least 6 weeks apart.
// A single TSH above 10 with no repeat does not fire (open question Q5 in REFUTE.md; the narrower reading is built). No TSH on record does not fire.
// Free T4 and anti-TPO are not read.
define "RA34 New Start":
  exists "Started"([MedicationRequest: "Levothyroxine"])
  and not exists ([MedicationRequest: "Levothyroxine"] M
        where M.status in {'active', 'completed', 'stopped'}
          and M.authoredOn after ("Consult Start" - 365 days))

define "Latest TSH 12m": "Latest Within"([Observation: "TSH"], 12 months)

define "Raised TSH Values": ("Valid"([Observation: "TSH"])) O where "Num"(O) > 10

define "Confirmed Raised TSH":
  exists ("Raised TSH Values" A with "Raised TSH Values" B
            such that days between FHIRHelpers.ToDateTime(A.issued) and FHIRHelpers.ToDateTime(B.issued) >= 42)

define "RA34 Fires":
  "RA34 New Start"
  and not exists (("Not Refuted"([Condition: "Hypothyroidism"])) C where C.recordedDate before start of "Today")
  and Coalesce("Num"("Latest TSH 12m") <= 10, false)
  and not "Confirmed Raised TSH"

define "RA34 Suppressed":
  "Possible Pregnancy"
  or "Planned Pregnancy Stated"
  or exists ("Not Refuted"([Condition: "Thyroid Cancer Or Ablation"]))
  or "Futility Or Relaxed Goals"

define "RA34 Eligible": "RA34 Fires" and not "RA34 Suppressed"

// Covered: the levothyroxine leaves the draft, so Fires turns false (as for RC2).
define "RA34 Covered By Record": false
// Spoken question: Did the doctor plan a repeat TSH before starting levothyroxine, or state why it is needed now? (Yes covers the nudge.)

// ---------- A37 Oral isotretinoin or acitretin without a pregnancy test (T0; V ruling 11) ----------
// Sources: EVEN:1563:protocol_lines[127] ("Should be used with contraceptive, and to avoid pregnancy for 6 months after stopping the drug");
//          NICE:1050:recommendation:prose-v3-c002-u5 (advise effective contraception).
// V ruling 11: a pregnancy test result within 7 days is required; a spoken contraception discussion alone does not cover the rule.
// Female, 12 to 50. Ranker: 1b wins over A37 on a known pregnancy (the drugs are also in the 1b fallback list).
// v0.4.1 (refute D1): only a NEGATIVE result covers the rule. Negative = interpretation N or NEG, or a quantitative value under 5 IU/L,
// and never when the interpretation says positive, abnormal, high or detected. A positive result in 90 days makes "Possible Pregnancy" true (1b).
define function "Is Positive Pregnancy Result"(O Observation):
  exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Positive"
                                or FHIRHelpers.ToConcept(I) ~ "Detected"
                                or FHIRHelpers.ToConcept(I) ~ "Abnormal"
                                or FHIRHelpers.ToConcept(I) ~ "Very Abnormal"
                                or FHIRHelpers.ToConcept(I) ~ "High")
  or "Is Positive Coded Result"(O)
  or ("HCG Unit Known"(O) and Coalesce("Num"(O) >= 5, false))

// v0.4.2 (refute G3): a positive result sent as valueCodeableConcept (code POS, positive, DET, detected) with no interpretation.
define function "Is Positive Coded Result"(O Observation):
  exists (((O.value as FHIR.CodeableConcept).coding) Cd
          where Lower(FHIRHelpers.ToString(Cd.code)) in {'pos', 'positive', 'det', 'detected', '10828004', '260373001'})

// v0.4.2 (refute N5): the numeric hCG cut-off of 5 applies only to m[IU]/mL or [IU]/L (the two are equal). Any other unit needs an interpretation.
define function "HCG Unit Known"(O Observation):
  "Obs Unit"(O) in {'m[IU]/mL', '[IU]/L'}

define function "Is Negative Pregnancy Result"(O Observation):
  not "Is Positive Pregnancy Result"(O)
  and (exists (O.interpretation I where FHIRHelpers.ToConcept(I) ~ "Negative" or FHIRHelpers.ToConcept(I) ~ "Normal")
       or ("HCG Unit Known"(O) and Coalesce("Num"(O) < 5, false)))

define "Latest Pregnancy Test 90d":
  Last(([Observation: "Pregnancy Test"] O
        where O.status in {'final', 'amended', 'corrected'}
          and O.issued after ("Consult Start" - 90 days)) O
       sort by FHIRHelpers.ToDateTime(issued))

define "Positive hCG Arm":
  "Is Female" and "Age" between 10 and 55
  and "Latest Pregnancy Test 90d" is not null
  and "Is Positive Pregnancy Result"("Latest Pregnancy Test 90d")
  and not Coalesce("LMP Days" < (days between FHIRHelpers.ToDateTime("Latest Pregnancy Test 90d".issued) and "Consult Start"), false)

define "Pregnancy Test Result 7d":
  exists ([Observation: "Pregnancy Test"] O
    where O.status in {'final', 'amended', 'corrected'} and O.issued after ("Consult Start" - 7 days)
      and "Is Negative Pregnancy Result"(O))

define "RA37 Fires":
  exists "Draft"([MedicationRequest: "Oral Retinoids"])
  and "Is Female" and "Age" between 12 and 50
  and not "Pregnancy Test Result 7d"

define "RA37 Suppressed": exists ("Not Refuted"([Condition: "Sterilisation Or Hysterectomy"]))

define "RA37 Eligible": "RA37 Fires" and not "RA37 Suppressed"

// Covered: a pregnancy test is ordered today. A contraception discussion does not cover it.
define "RA37 Covered By Record":
  "RA37 Eligible" and "Ordered Today"([ServiceRequest: "Pregnancy Test"])
// Spoken question: none. Jev does not cover this rule.


// ======================================================================
// v0.5.0: ADA Standards of Care 2027, Section 9 rules (V rulings, 19 Dec 2026)
// Each rule: Fires -> Suppressed -> Eligible = Fires and not Suppressed; Covered By Record; spoken question (Jev) in a comment.
// ADA ids: rec id, grade, page (S2xx). Table 9.2 and the text have no rec id. Source order: Even, then ICMR, then ADA.
// Rule ids in CQL: RD1 ... RD15 (D7, D13, D14 are not built: refuter DROP). D10 splits into RD10a and RD10b, D3 into RD3a and RD3b.
// No BMI or weight is read anywhere. Fixed-dose combinations must reach CQL as their ingredients (refuter M1; adapter job, flagged).
// ======================================================================

// ---------- Shared facts ----------
define "Frailty Or Palliative Record":
  exists "Active"(("Not Refuted"([Condition: "Palliative Or Frailty"])))
  or exists ([Encounter] E where exists (E.serviceType T where FHIRHelpers.ToConcept(T) in "Palliative Or Frailty")
                            and E.period starts after ("Consult Start" - 12 months))

// Sulfonylurea or insulin (V's words for D6 and D9; glinides are not in this list).
define "SU Or Insulin Meds": [MedicationRequest: "Sulfonylureas"] union [MedicationRequest: "Insulins"]

define "HbA1c Below 8 Or None": "Latest HbA1c 90d" is null or "Num"("Latest HbA1c 90d") < 8
define "HbA1c At Most 8 Or None": "Latest HbA1c 90d" is null or "Num"("Latest HbA1c 90d") <= 8

// ---------- D1 T2D with known CVD or heart failure, on neither an SGLT2 inhibitor nor a GLP-1 RA (T2; V ruling 1) ----------
// Sources: ADA 9.7 (A, S216), 9.8 (A, S216), 9.6 (A, S216); EVEN:1551:protocol_lines[42] (CVD, CKD or HF: metformin plus empagliflozin; agrees).
// Any HbA1c. Heart failure of any EF (`Has Heart Failure`, not `Has HFrEF`). Tirzepatide counts as a GLP-1 RA.
// Suppressed by an endocrinology or internal medicine visit in 12 months, or a referral to either today (same gate as 3c, 3d, 3h, C9, spec section 5).
// NOT suppressed by cardiology (V ruling 1). Ranker: C9 open shows before D1 (C9 over D1).
// The other suppression terms (intolerance to both classes, relaxed goals, 90-day settling window) are carried from C9; not ruled by V (flag).
define "RD1 Population": "Has Type 2 Diabetes" and ("Has Known CVD" or "Has Heart Failure")

define "RD1 Fires":
  "RD1 Population"
  and not exists "After Today"([MedicationRequest: "SGLT2 Inhibitors"])
  and not exists "After Today"([MedicationRequest: "GLP-1 RA"])

define "RD1 Suppressed":
  "Under Endocrinology"
  or "Under Internal Medicine"
  or ("Allergy Or Intolerance To"([MedicationRequest: "SGLT2 Inhibitors"]) and "Allergy Or Intolerance To"([MedicationRequest: "GLP-1 RA"]))
  or "Futility Or Relaxed Goals"
  or "Recently Changed Within"([MedicationRequest: "Diabetes Medicines"], "Settling Window Diabetes")

define "RD1 Eligible": "RD1 Fires" and not "RD1 Suppressed"

// Covered: an SGLT2 inhibitor or a GLP-1 RA in today's draft. Fires turns false once the draft holds one, and the 90-day settling window
// would count that same draft line as a change, so Covered is read from the population alone.
define "RD1 Covered By Record":
  "RD1 Population"
  and (exists "Draft"([MedicationRequest: "SGLT2 Inhibitors"]) or exists "Draft"([MedicationRequest: "GLP-1 RA"]))
// Spoken question: Did the doctor start or plan an SGLT2 inhibitor or a GLP-1 agonist, or give a reason not to? (Yes covers the nudge.)

// ---------- D2 Oral steroid for a person with diabetes, no glucose plan (T1; V ruling 9) ----------
// Source: ADA 9.36 (C, S233). Drug-triggered, not tied to the acute diagnosis. Ranker: D2 shows before A6 (the A6 steroid arm, T3).
// Not suppressed by futility: short-course steroid hyperglycaemia is a near-term harm. HbA1c does not count (it cannot track a steroid course).
// The oral-steroid code set carries no route, so an injection of the same drug also matches (as for A6).
define "RD2 Fires":
  "Has Known Diabetes" and exists "Draft"([MedicationRequest: "Oral Corticosteroids"])

define "RD2 Suppressed": false

define "RD2 Eligible": "RD2 Fires" and not "RD2 Suppressed"

// Covered: a glucose test is ordered today, or a diabetes drug is started, changed or stopped today.
define "RD2 Covered By Record":
  "RD2 Eligible"
  and ("Ordered Today"([ServiceRequest: "Glucose"]) or "Regimen Changed"([MedicationRequest: "Diabetes Medicines"]))
// Spoken question: Did the doctor say how the sugar will be watched or treated while on the steroid? (Yes covers the nudge.)

// ---------- D3 Pioglitazone, saxagliptin or alogliptin with heart failure (V ruling 8) ----------
// Sources: ADA Table 9.2 (S221, pioglitazone: caution in congestive heart failure; no rec id); text S226 (saxagliptin and alogliptin, hospitalisation for HF).
// Even is silent. Heart failure of any EF. Not suppressed by cardiology or by relaxed goals (a harm, not a benefit nudge).
// D3a pioglitazone: T1. D3b saxagliptin or alogliptin: T2 ("associated with", not a contraindication).
define "RD3a Fires": "Has Heart Failure" and exists "After Today"([MedicationRequest: "Pioglitazone"])
define "RD3a Suppressed": false
define "RD3a Eligible": "RD3a Fires" and not "RD3a Suppressed"

// Covered: pioglitazone stopped today and none left (stopping removes it from "After Today", so Covered does not depend on Fires, as C1).
define "RD3a Covered By Record":
  "Has Heart Failure"
  and exists "Current"([MedicationRequest: "Pioglitazone"])
  and exists "Stopped Today"([MedicationRequest: "Pioglitazone"])
  and not exists "After Today"([MedicationRequest: "Pioglitazone"])
// Spoken question: Did the doctor stop or change the pioglitazone, or say why it continues despite heart failure? (Yes covers the nudge.)

define "RD3b Fires": "Has Heart Failure" and exists "After Today"([MedicationRequest: "Saxagliptin Or Alogliptin"])
define "RD3b Suppressed": false
define "RD3b Eligible": "RD3b Fires" and not "RD3b Suppressed"

define "RD3b Covered By Record":
  "Has Heart Failure"
  and exists "Current"([MedicationRequest: "Saxagliptin Or Alogliptin"])
  and exists "Stopped Today"([MedicationRequest: "Saxagliptin Or Alogliptin"])
  and not exists "After Today"([MedicationRequest: "Saxagliptin Or Alogliptin"])
// Spoken question: Did the doctor stop or change the gliptin, or say why it continues despite heart failure? (Yes covers the nudge.)

// ---------- D4 Glibenclamide at age 65 or more, or eGFR under 60 (T1; V ruling 5) ----------
// Sources: ADA text S226 (glyburide: highest hypoglycaemia risk, avoid in older adults and kidney impairment), 9.17 (A, S222);
//          EVEN:1551 (avoid starting a sulfonylurea in the elderly; agrees). The age cut of 65 is a proposal (ADA gives no number in S9).
// Covered ONLY when glibenclamide is stopped today (a swap to gliclazide or glipizide is a stop plus a start; gliclazide is Even's preference).
// Not suppressed: dialysis, relaxed goals and cardiology do not remove the risk. Ranker: 5d over D4.
define "RD4 Eligibility": "Age" >= 65 or Coalesce("Num"("Latest eGFR 12m") < 60, false)

define "RD4 Fires": exists "After Today"([MedicationRequest: "Glibenclamide"]) and "RD4 Eligibility"

define "RD4 Suppressed": false

define "RD4 Eligible": "RD4 Fires" and not "RD4 Suppressed"

define "RD4 Covered By Record":
  "RD4 Eligibility"
  and exists "Current"([MedicationRequest: "Glibenclamide"])
  and exists "Stopped Today"([MedicationRequest: "Glibenclamide"])
  and not exists "After Today"([MedicationRequest: "Glibenclamide"])
// Spoken question: Did the doctor stop or swap the glibenclamide, or say why it stays? (Yes covers the nudge.)

// ---------- D5 Metformin continuing at eGFR 30 to 44 with a daily dose over 1000 mg (T2; V ruling 4) ----------
// Sources: KDIGO 2022 Diabetes in CKD guideline (reduce metformin to a maximum of 1000 mg a day at eGFR 30-44; the number comes from
//          KDIGO 2022 and the EU product label, not from ADA S9); ADA text S224 and S226 (reduce below 45, stop below 30; no rec id);
//          EVEN:1551:protocol_lines[42] (reassess below 45; agrees, no dose number).
// Daily dose = dose in mg times daily-equivalent frequency, taken from the draft lines when the draft holds metformin, else from the
// latest current prescription (a re-listed older prescription is not counted twice). Fail-safe: an unknown dose or frequency, or a dose unit
// other than mg, gives no fire. A start today is C2's (suppressed here). C1 and C2 sit above D5 in the "Diabetes drugs" axis.
define function "Daily Mg"(M MedicationRequest):
  if "Dose"(M) is not null and "Dose"(M).unit = 'mg' and "Freq"(M) is not null
    then "Dose"(M).value * "Freq"(M)
  else null as Decimal

define "Metformin Latest Current":
  Last(("Current"([MedicationRequest: "Metformin"])) C sort by FHIRHelpers.ToDateTime(authoredOn))

define "Metformin Lines Now":
  if exists "Draft"([MedicationRequest: "Metformin"]) then "Draft"([MedicationRequest: "Metformin"])
  else ("After Today"([MedicationRequest: "Metformin"])) M
         where FHIRHelpers.ToString(M.id) = FHIRHelpers.ToString("Metformin Latest Current".id)

define "Metformin Daily Mg": Sum("Metformin Lines Now" M return all "Daily Mg"(M))

define "Metformin Dose Known": exists "Metformin Lines Now" and AllTrue("Metformin Lines Now" M return all "Daily Mg"(M) is not null)

define "eGFR 30 To 44": Coalesce("Num"("Latest eGFR 12m") >= 30 and "Num"("Latest eGFR 12m") < 45, false)

define "RD5 Fires": "eGFR 30 To 44" and Coalesce("Metformin Daily Mg" > 1000, false)

define "RD5 Suppressed": "On Dialysis Or ESKD" or exists "Started"([MedicationRequest: "Metformin"])

define "RD5 Eligible": "RD5 Fires" and not "RD5 Suppressed"

// Covered: metformin stopped today with none left, or a draft dose of 1000 mg a day or less (a known dose).
define "RD5 Covered By Record":
  "eGFR 30 To 44"
  and exists "Current"([MedicationRequest: "Metformin"])
  and ((exists "Stopped Today"([MedicationRequest: "Metformin"]) and not exists "After Today"([MedicationRequest: "Metformin"]))
       or (exists "Draft"([MedicationRequest: "Metformin"]) and "Metformin Dose Known" and Coalesce("Metformin Daily Mg" <= 1000, false)))
// Spoken question: Did the doctor lower the metformin dose or review it for the reduced kidney function? (Yes covers the nudge.)

// ---------- D6 New diabetes drug added while a sulfonylurea or insulin continues (T2, shadow first; V candidate, refuter FIX) ----------
// Sources: ADA 9.17 (A, S222; reassess need and dose of drugs that raise hypoglycaemia risk when a drug is added);
//          ADA 9.22 (A, S222) with Table 9.3 (S227: an empiric insulin dose reduction at GLP-1 RA start when A1C is 8% or less).
// Arm a: a new SGLT2 inhibitor, GLP-1 RA, DPP-4 inhibitor or pioglitazone, with a sulfonylurea continuing, and HbA1c under 8 (or none): the 8 cut is a design choice.
// Arm b: a new SGLT2 inhibitor, DPP-4 inhibitor or pioglitazone, with insulin continuing, HbA1c under 8 (or none): design choice.
// Arm c: a new GLP-1 RA (incl. tirzepatide), with insulin continuing, HbA1c 8 or less (or none): ADA Table 9.3.
// "Continuing" = a current prescription. Not suppressed by relaxed goals or frailty (older frail people are the main group). Suppressed while 5d is open.
// Ranker: C9 open shows before D6 (C9's own SGLT2 start would otherwise trigger D6 at the next draft line). Run in shadow first (high volume in India).
define "RD6 Started Non GLP": 
  exists "Started"([MedicationRequest: "SGLT2 Inhibitors"])
  or exists "Started"([MedicationRequest: "DPP-4 Inhibitors"])
  or exists "Started"([MedicationRequest: "Pioglitazone"])

define "RD6 Started GLP": exists "Started"([MedicationRequest: "GLP-1 RA"])

define "RD6 SU Arm":
  ("RD6 Started Non GLP" or "RD6 Started GLP")
  and exists "Current"([MedicationRequest: "Sulfonylureas"])
  and "HbA1c Below 8 Or None"

define "RD6 Insulin Non GLP Arm":
  "RD6 Started Non GLP" and exists "Current"([MedicationRequest: "Insulins"]) and "HbA1c Below 8 Or None"

define "RD6 Insulin GLP Arm":
  "RD6 Started GLP" and exists "Current"([MedicationRequest: "Insulins"]) and "HbA1c At Most 8 Or None"

define "RD6 Fires": "RD6 SU Arm" or "RD6 Insulin Non GLP Arm" or "RD6 Insulin GLP Arm"

define "RD6 Suppressed": "R5d Open"

define "RD6 Eligible": "RD6 Fires" and not "RD6 Suppressed"

// Covered: the sulfonylurea or insulin dose is lower in the draft, or it is stopped today.
define "RD6 Covered By Record":
  "RD6 Eligible"
  and ("Dose Lowered Today"("SU Or Insulin Meds") or exists "Dropped Today"("SU Or Insulin Meds"))
// Spoken question: Did the doctor check or lower the sulfonylurea or insulin dose when adding the new medicine, or say why not? (Yes covers the nudge.)

// ---------- D8 Pregnancy intended, diabetes on non-insulin drugs (T2; V candidate, refuter FIX) ----------
// Sources: ADA 9.32a (A/C, S233), 9.32b (A/E, S233). Needs the pregnancy-intention answer ("Planned Pregnancy Stated" reads the value, v0.5.0).
// Pulse supply of LOINC 86645-9 is INFERRED: without it the rule is dead. Female 15 to 49. A known or possible pregnancy is 1b's (suppressed here).
define "RD8 On Non Insulin Drug":
  exists "After Today"([MedicationRequest: "SGLT2 Inhibitors"])
  or exists "After Today"([MedicationRequest: "GLP-1 RA"])
  or exists "After Today"([MedicationRequest: "DPP-4 Inhibitors"])
  or exists "After Today"([MedicationRequest: "Pioglitazone"])
  or exists "After Today"([MedicationRequest: "Sulfonylureas"])

define "RD8 Population":
  "Is Female" and "Age" between 15 and 49 and "Has Known Diabetes" and "Planned Pregnancy Stated"

define "RD8 Fires": "RD8 Population" and "RD8 On Non Insulin Drug"

define "RD8 Suppressed":
  "Possible Pregnancy" or exists ("Not Refuted"([Condition: "Sterilisation Or Hysterectomy"]))

define "RD8 Eligible": "RD8 Fires" and not "RD8 Suppressed"

// Covered: one of these drugs is stopped today (a switch is a stop plus a start), or an obstetrics or internal medicine referral today.
define "RD8 Covered By Record":
  "RD8 Population" and not "RD8 Suppressed"
  and (((exists "Stopped Today"([MedicationRequest: "SGLT2 Inhibitors"])
       or exists "Stopped Today"([MedicationRequest: "GLP-1 RA"])
       or exists "Stopped Today"([MedicationRequest: "DPP-4 Inhibitors"])
       or exists "Stopped Today"([MedicationRequest: "Pioglitazone"])
       or exists "Stopped Today"([MedicationRequest: "Sulfonylureas"]))
        and not "RD8 On Non Insulin Drug")  // v0.5.1 (refute F2): a stop covers only when no non-insulin class remains after today
       or "Ordered Today"([ServiceRequest: "Obstetrics Referral"])
       or "Ordered Today"([ServiceRequest: "Internal Medicine"]))
// Spoken question: Did the doctor talk about stopping or changing the diabetes medicines before pregnancy? (Yes covers the nudge.)

// ---------- D9 Age 65 or more on a sulfonylurea or insulin with HbA1c under 7 (T3, shadow; V ruling 6) ----------
// Sources: ADA 9.15 (A, S222; intensify or deintensify), 9.17 (A, S222), text S227 (de-escalate the drugs most likely to cause harm first).
// Age 65 and the cuts are shadow-tunable, not ADA numbers. HbA1c under 7, or under 8 when a frailty or palliative record exists (frailty widens the cut).
// Relaxed goals and frailty do NOT suppress (V ruling 6; the refuter: they are the target group). Suppressed only while 5d is open (5d wins).
define "RD9 Cut": if "Frailty Or Palliative Record" then 8.0 else 7.0

define "RD9 Base":
  "Age" >= 65
  and Coalesce("Num"("Latest HbA1c 90d") < "RD9 Cut", false)

define "RD9 Fires": "RD9 Base" and exists "After Today"("SU Or Insulin Meds")

define "RD9 Suppressed": "R5d Open"

define "RD9 Eligible": "RD9 Fires" and not "RD9 Suppressed"

// Covered: the sulfonylurea or insulin dose is lower in the draft, or it is stopped today.
define "RD9 Covered By Record":
  "RD9 Base" and not "RD9 Suppressed"
  and ("Dose Lowered Today"("SU Or Insulin Meds") or exists "Dropped Today"("SU Or Insulin Meds"))
// Spoken question: Did the doctor reduce or stop the sugar medicine, or say why the dose stays? (Yes covers the nudge.)

// ---------- D10 SGLT2 inhibitor: ketoacidosis counselling and surgery (V ruling 7) ----------
// Sources: ADA 9.39 (E, S233; the rec covers any diabetes treated with SGLT inhibition, so no T2D gate), Table 9.2 (S218: hold 3 to 4 days before planned surgery).
// D10a: an SGLT2 inhibitor started today, spoken counselling only (T3). Covered by record: none.
define "RD10a Fires": exists "Started"([MedicationRequest: "SGLT2 Inhibitors"])
define "RD10a Suppressed": false
define "RD10a Eligible": "RD10a Fires" and not "RD10a Suppressed"
define "RD10a Covered By Record": false   // spoken only
// Spoken question: Did the doctor explain the warning signs of ketoacidosis and when to stop the tablet? (Yes covers the nudge.)

// D10b: an SGLT2 inhibitor continuing while surgery is advised today (T1): stop 3 to 4 days before. Surgery flag is Pulse-owned (spec section 9).
// Adds a counselling item; it is not merged into 2b's list. Covered when the SGLT2 inhibitor is stopped today and none is left.
define "RD10b Fires": exists "After Today"([MedicationRequest: "SGLT2 Inhibitors"]) and "R2b Fires"
define "RD10b Suppressed": false
define "RD10b Eligible": "RD10b Fires" and not "RD10b Suppressed"

define "RD10b Covered By Record":
  "R2b Fires"
  and exists "Current"([MedicationRequest: "SGLT2 Inhibitors"])
  and exists "Stopped Today"([MedicationRequest: "SGLT2 Inhibitors"])
  and not exists "After Today"([MedicationRequest: "SGLT2 Inhibitors"])
// Spoken question: Did the doctor say to stop the SGLT2 tablet 3 to 4 days before the operation? (Yes covers the nudge.)

// ---------- D11 Glucose under 54 on insulin and no glucagon: an extra line on the 5d card (T1 as part of 5d; V candidate, refuter KEEP) ----------
// Source: ADA 9.28 (A/B, S231). Not a separate display slot (ranker). Needs 5d's Level 2 gate, else it would fire on every insulin user.
// Whether glucagon is stocked in India is unknown (flag). No glucagon prescription (active or completed) in the last 24 months.
define "Glucagon Rx 24m":
  exists ([MedicationRequest: "Glucagon"] M
    where M.status in {'active', 'completed'} and M.authoredOn after ("Consult Start" - 24 months))

define "RD11 Fires":
  "R5d Fires" and "R5d Is Level 2"
  and exists "Current"([MedicationRequest: "Insulins"])
  and not "Glucagon Rx 24m"

define "RD11 Suppressed": false   // as 5d: 5d has no suppression

define "RD11 Eligible": "RD11 Fires" and not "RD11 Suppressed"

define "RD11 Covered By Record": "RD11 Eligible" and exists "Draft"([MedicationRequest: "Glucagon"])
// Spoken question: Did the doctor prescribe glucagon or explain how the family should treat a severe low? (Yes covers the nudge.)

// ---------- D12 DPP-4 inhibitor together with a GLP-1 RA or tirzepatide (T3; V candidate, refuter KEEP) ----------
// Source: ADA 9.18 (B, S222). Covered: the DPP-4 inhibitor stopped today and none left.
define "RD12 Fires":
  exists "After Today"([MedicationRequest: "DPP-4 Inhibitors"]) and exists "After Today"([MedicationRequest: "GLP-1 RA"])

define "RD12 Suppressed": false

define "RD12 Eligible": "RD12 Fires" and not "RD12 Suppressed"

define "RD12 Covered By Record":
  exists "Current"([MedicationRequest: "DPP-4 Inhibitors"])
  and exists "Stopped Today"([MedicationRequest: "DPP-4 Inhibitors"])
  and not exists "After Today"([MedicationRequest: "DPP-4 Inhibitors"])
  and exists "After Today"([MedicationRequest: "GLP-1 RA"])
// Spoken question: Did the doctor stop the gliptin, or say why both are needed? (Yes covers the nudge.)

// ---------- D15 Insulin started while metformin, an SGLT2 inhibitor or a GLP-1 RA is stopped (T2; V ruling 10, refuter M4) ----------
// Source: ADA 9.23 (A, S222; continue metformin, SGLT2 inhibitor or GLP-1 RA when insulin is started).
// "Insulin started" = insulin in the draft and none current. A stop counts only when no drug of that class is left after today
// (a switch inside the class is not a stop). A metformin stop at eGFR under 30 does not count (C1 asks for it). No T2D gate.
// Covered: none by record; undoing the stop turns Fires false (as for C2).
define "RD15 Insulin Started":
  exists "Draft"([MedicationRequest: "Insulins"]) and not exists "Current"([MedicationRequest: "Insulins"])

define "RD15 Metformin Stopped":
  exists "Stopped Today"([MedicationRequest: "Metformin"])
  and not exists "After Today"([MedicationRequest: "Metformin"])
  and not Coalesce("Num"("Latest eGFR 12m") < 30, false)

define "RD15 SGLT2 Stopped":
  exists "Stopped Today"([MedicationRequest: "SGLT2 Inhibitors"])
  and not exists "After Today"([MedicationRequest: "SGLT2 Inhibitors"])

define "RD15 GLP1 Stopped":
  exists "Stopped Today"([MedicationRequest: "GLP-1 RA"])
  and not exists "After Today"([MedicationRequest: "GLP-1 RA"])

define "RD15 Fires":
  "RD15 Insulin Started" and ("RD15 Metformin Stopped" or "RD15 SGLT2 Stopped" or "RD15 GLP1 Stopped")

define "RD15 Suppressed": false

define "RD15 Eligible": "RD15 Fires" and not "RD15 Suppressed"

define "RD15 Covered By Record": false
// Spoken question: Did the doctor say why the metformin, SGLT2 tablet or GLP-1 medicine is stopped when starting insulin, or keep it? (Yes covers the nudge.)
