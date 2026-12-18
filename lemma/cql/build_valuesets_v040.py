#!/usr/bin/env python3
"""Build the v0.4.0 (re-run at 0.4.2) FHIR R4 ValueSets (acute-care batch) into valuesets/.

Run from lemma/cql:  python3 build_valuesets_v040.py
Writes new files only; it does not touch the v0.3.0 exports.
Sources of the codes:
  RxNorm  - ingredient codes read from the knowledge graph (kg.concepts), 18 Dec 2026.
  LOINC   - kg.concepts where present; the rest are INFERRED from LOINC and flagged below.
  ICD-10-CM - written from the ICD-10-CM code set (not in kg.concepts); INFERRED for Pulse.
No SNOMED members are added: Pulse may send SNOMED, so the diagnosis sets are INFERRED.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "valuesets")
BASE = "https://even.in/fhir/ValueSet/"
SYS = {
    "RXNORM": "http://www.nlm.nih.gov/research/umls/rxnorm",
    "LOINC": "http://loinc.org",
    "ICD10CM": "http://hl7.org/fhir/sid/icd-10-cm",
}
VERSION = "0.4.2"

def write(slug, title, system, concepts, desc, kind):
    vs = {
        "resourceType": "ValueSet",
        "url": BASE + slug,
        "version": VERSION,
        "name": "".join(w.capitalize() for w in slug.replace("_", "-").split("-")),
        "title": title,
        "status": "active",
        "experimental": True,
        "date": "2026-12-18",
        "publisher": "Even Healthcare",
        "description": "Lemma v0.4.2 %s value set. %s" % (kind, desc),
        "compose": {"include": [{"system": SYS[system],
                                 "concept": [{"code": c, "display": d} for c, d in concepts]}]},
    }
    with open(os.path.join(OUT, slug + ".json"), "w") as f:
        json.dump(vs, f, indent=2)
        f.write("\n")
    print("wrote", slug, len(concepts))

ICD_NOTE = "ICD-10-CM codes written from the code set, not read from the knowledge graph (INFERRED for Pulse). No SNOMED members."
RX_NOTE = "RxNorm ingredient codes read from kg.concepts on 18 Dec 2026."

# ---------------- diagnoses ----------------
DX = {
 "dengue": ("Dengue", [("A90", "Dengue fever [classical dengue]"), ("A91", "Dengue hemorrhagic fever")], "ICD-10-CM A90, A91."),
 "fever-dx": ("Fever (R50)", [("R50", "Fever of other and unknown origin"), ("R50.2", "Drug induced fever"), ("R50.8", "Other specified fever"),
     ("R50.81", "Fever presenting with conditions classified elsewhere"), ("R50.82", "Postprocedural fever"),
     ("R50.84", "Febrile nonhemolytic transfusion reaction"), ("R50.9", "Fever, unspecified")], "ICD-10-CM R50.x. v0.4.1: R50.83 (postvaccination fever) is left out (V to decide)."),
 "acute-sinusitis": ("Acute Sinusitis", [("J01", "Acute sinusitis")] + [(c, "Acute sinusitis " + n) for c, n in [
     ("J01.0", "maxillary"), ("J01.00", "maxillary, unspecified"), ("J01.01", "recurrent acute maxillary"),
     ("J01.1", "frontal"), ("J01.10", "frontal, unspecified"), ("J01.11", "recurrent acute frontal"),
     ("J01.2", "ethmoidal"), ("J01.20", "ethmoidal, unspecified"), ("J01.21", "recurrent acute ethmoidal"),
     ("J01.3", "sphenoidal"), ("J01.30", "sphenoidal, unspecified"), ("J01.31", "recurrent acute sphenoidal"),
     ("J01.4", "pansinusitis"), ("J01.40", "pansinusitis, unspecified"), ("J01.41", "recurrent acute pansinusitis"),
     ("J01.8", "other"), ("J01.80", "other"), ("J01.81", "recurrent, other"),
     ("J01.9", "unspecified"), ("J01.90", "unspecified"), ("J01.91", "recurrent, unspecified")]], "ICD-10-CM J01.x (A7)."),
 "diarrhoea-acute": ("Acute Diarrhoea", [("A09", "Infectious gastroenteritis and colitis, unspecified"), ("K52.9", "Noninfective gastroenteritis and colitis, unspecified"),
     ("R19.7", "Diarrhea, unspecified")], "ICD-10-CM A09, K52.9, R19.7 (A18)."),
 "spine-pain": ("Spine Pain", [("M54.1", "Radiculopathy"), ("M54.10", "Radiculopathy, site unspecified"), ("M54.11", "Radiculopathy, occipito-atlanto-axial region"),
     ("M54.12", "Radiculopathy, cervical region"), ("M54.13", "Radiculopathy, cervicothoracic region"), ("M54.14", "Radiculopathy, thoracic region"),
     ("M54.15", "Radiculopathy, thoracolumbar region"), ("M54.16", "Radiculopathy, lumbar region"), ("M54.17", "Radiculopathy, lumbosacral region"), ("M54.18", "Radiculopathy, sacral and sacrococcygeal region"),
     ("M54.2", "Cervicalgia"), ("M54.3", "Sciatica"), ("M54.30", "Sciatica, unspecified side"), ("M54.31", "Sciatica, right side"), ("M54.32", "Sciatica, left side"),
     ("M54.4", "Lumbago with sciatica"), ("M54.40", "Lumbago with sciatica, unspecified side"), ("M54.41", "Lumbago with sciatica, right side"), ("M54.42", "Lumbago with sciatica, left side"),
     ("M54.5", "Low back pain"), ("M54.50", "Low back pain, unspecified"), ("M54.51", "Vertebrogenic low back pain"), ("M54.59", "Other low back pain"),
     ("M54.6", "Pain in thoracic spine"), ("M54.8", "Other dorsalgia"), ("M54.89", "Other dorsalgia"), ("M54.9", "Dorsalgia, unspecified"),
     ("M50", "Cervical disc disorders"), ("M50.0", "Cervical disc disorder with myelopathy"), ("M50.1", "Cervical disc disorder with radiculopathy"),
     ("M50.2", "Other cervical disc displacement"), ("M50.3", "Other cervical disc degeneration"), ("M50.8", "Other cervical disc disorders"), ("M50.9", "Cervical disc disorder, unspecified"),
     ("M51", "Thoracic, thoracolumbar and lumbosacral intervertebral disc disorders"), ("M51.0", "Intervertebral disc disorders with myelopathy"),
     ("M51.1", "Intervertebral disc disorders with radiculopathy"), ("M51.2", "Other intervertebral disc displacement"), ("M51.3", "Other intervertebral disc degeneration"),
     ("M51.4", "Schmorl's nodes"), ("M51.8", "Other intervertebral disc disorders"), ("M51.9", "Intervertebral disc disorder, unspecified")],
     "ICD-10-CM M54.1-M54.9 (not M54.0), M50, M51 (A9 and A12 merged)."),
 "animal-bite": ("Animal Bite Or Rabies Exposure", [("W54", "Bitten or struck by dog"), ("W54.0", "Bitten by dog"), ("W54.0XXA", "Bitten by dog, initial encounter"),
     ("W55", "Contact with other mammals"), ("W55.0", "Contact with cat"),
     ("W55.01XA", "Bitten by cat, initial encounter"), ("W55.81XA", "Bitten by other mammal, initial encounter"),
     ("Z20.3", "Contact with and (suspected) exposure to rabies")], "ICD-10-CM W54, W55 bite codes, Z20.3 (A16). v0.4.1: T14.1 (open wound), W54.1 (struck by dog), W55.89XA (other contact) and subsequent-encounter (D) and sequela (S) codes are left out."),
 "pneumonia": ("Pneumonia Or Lower Respiratory Infection", [(c, n) for c, n in [("J12", "Viral pneumonia, not elsewhere classified"), ("J12.9", "Viral pneumonia, unspecified"),
     ("J13", "Pneumonia due to Streptococcus pneumoniae"), ("J14", "Pneumonia due to Hemophilus influenzae"), ("J15", "Bacterial pneumonia, not elsewhere classified"),
     ("J15.9", "Unspecified bacterial pneumonia"), ("J16", "Pneumonia due to other infectious organisms"), ("J17", "Pneumonia in diseases classified elsewhere"),
     ("J18", "Pneumonia, unspecified organism"), ("J18.0", "Bronchopneumonia, unspecified organism"), ("J18.1", "Lobar pneumonia, unspecified organism"), ("J18.9", "Pneumonia, unspecified organism"),
     ("J22", "Unspecified acute lower respiratory infection")]], "ICD-10-CM J12-J18, J22 (A8, A6 exclusion)."),
 "uti": ("Urinary Tract Infection", [("N39.0", "Urinary tract infection, site not specified"), ("N30", "Cystitis"), ("N30.0", "Acute cystitis"), ("N30.00", "Acute cystitis without hematuria"),
     ("N30.01", "Acute cystitis with hematuria"), ("N30.9", "Cystitis, unspecified"), ("N30.90", "Cystitis, unspecified without hematuria"), ("N30.91", "Cystitis, unspecified with hematuria"),
     ("N10", "Acute pyelonephritis"), ("N11", "Chronic tubulo-interstitial nephritis"), ("N11.9", "Chronic tubulo-interstitial nephritis, unspecified"), ("N12", "Tubulo-interstitial nephritis, not specified as acute or chronic")],
     "ICD-10-CM N39.0, N30.x, N10-N12 (A24)."),
 "pyelonephritis": ("Pyelonephritis", [("N10", "Acute pyelonephritis"), ("N12", "Tubulo-interstitial nephritis, not specified as acute or chronic")], "ICD-10-CM N10, N12 (A24, A25)."),
 "urinary-stone": ("Urinary Stone", [("N20", "Calculus of kidney and ureter"), ("N20.0", "Calculus of kidney"), ("N20.1", "Calculus of ureter"), ("N20.2", "Calculus of kidney with calculus of ureter"),
     ("N20.9", "Urinary calculus, unspecified"), ("N21", "Calculus of lower urinary tract"), ("N21.0", "Calculus in bladder"), ("N22", "Calculus of urinary tract in diseases classified elsewhere"),
     ("N23", "Unspecified renal colic")], "ICD-10-CM N20-N23 (A24 complicated UTI)."),
 "headache-dx": ("Headache", [("R51", "Headache"), ("R51.0", "Headache with orthostatic component, not elsewhere classified"), ("R51.9", "Headache, unspecified"),
     ("G44", "Other headache syndromes"), ("G44.0", "Vascular headache syndromes"), ("G44.1", "Vascular headache, not elsewhere classified"), ("G44.2", "Tension-type headache"),
     ("G44.20", "Tension-type headache, unspecified"), ("G44.21", "Episodic tension-type headache"), ("G44.22", "Chronic tension-type headache"), ("G44.3", "Post-traumatic headache"),
     ("G44.8", "Other specified headache syndromes"), ("G44.89", "Other headache syndrome"),
     ("G43", "Migraine"), ("G43.0", "Migraine without aura"), ("G43.00", "Migraine without aura, not intractable"), ("G43.1", "Migraine with aura"), ("G43.10", "Migraine with aura, not intractable"),
     ("G43.7", "Chronic migraine without aura"), ("G43.8", "Other migraine"), ("G43.9", "Migraine, unspecified"), ("G43.90", "Migraine, unspecified, not intractable")],
     "ICD-10-CM R51.x, G44.x, G43.x (A21)."),
 "migraine": ("Migraine", [("G43", "Migraine"), ("G43.0", "Migraine without aura"), ("G43.00", "Migraine without aura, not intractable"), ("G43.01", "Migraine without aura, intractable"),
     ("G43.1", "Migraine with aura"), ("G43.10", "Migraine with aura, not intractable"), ("G43.11", "Migraine with aura, intractable"), ("G43.7", "Chronic migraine without aura"),
     ("G43.8", "Other migraine"), ("G43.9", "Migraine, unspecified"), ("G43.90", "Migraine, unspecified, not intractable"), ("G43.91", "Migraine, unspecified, intractable")], "ICD-10-CM G43.x (A21 suppression)."),
 "acute-cough-bronchitis": ("Acute Cough Or Bronchitis", [("R05", "Cough"), ("R05.1", "Acute cough"), ("R05.9", "Cough, unspecified"), ("J20", "Acute bronchitis"), ("J20.9", "Acute bronchitis, unspecified"), ("J40", "Bronchitis, not specified as acute or chronic")],
     "ICD-10-CM R05.x, J20.x, J40 (A6 steroid arm)."),
 "chronic-lung-disease": ("Asthma Or COPD", [("J41", "Simple and mucopurulent chronic bronchitis"), ("J42", "Unspecified chronic bronchitis"), ("J43", "Emphysema"), ("J44", "Other chronic obstructive pulmonary disease"),
     ("J44.1", "COPD with acute exacerbation"), ("J44.9", "COPD, unspecified"), ("J45", "Asthma"), ("J45.0", "Predominantly allergic asthma"), ("J45.2", "Mild intermittent asthma"), ("J45.3", "Mild persistent asthma"),
     ("J45.4", "Moderate persistent asthma"), ("J45.5", "Severe persistent asthma"), ("J45.9", "Other and unspecified asthma"), ("J45.90", "Unspecified asthma"), ("J47", "Bronchiectasis")], "ICD-10-CM J41-J45, J47 (A6 exclusion)."),
 "hypothyroidism": ("Hypothyroidism", [("E02", "Subclinical iodine-deficiency hypothyroidism"), ("E03", "Other hypothyroidism"), ("E03.0", "Congenital hypothyroidism with diffuse goiter"), ("E03.1", "Congenital hypothyroidism without goiter"),
     ("E03.2", "Hypothyroidism due to medicaments and other exogenous substances"), ("E03.3", "Postinfectious hypothyroidism"), ("E03.4", "Atrophy of thyroid (acquired)"), ("E03.5", "Myxedema coma"),
     ("E03.8", "Other specified hypothyroidism"), ("E03.9", "Hypothyroidism, unspecified"), ("E89.0", "Postprocedural hypothyroidism")], "ICD-10-CM E02, E03.x, E89.0 (A34)."),
 "thyroid-cancer-ablation": ("Thyroid Cancer Or Ablation", [("C73", "Malignant neoplasm of thyroid gland"), ("Z85.850", "Personal history of malignant neoplasm of thyroid"), ("Z90.01", "Acquired absence of thyroid"),
     ("Z92.3", "Personal history of irradiation")], "ICD-10-CM C73, Z85.850, Z90.01, Z92.3 (A34 suppression)."),
 "sterilisation-hysterectomy": ("Sterilisation Or Hysterectomy", [("Z90.710", "Acquired absence of both cervix and uterus"), ("Z90.711", "Acquired absence of uterus with remaining cervical stump"),
     ("Z90.712", "Acquired absence of cervix with remaining uterus"), ("Z98.51", "Tubal ligation status"), ("Z30.2", "Encounter for sterilization")], "ICD-10-CM Z90.71x, Z98.51, Z30.2 (A37 suppression)."),
 "bleeding-dx": ("Active Bleeding", [("R04.0", "Epistaxis"), ("R04.2", "Hemoptysis"), ("R04.89", "Hemorrhage from other sites in respiratory passages"), ("R04.9", "Hemorrhage from respiratory passages, unspecified"),
     ("K92.0", "Hematemesis"), ("K92.1", "Melena"), ("K92.2", "Gastrointestinal hemorrhage, unspecified"), ("R31.0", "Gross hematuria"), ("R31.9", "Hematuria, unspecified"),
     ("R23.3", "Spontaneous ecchymoses"), ("R58", "Hemorrhage, not elsewhere classified"), ("N93.9", "Abnormal uterine and vaginal bleeding, unspecified")], "ICD-10-CM R04.x, K92.0-K92.2, R31.x, R23.3, R58, N93.9 (A3 active bleeding)."),
}
for slug, (title, concepts, desc) in DX.items():
    write(slug, title, "ICD10CM", concepts, desc + " " + ICD_NOTE, "diagnosis")

# ---------------- labs and observations (LOINC) ----------------
LAB = {
 "dengue-test": ("Dengue Test", [("75377-2", "Dengue virus NS1 Ag [Presence] in Serum, Plasma or Blood by Rapid immunoassay"), ("101206-1", "Dengue virus NS1 Ag [Units/volume] in Serum or Plasma by Immunoassay"),
     ("25338-5", "Dengue virus IgM Ab [Presence] in Serum"), ("29663-2", "Dengue virus IgM Ab [Presence] in Serum or Plasma by Immunoassay"),
     ("23968-1", "Dengue virus IgM Ab [Units/volume] in Serum"), ("23992-1", "Dengue virus IgM Ab [Units/volume] in Serum by Immunoassay"),
     ("110839-8", "Dengue virus IgM Ab [Measurement] in Serum"), ("95688-8", "Dengue virus 1+2+3+4 IgM Ab [Presence] in Specimen by Immunoassay")], "NS1 codes from kg.concepts. v0.4.1: the IgG-inclusive codes 111338-0 and 104595-4 are removed (a past infection read as dengue today); the IgM codes were confirmed to exist in a public LOINC expansion on 19 Dec 2026 and are INFERRED for Pulse (not in kg.concepts). A positive result is read from Observation.interpretation (POS, A, AA, H, DET)."),
 "platelets": ("Platelets", [("777-3", "Platelets [#/volume] in Blood by Automated count"), ("26515-7", "Platelets [#/volume] in Blood")], "LOINC 26515-7 from kg.concepts; 777-3 INFERRED. Unit: 10*3/uL (thousands per microlitre) or per cu.mm; the rule compares against 50000 per cu.mm and the adapter must send per cu.mm."),
 "haematocrit": ("Haematocrit", [("4544-3", "Hematocrit [Volume Fraction] of Blood by Automated count"), ("20570-8", "Hematocrit [Volume Fraction] of Blood")], "LOINC INFERRED (not in kg.concepts)."),
 "ast-alt": ("AST Or ALT", [("1920-8", "Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma"), ("110764-8", "Aspartate aminotransferase [Measurement] in Serum or Plasma"),
     ("1742-6", "Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma"), ("110094-0", "Alanine aminotransferase [Measurement] in Serum or Plasma")], "LOINC 1920-8, 110764-8, 110094-0 from kg.concepts; 1742-6 INFERRED. Units U/L."),
 "body-temperature": ("Body Temperature", [("8310-5", "Body temperature")], "LOINC 8310-5 from kg.concepts. Celsius or Fahrenheit: the rules treat a value above 45 as Fahrenheit."),
 "respiratory-rate": ("Respiratory Rate", [("9279-1", "Respiratory rate")], "LOINC 9279-1 from kg.concepts. Pulse does not hold a respiratory rate today (CANDIDATES.md); the arm that uses it stays dormant until the adapter sends it."),
 "spo2": ("Oxygen Saturation", [("59408-5", "Oxygen saturation in Arterial blood by Pulse oximetry"), ("59410-1", "Oxygen saturation in Arterial blood by Pulse oximetry --on room air"), ("2708-6", "Oxygen saturation in Arterial blood")], "LOINC from kg.concepts."),
 "tsh": ("TSH", [("3016-3", "Thyrotropin [Units/volume] in Serum or Plasma"), ("11580-8", "Thyrotropin [Units/volume] in Serum or Plasma by Detection limit <= 0.005 mIU/L"), ("110665-7", "Thyrotropin [Measurement] in Serum or Plasma")], "LOINC 110665-7 from kg.concepts; 3016-3 and 11580-8 INFERRED. Units mIU/L."),
 "vitamin-d-25oh": ("25-Hydroxyvitamin D", [("62292-8", "25-Hydroxyvitamin D3+25-Hydroxyvitamin D2 [Mass/volume] in Serum or Plasma"), ("1989-3", "25-Hydroxyvitamin D3 [Mass/volume] in Serum or Plasma")], "LOINC 62292-8 from kg.concepts; 1989-3 INFERRED. v0.4.1: 14635-7 (a moles/volume code) is removed. The rules read the Observation unit: ng/mL as is, nmol/L divided by 2.496, any other unit fails closed."),
 "pregnancy-test": ("Pregnancy Test", [("2106-3", "Choriogonadotropin [Presence] in Urine"), ("110663-2", "Choriogonadotropin.beta subunit [Measurement] in Serum or Plasma"),
     ("19080-1", "Choriogonadotropin [Units/volume] in Serum or Plasma"), ("21198-7", "Choriogonadotropin (pregnancy test) [Units/volume] in Serum or Plasma"), ("2118-8", "Choriogonadotropin [Presence] in Serum or Plasma")], "LOINC 2106-3 and 110663-2 from kg.concepts; others INFERRED. Also used for ServiceRequest codes."),
 "urine-culture": ("Urine Culture", [("630-4", "Bacteria identified in Urine by Culture")], "LOINC 630-4 INFERRED. Also used for ServiceRequest codes."),
}
for slug, (title, concepts, desc) in LAB.items():
    write(slug, title, "LOINC", concepts, desc, "lab")

# ---------------- medicines (RxNorm ingredients) ----------------
RX = {
 "nitrofurantoin": ("Nitrofurantoin", [("7454", "nitrofurantoin")], "Nitrofurantoin (A25)."),
 "retinoid-oral": ("Oral Retinoids", [("16818", "acitretin"), ("6064", "isotretinoin")], "Isotretinoin and acitretin (A37)."),
 "levothyroxine": ("Levothyroxine", [("10582", "levothyroxine")], "Levothyroxine (A34)."),
 "vitamin-d": ("Vitamin D", [("4018", "ergocalciferol"), ("11253", "vitamin D"), ("1244014", "vitamin D3")], "Ergocalciferol, vitamin D, vitamin D3 (cholecalciferol) (A31)."),
 "corticosteroid-oral": ("Oral Corticosteroids", [("3264", "dexamethasone"), ("22396", "deflazacort"), ("6902", "methylprednisolone"), ("8638", "prednisolone"), ("8640", "prednisone")],
     "Systemic corticosteroids (A6). RxNorm ingredient codes do not carry the route, so an injection of the same drug also matches; hydrocortisone and betamethasone are left out because topical use is common."),
 "rabies-prophylaxis": ("Rabies Prophylaxis", [("830477", "rabies immune globulin, human 150 UNT/ML Injection [Imogam]")], "Rabies immune globulin only (the vaccine product codes are not in the graph; pharmacy must add them) (A16)."),
 "lemma-unsafe-pregnancy-fallback": ("Unsafe In Pregnancy (Lemma fallback)", [("37925", "orlistat"), ("8687", "primaquine"), ("1991302", "semaglutide"), ("475968", "liraglutide"), ("1551291", "dulaglutide"),
     ("60548", "exenatide"), ("2601723", "tirzepatide"), ("16818", "acitretin"), ("6064", "isotretinoin"), ("3640", "doxycycline"), ("6980", "minocycline"), ("10395", "tetracycline"), ("6513", "lymecycline")],
     "LEMMA FALLBACK, additions only (A28): primaquine (EVEN:1565:protocol_lines[25]), weight-loss drugs (EVEN:1556:protocol_lines[24]), oral retinoids (EVEN:1563:protocol_lines[127]), tetracyclines (NICE:1050:recommendation:prose-v3-c002-u4). even-ddi owns the production list L5 and should merge these in. v0.4.1: this set has its own URL and the CQL unions it with even-ddi's list, so it never shadows it."),
 "lemma-avoid-under-18-fallback": ("Avoid Under 18 (Lemma fallback)", [("6468", "loperamide")], "LEMMA FALLBACK, additions only (A20): loperamide in acute infectious diarrhoea under 18 (EVEN:1562:protocol_lines[22]). even-ddi owns the production list. v0.4.1: this set has its own URL and the CQL unions it with even-ddi's list, so it never shadows it."),
}
for slug, (title, concepts, desc) in RX.items():
    write(slug, title, "RXNORM", concepts, desc + " " + RX_NOTE, "medicine")
