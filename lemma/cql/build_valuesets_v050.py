#!/usr/bin/env python3
"""Build the v0.5.0 (ADA 2027 Section 9) FHIR R4 class ValueSets into valuesets/.

Run from lemma/cql:  python3 build_valuesets_v050.py
Writes new files only (and updates valuesets/manifest.json). It does not touch the v0.3.0 or v0.4.x exports.
RxNorm ingredient codes are the ones already present in diabetes-medicine.json and hypo-risk.json (read from kg.concepts on
18 Dec 2026). Codes marked INFERRED were written from memory of RxNorm 12_26 and are NOT verified against the KG: glucagon.
Indian-only DPP-4 inhibitors use the SNOMED codes already in india_snomed_additions.json.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "valuesets")
BASE = "https://even.in/fhir/ValueSet/"
RX = "http://www.nlm.nih.gov/research/umls/rxnorm"
SCT = "http://snomed.info/sct"
VERSION = "0.5.0"

SETS = {
 "sulfonylurea": ("Sulfonylureas", [(RX, [("173", "acetohexamide"), ("2068", "carbutamide"), ("2404", "chlorpropamide"),
     ("102846", "glibornuride"), ("4816", "gliclazide"), ("25789", "glimepiride"), ("4821", "glipizide"), ("25793", "gliquidone"),
     ("4815", "glyburide"), ("10633", "tolazamide"), ("10635", "tolbutamide")])],
     "Sulfonylurea ingredients (ATC A10BB) taken from hypo-risk.json. Glinides (nateglinide, repaglinide) are not in this set."),
 "glibenclamide": ("Glibenclamide (glyburide)", [(RX, [("4815", "glyburide")])],
     "Glibenclamide is glyburide, RxNorm 4815. Matching is by code; brand and spelling are the brand-to-generic bridge's job."),
 "glp1ra": ("GLP-1 RA incl. tirzepatide", [(RX, [("1534763", "albiglutide"), ("1551291", "dulaglutide"), ("60548", "exenatide"),
     ("475968", "liraglutide"), ("1440051", "lixisenatide"), ("1991302", "semaglutide"), ("2601723", "tirzepatide")])],
     "GLP-1 receptor agonists plus tirzepatide (V ruling 19 Dec 2026). Pramlintide (amylin analogue) is not included."),
 "dpp4i": ("DPP-4 inhibitors", [(RX, [("1368001", "alogliptin"), ("1100699", "linagliptin"), ("857974", "saxagliptin"),
     ("593411", "sitagliptin"), ("596554", "vildagliptin")]),
     (SCT, [("1172794002", "Teneligliptin"), ("552591000221100", "Evogliptin")])],
     "DPP-4 inhibitors. Teneligliptin and evogliptin have no RxNorm 12_26 concept; their SNOMED codes come from india_snomed_additions.json."),
 "dpp4i-hf-risk": ("Saxagliptin and alogliptin", [(RX, [("1368001", "alogliptin"), ("857974", "saxagliptin")])],
     "The two DPP-4 inhibitors with a heart-failure hospitalisation signal (ADA text S226; Table 9.2 notes potential risk with saxagliptin). D3 arm b."),
 "pioglitazone": ("Pioglitazone", [(RX, [("33738", "pioglitazone")])], "Pioglitazone ingredient."),
 "insulin": ("Insulins", [(RX, [("51428", "insulin aspart, human"), ("1670007", "insulin degludec"), ("139825", "insulin detemir"),
     ("274783", "insulin glargine"), ("400008", "insulin glulisine, human"), ("2740394", "insulin icodec"), ("86009", "insulin lispro"),
     ("253182", "insulin, regular, human"), ("221109", "insulin, regular, pork"),
     ("1605101", "insulin isophane, human")])],
     "Insulin ingredients taken from hypo-risk.json, including human isophane (NPH, RxNorm 1605101). Premixed insulins have no member here (INFERRED gap; add the KG code before shadow)."),
 "glucagon": ("Glucagon", [(RX, [("4832", "glucagon")])],
     "Glucagon ingredient, RxNorm 4832 (INFERRED: written from memory of RxNorm 12_26, not verified against the KG). Dasiglucagon is not included."),
}

def write(slug, title, includes, desc):
    vs = {
        "resourceType": "ValueSet", "url": BASE + slug, "version": VERSION,
        "name": "".join(w.capitalize() for w in slug.split("-")), "title": title, "status": "active", "experimental": True,
        "date": "2026-12-19", "publisher": "Even Healthcare",
        "description": "Lemma v0.5.0 medicine class value set (ADA 2027 Section 9). " + desc,
        "compose": {"include": [{"system": s, "concept": [{"code": c, "display": d} for c, d in cs]} for s, cs in includes]},
    }
    with open(os.path.join(OUT, slug + ".json"), "w") as f:
        json.dump(vs, f, indent=2); f.write("\n")
    print("wrote", slug, sum(len(cs) for _, cs in includes))

USED = {"sulfonylurea": "D6 D9 D8", "glibenclamide": "D4", "glp1ra": "D1 D6 D8 D12 D15", "dpp4i": "D6 D8 D12",
        "dpp4i-hf-risk": "D3b", "pioglitazone": "D3a D6 D8", "insulin": "D6 D9 D11 D15", "glucagon": "D11"}
if __name__ == "__main__":
    mp = os.path.join(OUT, "manifest.json")
    man = json.load(open(mp))
    man["version"] = VERSION
    known = {v["slug"] for v in man["valuesets"]}
    for slug, (title, inc, desc) in SETS.items():
        write(slug, title, inc, desc)
        if slug not in known:
            man["valuesets"].append({"slug": slug, "url": BASE + slug, "title": title, "category": "medicine",
                "code_count": sum(len(cs) for _, cs in inc), "by_system": {"RXNORM": sum(len(cs) for s, cs in inc if s == RX),
                **({"SNOMED": sum(len(cs) for s, cs in inc if s == SCT)} if any(s == SCT for s, _ in inc) else {})},
                "source": "v0.4.2 diabetes-medicine/hypo-risk + india_snomed_additions", "used_by": USED[slug], "file": "valuesets/%s.json" % slug})
    json.dump(man, open(mp, "w"), indent=2); open(mp, "a").write("\n")
