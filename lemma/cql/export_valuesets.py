#!/usr/bin/env python3
"""Export FHIR R4 ValueSets for Lemma v0.3.0 from the live Neon KG (clinical_pathways)
and /workspace/clinical-pathways/ontology/terminology.db (RxNorm 12_26 + ATC crosswalk,
SNOMED CT International 2025-12-01, LOINC 2.83, ICD-10-CM FY2027).

Run:  python3 export_valuesets.py
Writes valuesets/*.json, valuesets/manifest.json, valuesets/valuesets_summary.csv,
valuesets/pharmacy_and_pulse_todo.json.
"""
import csv, json, os, sqlite3, sys
sys.path.insert(0, "/workspace/clinical-pathways")
import db  # Neon HTTP SQL helper used across clinical-pathways

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "valuesets")
TERM = "/workspace/clinical-pathways/ontology/terminology.db"
BASE = "https://even.in/fhir/ValueSet/"
SYS = {
    "RXNORM": "http://www.nlm.nih.gov/research/umls/rxnorm",
    "SNOMED": "http://snomed.info/sct",
    "LOINC": "http://loinc.org",
    "ICD10CM": "http://hl7.org/fhir/sid/icd-10-cm",
    "ATC": "http://www.whocc.no/atc",
    "PULSE": "https://even.in/fhir/CodeSystem/pulse-ingredient",
}
os.makedirs(OUT, exist_ok=True)
t = sqlite3.connect(TERM)

def rx_atc_rows():
    return t.execute("select x.code, c.code, c.pt, c.tty from rxnorm_xref x "
                     "join concepts c on c.code=x.rxcui and c.system='RXNORM' where x.sab='ATC'").fetchall()
ATC_ROWS = rx_atc_rows()

def med_members(prefixes, exclude=(), drop_names=(), extra_rxcui=(), ttys=("IN", "PIN")):
    """Ingredient-level (IN/PIN) RxNorm codes whose ATC code starts with a prefix."""
    m = {}
    for atc, rxcui, pt, tty in ATC_ROWS:
        if tty not in ttys:
            continue
        if any(atc.startswith(p) for p in prefixes) and not any(atc.startswith(e) for e in exclude):
            if pt.lower() in {d.lower() for d in drop_names}:
                continue
            m[rxcui] = pt
    for rxcui in extra_rxcui:
        row = t.execute("select pt from concepts where system='RXNORM' and code=?", (rxcui,)).fetchone()
        if not row:
            raise SystemExit(f"RxCUI {rxcui} not found")
        m[rxcui] = row[0]
    return [("RXNORM", k, v) for k, v in sorted(m.items(), key=lambda kv: kv[1].lower())]

def snomed_descendants(roots):
    out = set()
    for r in roots:
        if not t.execute("select 1 from concepts where system='SNOMED' and code=? and active=1", (r,)).fetchone():
            raise SystemExit(f"SNOMED root {r} missing/inactive")
        out |= {x[0] for x in t.execute(
            "with recursive d(x) as (select ? union select i.child_code from snomed_isa i "
            "join d on i.parent_code=d.x) select x from d", (r,))}
    res = []
    for code in sorted(out):
        row = t.execute("select pt, active from concepts where system='SNOMED' and code=?", (code,)).fetchone()
        if row and row[1] == 1:
            res.append(("SNOMED", code, row[0]))
    return res

def icd_prefix(prefixes):
    res = {}
    for p in prefixes:
        for code, pt in t.execute("select code, pt from concepts where system='ICD10CM' and active=1 "
                                  "and (code=? or code like ?)", (p, p + ".%")):
            res[code] = pt
        # ICD-10-CM category itself may be inactive as a header; keep it if present at all
        row = t.execute("select pt from concepts where system='ICD10CM' and code=?", (p,)).fetchone()
        if row:
            res[p] = row[0]
    return [("ICD10CM", k, v) for k, v in sorted(res.items())]

def icd_range_letters(letter_prefixes, lo, hi):
    res = {}
    for code, pt, act in t.execute("select code, pt, active from concepts where system='ICD10CM'"):
        cat = code[:3]
        if len(cat) == 3 and cat[0] in letter_prefixes and lo <= cat <= hi and act == 1:
            res[code] = pt
    return [("ICD10CM", k, v) for k, v in sorted(res.items())]

def loinc(codes):
    res = []
    for c in codes:
        row = t.execute("select long_common_name, status from loinc_details where loinc=?", (c,)).fetchone()
        if not row:
            raise SystemExit(f"LOINC {c} not found")
        if row[1] != "ACTIVE":
            print(f"  note: LOINC {c} status {row[1]} ({row[0]})")
        res.append(("LOINC", c, row[0]))
    return res

def kg_snomed_count(codes):
    codes = [c for s, c, d in codes if s == "SNOMED"]
    if not codes:
        return 0
    return int(db.rows("select count(*) c from kg.concepts where system='SNOMED' and code = any($1)", [codes])[0]["c"])

def kg_has(system, code):
    return bool(db.rows("select 1 from kg.concepts where system=$1 and code=$2 limit 1", [system, code]))

# ---------------- medicine ValueSets (ATC -> RxNorm ingredients) ----------------
MEDS = {
    # slug: (display name, ATC prefixes, excludes, drop names, extra RxCUIs, used by)
    "acei": ("ACE Inhibitors", ["C09AA"], [], [], [], "1d 1e 1f; C4 C5 C10 C11 C14"),
    "arb": ("ARBs", ["C09CA"], [], [], [], "1d 1e 1f; C4 C5 C10 C11 C14"),
    "ccb": ("Calcium Channel Blockers", ["C08CA", "C08DA", "C08DB"], [], [], [], "1f"),
    "beta-blocker": ("Beta Blockers", ["C07AA", "C07AB", "C07AG"], [], [], [], "1f; C11 C14"),
    "thiazide": ("Thiazide Diuretics", ["C03AA", "C03BA"], [], [], [], "1d 1f"),
    "loop-diuretic": ("Loop Diuretics", ["C03CA"], [], [], [], "1d 1f"),
    "mra": ("MRAs", ["C03DA"], [], [], [], "1d; C7"),
    "spironolactone": ("Spironolactone", ["C03DA01"], [], [], [], "1e"),
    "antihypertensive": ("Antihypertensives", ["C02", "C03", "C07", "C08", "C09"], [], [], [], "5a 5b 5c"),
    "nsaid-systemic": ("Systemic NSAIDs (L8)", ["M01A"], ["M01AX"], [], [], "1c"),
    "aspirin": ("Aspirin", ["B01AC06", "N02BA01"], [], [], [], "1c"),
    "sedative-60": ("Sedatives Older Adults (L7)", ["N05BA", "N05CD", "N05CF", "N05BB01", "R06AA", "R06AB", "R06AD"], [], [], [], "1c"),
    "domperidone": ("Domperidone", ["A03FA03"], [], [], [], "1a"),
    "statin": ("Statins (L11)", ["C10AA"], [], ["cerivastatin"], [], "1g; C12 C13"),
    "penicillin": ("Penicillins (L6)", ["J01C"], [], [], [], "1b"),
    "hypo-risk": ("Hypoglycaemia Risk Drugs", ["A10A", "A10BB", "A10BX02", "A10BX03"], [], [], [], "5d"),
    "diabetes-medicine": ("Diabetes Medicines", ["A10"], [], [], [], "3c"),
    "lipid-lowering": ("Lipid Lowering Drugs", ["C10"], [], ["cerivastatin"], [], "5g 3f"),
    "antibiotic-systemic": ("Systemic Antibiotics", ["J01"], [], [], [], "1j"),
    # new in v0.3.0
    "metformin": ("Metformin", ["A10BA02"], [], [], [], "C1 C2"),
    "sglt2": ("SGLT2 Inhibitors", ["A10BK"], [], [], [], "C9"),
    "anticoagulant-oral": ("Oral Anticoagulants (VKA + DOAC)", ["B01AA", "B01AF", "B01AE07"], [], [], [], "C3 C8; suppression"),
    "doac": ("DOACs", ["B01AF", "B01AE07"], [], [], [], "C3"),
    "arni": ("ARNI (sacubitril/valsartan)", ["C09DX04"], [], [], [], "C11 suppression", ("MIN",)),
    "ezetimibe": ("Ezetimibe", ["C10AX09"], [], [], [], "suppression"),
    "pcsk9": ("PCSK9 Inhibitors and inclisiran", ["C10AX13", "C10AX14", "C10AX16"], [], [], [], "suppression"),
    "antiplatelet": ("Antiplatelets (oral)", ["B01AC06", "B01AC04", "B01AC05", "B01AC07", "B01AC22", "B01AC24", "B01AC30"], [], [], [], "C14"),
    "hf-beta-blocker": ("Evidence-based HFrEF Beta Blockers", [], [], [], [], "C11"),
}
# Codes that the ATC prefix export above cannot find, appended to the named medicine sets (skipped if already present).
# Local "PULSE" codes have no ATC row. SNOMED voglibose and RxNorm 1605101 (NPH) are not returned by the ATC crosswalk
# for these sets. NPH is in diabetes-medicine because a patient on insulin has known diabetes (Orchestrator ruling, 19 Dec 2026).
NPH = ("RXNORM", "1605101", "insulin isophane, human")
VOGLIBOSE_PULSE = ("PULSE", "voglibose", "voglibose (local Pulse ingredient code)")
REMOGLIFLOZIN_PULSE = ("PULSE", "remogliflozin", "remogliflozin (local Pulse ingredient code)")
EXTRA_CODES = {
    "diabetes-medicine": [NPH, ("SNOMED", "1163442006", "voglibose"), VOGLIBOSE_PULSE, REMOGLIFLOZIN_PULSE],
    "sglt2": [REMOGLIFLOZIN_PULSE],
    "hypo-risk": [NPH],
}

def with_extra_codes(slug, members):
    have = {(s, c) for s, c, d in members}
    return members + [x for x in EXTRA_CODES.get(slug, []) if x[:2] not in have]

HF_BB_NAMES = ["bisoprolol", "carvedilol", "metoprolol", "nebivolol"]  # EVEN:1552:protocol_lines[61] names bisoprolol, carvedilol, nebivolol; metoprolol succinate is the fourth evidence-based agent (clinical lead to confirm)

def hf_bb():
    res = []
    for n in HF_BB_NAMES:
        rows = t.execute("select distinct c.code, c.pt from terms tm join concepts c on c.cid=tm.cid "
                         "where tm.norm=? and c.system='RXNORM' and c.tty='IN'", (n,)).fetchall()
        for code, pt in rows:
            res.append(("RXNORM", code, pt))
    return res

# ---------------- diagnosis ValueSets (ICD-10-CM prefixes + SNOMED descendants) ----------------
DX = {
    # slug: (name, icd prefixes, snomed roots, used by)
    "hypertension": ("Hypertension", ["I10", "I11", "I12", "I13", "I15"], ["38341003"], "5c; C10"),
    "diabetes": ("Diabetes", ["E10", "E11", "E12", "E13", "E14"], ["73211009"], "3a 3b 3g"),
    "type-2-diabetes": ("Type 2 Diabetes", ["E11"], ["44054006"], "3e"),
    "ckd": ("CKD", ["N18"], ["709044004"], "1b 1c 5b; C13"),
    "liver-disease": ("Liver Disease", ["K70", "K71", "K72", "K73", "K74", "K75", "K76", "K77"], ["235856003"], "1b"),
    "known-cvd": ("Known CVD (L10)", ["I20", "I21", "I22", "I23", "I24", "I25", "I63", "G45", "I70.2", "I73.9", "Z95.1", "Z95.5"],
                  ["414545008", "22298006", "230690007", "266257000", "399957001"], "5b 3f; C9 C12 C14"),
    "pregnancy": ("Pregnancy", ["Z33.1"], ["77386006"], "1b 1g"),
    "viral-urti": ("Viral URTI", ["J00", "J06", "J20"], ["54150009", "82272006"], "1j"),
    "fever-unspecified": ("Undifferentiated Fever", ["R50.9"], ["386661006"], "1j"),
    "pcos": ("PCOS", ["E28.2"], [], "3g"),
    "anaemia": ("Anaemia", [], ["271737000"], "5e (reference)"),
    # new in v0.3.0
    "atrial-fibrillation": ("Atrial Fibrillation", ["I48"], ["49436004"], "C8"),
    "heart-failure": ("Heart Failure", ["I50"], ["84114007"], "C9 C11"),
    "hfref": ("HFrEF / systolic heart failure", ["I50.2"], ["703272007", "417996009"], "C11"),
    "prior-mi": ("Myocardial Infarction (incl. old / history of)", ["I21", "I22", "I25.2"], ["22298006", "1755008", "399211009"], "C14"),
    "dyspepsia": ("Dyspepsia", ["K30"], ["162031009"], "C15"),
    "palliative-frailty": ("Palliative / hospice / frailty / poor health", ["Z51.5", "R54"], ["103735009", "385763009", "248279007"], "suppression"),
    "gi-bleed": ("Gastrointestinal bleeding", ["K92.0", "K92.1", "K92.2"], ["74474003"], "suppression (anticoagulation)"),
    "angioedema": ("Angioedema", ["T78.3"], ["41291007"], "suppression (ACEi)"),
    "hyperkalemia": ("Hyperkalemia", ["E87.5"], ["14140009"], "suppression (RAS blocker)"),
    "weight-loss": ("Weight loss", ["R63.4"], ["448765001"], "C15"),
    "haematuria": ("Haematuria", ["R31", "N02"], [], "C16"),
    "proteinuria": ("Proteinuria", ["R80"], ["274769005"], "C16"),
    "dialysis-or-eskd": ("Dialysis / end-stage kidney disease", ["Z99.2", "N18.6"], [], "C1 suppression"),
}
PREGNANCY_O = True

LABS = {
    "hba1c": ("HbA1c", ["4548-4"], "3a 3b 3c 3d 3g 3h"),
    "egfr": ("eGFR", ["33914-3", "62238-1", "98979-8"], "5f 3e; C1 C2 C3 C9 C13"),
    "uacr": ("UACR", ["9318-7", "14959-1"], "3e; C9 C10"),
    "creatinine": ("Creatinine", ["2160-0"], "1d 3e; C3"),
    "potassium": ("Potassium", ["2823-3"], "1d 1e; C5 C7"),
    "ldl": ("LDL", ["13457-7", "18262-6"], "5g 3f 3g"),
    "triglycerides": ("Triglycerides", ["2571-8"], "5g 3f"),
    "total-chol": ("Total Cholesterol", ["2093-3"], "5g 3g"),
    "glucose": ("Glucose", ["2345-7", "2339-0", "41653-7"], "5d"),
    "haemoglobin": ("Haemoglobin", ["718-7"], "5e"),
    "bp-panel": ("BP Panel", ["85354-9"], "5a 5b 5c"),
    "bmi": ("BMI", ["39156-5"], "3g"),
    "hdl": ("HDL", ["2085-9"], "3g"),
    "cpk": ("Creatine kinase (CPK)", ["2157-6"], "suppression (statin)"),
    "fobt-fit": ("Faecal occult blood / FIT", ["2335-8", "29771-3", "80372-6"], "C15"),
    "urine-acr-quant": ("Urine albumin/creatinine ratio (quantitative, incl. molar)", ["9318-7", "14959-1", "14585-4"], "C16"),
}

def vs_resource(slug, name, members, category, note):
    inc = {}
    for s, c, d in members:
        inc.setdefault(s, []).append({"code": c, "display": d})
    return {
        "resourceType": "ValueSet",
        "url": BASE + slug,
        "version": "0.3.0",
        "name": "".join(w.capitalize() for w in slug.replace("-", " ").split()),
        "title": name,
        "status": "active",
        "experimental": True,
        "date": "2026-12-18",
        "publisher": "Even Healthcare",
        "description": f"Lemma v0.3.0 {category} value set. {note}",
        "compose": {"include": [{"system": SYS[s], "concept": cs} for s, cs in inc.items()]},
    }

manifest = []
def write(slug, name, members, category, source, used_by, note=""):
    r = vs_resource(slug, name, members, category, note)
    fn = os.path.join(OUT, slug + ".json")
    with open(fn, "w") as f:
        json.dump(r, f, indent=2, ensure_ascii=False)
    counts = {}
    for s, c, d in members:
        counts[s] = counts.get(s, 0) + 1
    manifest.append({"slug": slug, "url": BASE + slug, "title": name, "category": category,
                     "code_count": len(members), "by_system": counts, "source": source,
                     "used_by": used_by, "file": f"valuesets/{slug}.json"})

def main():
    kg_units = int(db.rows("select count(*) c from kg.units")[0]["c"])
    for slug, (name, pre, exc, drop, extra, used, *rest) in MEDS.items():
        mem = hf_bb() if slug == "hf-beta-blocker" else med_members(pre, exc, drop, extra, *(rest[:1]))
        note = "ATC " + ", ".join(pre) + (" excluding " + ", ".join(exc) if exc else "") + \
               "; RxNorm 12_26 ingredient-level (IN/PIN) codes via rxnorm_xref."
        if drop:
            note += " Dropped: " + ", ".join(drop) + " (withdrawn)."
        if slug == "hf-beta-blocker":
            note = "RxNorm ingredients named by EVEN:1552:protocol_lines[61] plus metoprolol; confirm with clinical lead."
        mem = with_extra_codes(slug, mem)
        write(slug, name, mem, "medicine", "KG+terminology.db", used, note)

    for slug, (name, icd, roots, used) in DX.items():
        mem = icd_prefix(icd)
        if slug == "pregnancy":
            mem += icd_range_letters("O", "O00", "O9A")
        if roots:
            mem += snomed_descendants(roots)
        kgn = kg_snomed_count(mem)
        note = ("ICD-10-CM codes for " + ", ".join(icd) + (" plus O00-O9A" if slug == "pregnancy" else "") +
                ("; SNOMED CT root(s) " + ", ".join(roots) + " with all active descendants from terminology.db" if roots else "") +
                f". SNOMED members also present in kg.concepts: {kgn}.")
        write(slug, name, mem, "diagnosis", "KG+terminology.db", used, note)

    for slug, (name, codes, used) in LABS.items():
        mem = loinc(codes)
        inkg = [c for c in codes if kg_has("LOINC", c)]
        note = f"LOINC 2.83 from terminology.db. Codes cited by a KG guideline: {', '.join(inkg) if inkg else 'none'}."
        write(slug, name, mem, "lab", "KG+terminology.db", used, note)

    # India-common SNOMED-only ingredients
    india = []
    for n in ["cilnidipine", "benidipine", "teneligliptin", "saroglitazar", "evogliptin"]:
        sn = t.execute("select distinct c.code, c.pt from terms tm join concepts c on c.cid=tm.cid "
                       "where tm.norm=? and c.system='SNOMED'", (n,)).fetchall()
        rx = t.execute("select distinct c.code from terms tm join concepts c on c.cid=tm.cid "
                       "where tm.norm=? and c.system='RXNORM'", (n,)).fetchall()
        for code, pt in sn:
            india.append({"name": n, "snomed": code, "display": pt, "in_rxnorm_12_26": bool(rx),
                          "target_valuesets": {"cilnidipine": ["ccb", "antihypertensive"], "benidipine": ["ccb", "antihypertensive"],
                                               "teneligliptin": ["diabetes-medicine"], "saroglitazar": ["lipid-lowering"],
                                               "evogliptin": ["diabetes-medicine"]}[n]})
    with open(os.path.join(OUT, "india_snomed_additions.json"), "w") as f:
        json.dump({"description": "India-market ingredients that have no RxNorm 12_26 concept (or were named in the v0.2.0 rulebook as formulary additions). "
                                   "Map Even brand names to these SNOMED substance codes in the brand-to-generic bridge, then add them to the listed value sets.",
                   "system": SYS["SNOMED"], "items": india}, f, indent=2)

    todo = [
        {"slug": "schedule-h1-x", "rules": "1i", "owner": "pharmacy", "why": "Indian Schedule H1/X list; not an ATC class. Also feeds MaxDays() and IndicationOK()."},
        {"slug": "qt-drugs", "rules": "1a", "owner": "even-ddi", "why": "Owned by even-ddi."},
        {"slug": "qt-risk", "rules": "1a", "owner": "clinical lead", "why": "L9 conditions; members not in the KG."},
        {"slug": "unsafe-ckd", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L1; even-ddi owns it."},
        {"slug": "unsafe-liver", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L2; even-ddi owns it."},
        {"slug": "unsafe-under-8", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L3; even-ddi owns it."},
        {"slug": "unsafe-under-12", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L3; even-ddi owns it."},
        {"slug": "unsafe-under-16", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L3; even-ddi owns it."},
        {"slug": "avoid-under-18", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L3; even-ddi owns it."},
        {"slug": "unsafe-breastfeeding", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L4; even-ddi owns it."},
        {"slug": "unsafe-pregnancy", "rules": "1b", "owner": "even-ddi / pharmacy", "why": "L5; even-ddi owns it."},
        {"slug": "penicillin-allergy", "rules": "1b", "owner": "pharmacy", "why": "AllergyIntolerance coding depends on the Pulse allergy list."},
        {"slug": "centor-score", "rules": "1j", "owner": "Pulse", "why": "Score observation code depends on Pulse."},
        {"slug": "feverpain-score", "rules": "1j", "owner": "Pulse", "why": "Score observation code depends on Pulse."},
        {"slug": "bacterial-focus", "rules": "1j", "owner": "clinical lead", "why": "Diagnosis list not defined in the KG."},
        {"slug": "fh-diabetes", "rules": "3g", "owner": "Pulse", "why": "Family history coding depends on Pulse."},
        {"slug": "fh-early-cvd", "rules": "3g", "owner": "Pulse", "why": "Family history coding depends on Pulse."},
        {"slug": "physically-inactive", "rules": "3g", "owner": "Pulse", "why": "Lifestyle field coding depends on Pulse."},
        {"slug": "no-change-reason", "rules": "3c", "owner": "Pulse / clinical lead", "why": "Needs a coded reason field in Pulse."},
        {"slug": "nephrology", "rules": "5f", "owner": "Pulse", "why": "Encounter service type / referral code."},
        {"slug": "internal-medicine", "rules": "3d", "owner": "Pulse", "why": "Encounter service type / referral code."},
        {"slug": "emergency-referral", "rules": "5a", "owner": "Pulse", "why": "Referral code."},
        {"slug": "anaemia-workup", "rules": "5e", "owner": "clinical lead", "why": "Order codes for the anaemia workup."},
        {"slug": "surgery", "rules": "2a 2b", "owner": "Pulse", "why": "Procedure codes from the Pulse surgery flow."},
        {"slug": "diabetes-class", "rules": "3h", "owner": "engineering", "why": "One code per class, produced by the adapter from ATC A10 subclasses."},
        {"slug": "preventive-screening", "rules": "6a", "owner": "clinical lead", "why": "L14 pending; Even preventive protocol not loaded."},
        {"slug": "preventive-vaccine", "rules": "6b", "owner": "clinical lead", "why": "L15 pending; Even preventive protocol not loaded."},
        {"slug": "rule-owned-labs", "rules": "5h", "owner": "engineering", "why": "Union of glucose, haemoglobin, eGFR, triglycerides, LDL, total cholesterol; build from those exports."},
        # v0.3.0 additions
        {"slug": "cardiology", "rules": "C8 C11 C14 gating", "owner": "Pulse", "why": "Encounter service type / referral code."},
        {"slug": "endocrinology", "rules": "C9 C12 C13 gating", "owner": "Pulse", "why": "Encounter service type / referral code."},
        {"slug": "gastroenterology", "rules": "C15", "owner": "Pulse", "why": "Referral code."},
        {"slug": "upper-gi-endoscopy", "rules": "C15", "owner": "Pulse", "why": "Procedure / referral code."},
        {"slug": "kidney-ultrasound", "rules": "C16", "owner": "Pulse", "why": "Order code."},
        {"slug": "cha2ds2-vasc", "rules": "C8", "owner": "Pulse", "why": "Score observation code; if absent, C8 falls back to age and coded risk factors."},
        {"slug": "lvef", "rules": "C11", "owner": "Pulse", "why": "Echo ejection-fraction observation code."},
        {"slug": "acei-cough", "rules": "suppression", "owner": "clinical lead", "why": "ACE inhibitor cough is recorded as free text or an intolerance; coding depends on Pulse."},
        {"slug": "acute-visit", "rules": "ranker gating", "owner": "Pulse", "why": "Encounter type / reason codes for acute, ENT, dermatology and wound-check visits."},
    ]
    for x in todo:
        x["url"] = BASE + x["slug"]
    with open(os.path.join(OUT, "pharmacy_and_pulse_todo.json"), "w") as f:
        json.dump({"version": "0.3.0", "items": todo}, f, indent=2)

    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump({"version": "0.3.0", "generated": "2026-12-18", "kg_units": kg_units,
                   "valuesets": manifest,
                   "india_snomed_additions": "valuesets/india_snomed_additions.json",
                   "todo": "valuesets/pharmacy_and_pulse_todo.json"}, f, indent=2)
    with open(os.path.join(OUT, "valuesets_summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["slug", "url", "category", "code_count", "by_system", "source", "used_by"])
        for m in manifest:
            w.writerow([m["slug"], m["url"], m["category"], m["code_count"],
                        ";".join(f"{k}:{v}" for k, v in m["by_system"].items()), m["source"], m["used_by"]])
        for x in todo:
            w.writerow([x["slug"], x["url"], "todo", 0, "", "pharmacy_or_pulse_todo", x["rules"]])
    for m in manifest:
        print(f"{m['category']:9s} {m['slug']:24s} {m['code_count']:5d} {m['by_system']}")
    print("exported", len(manifest), "value sets; todo", len(todo), "; india additions", len(india))

if __name__ == "__main__":
    main()
