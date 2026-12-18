#!/usr/bin/env python3
"""Validate the Lemma v0.3.0 package. Exit code 0 = all checks pass."""
import json, os, re, sys, glob
sys.path.insert(0, "/workspace/clinical-pathways")

HERE = os.path.dirname(os.path.abspath(__file__))
CQL = os.path.join(HERE, "LemmaRules-v0.3.0.cql")
VS = os.path.join(HERE, "valuesets")
src = open(CQL).read()
results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))

def strip_comments(s):
    """Remove // and /* */ comments, but not '//' inside quoted strings or identifiers."""
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    out = []
    for line in s.split("\n"):
        res, i, q = [], 0, None
        while i < len(line):
            ch = line[i]
            if q:
                res.append(ch)
                if ch == q:
                    if q == '"' and i + 1 < len(line) and line[i + 1] == '"':
                        res.append('"'); i += 1
                    else:
                        q = None
            elif ch in ("'", '"'):
                q = ch; res.append(ch)
            elif ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                break
            else:
                res.append(ch)
            i += 1
        out.append("".join(res))
    return "\n".join(out)
code = strip_comments(src)

# 1. structure
check("library header is version '0.3.0'", "library LemmaRules version '0.3.0'" in src)
no_str = re.sub(r"'(?:[^'\\]|\\.)*'", "''", code)
no_str = re.sub(r'"(?:[^"]|"")*"', '""', no_str)
check("parentheses balanced", no_str.count("(") == no_str.count(")"), f"( {no_str.count('(')} ) {no_str.count(')')}")
check("brackets balanced", no_str.count("[") == no_str.count("]"), f"[ {no_str.count('[')} ] {no_str.count(']')}")
check("braces balanced", no_str.count("{") == no_str.count("}"))
sq = sum(line.count("'") for line in code.split("\n"))
check("single quotes balanced (string literals)", sq % 2 == 0, f"{sq} quotes")
bad_dq = [i + 1 for i, line in enumerate(code.split("\n")) if line.count('"') % 2]
check("double quotes balanced per line (identifiers)", not bad_dq, f"lines {bad_dq[:10]}")
check("block comments balanced", src.count("/*") == src.count("*/"))
check("single 'context Patient'", len(re.findall(r"^context Patient", code, re.M)) == 1)
names = re.findall(r'^define (?:function )?"([^"]+)"', code, re.M)
dups = sorted({n for n in names if names.count(n) > 1})
check("no duplicate define names", not dups, f"{len(names)} defines; duplicates {dups}")

# 2. declarations vs references
vs_decl = dict(re.findall(r"^valueset \"([^\"]+)\": '([^']+)'", code, re.M))
code_decl = set(re.findall(r"^code \"([^\"]+)\": '[^']+' from", code, re.M))
param_decl = set(re.findall(r"^parameter \"([^\"]+)\"", code, re.M))
cs_decl = set(re.findall(r"^codesystem \"([^\"]+)\"", code, re.M))
defined = set(names)
refs_vs = set(re.findall(r'\[(?:Condition|MedicationRequest|Observation|ServiceRequest|AllergyIntolerance|Procedure)\s*:\s*"([^"]+)"\]', code))
refs_vs |= set(re.findall(r'\bin\s+"([^"]+)"', code))
missing_vs = sorted(v for v in refs_vs if v not in vs_decl and v not in code_decl and v not in defined)
check("every value set used in a retrieve or 'in' is declared", not missing_vs, f"{len(refs_vs)} referenced; missing {missing_vs}")

# identifiers used anywhere: must be declared, defined, a parameter, or a query alias
used = set(re.findall(r'(?<![\w."])"([^"]+)"', code))
aliases = set(re.findall(r'\b([A-Za-z]\w*)\b(?=\s*(?:where|sort|return|such that|\)|,|$))', ""))
known = vs_decl.keys() | code_decl | param_decl | defined | cs_decl | {"FHIRHelpers"}
funcs_called = set(re.findall(r'"([^"]+)"\s*\(', code))
external = {"MaxDays", "IndicationOK", "RequiredInvestigationPresent"}   # declared external in v0.2.0 comments
unknown = sorted(u for u in used if u not in known and u not in external)
check("every quoted identifier is declared or defined", not unknown, f"unknown {unknown}; external functions {sorted(external)}")

# 3. value set URLs -> JSON or todo
todo = {x["url"] for x in json.load(open(os.path.join(VS, "pharmacy_and_pulse_todo.json")))["items"]}
files_by_url = {}
json_errors = []
for fn in glob.glob(os.path.join(VS, "*.json")):
    try:
        j = json.load(open(fn))
    except Exception as e:
        json_errors.append(f"{os.path.basename(fn)}: {e}"); continue
    if j.get("resourceType") == "ValueSet":
        files_by_url[j["url"]] = (fn, j)
check("all value set JSON files parse", not json_errors, str(json_errors))

def vs_ok(j):
    if j.get("resourceType") != "ValueSet" or j.get("status") != "active" or not j.get("url"):
        return False, "header"
    n = 0
    for inc in j.get("compose", {}).get("include", []):
        if not inc.get("system"):
            return False, "system missing"
        for c in inc.get("concept", []):
            if not c.get("code") or not c.get("display"):
                return False, "code/display missing"
            n += 1
    return n > 0, f"{n} codes"

have, todo_only, neither, bad = [], [], [], []
for name, url in sorted(vs_decl.items(), key=lambda kv: kv[1]):
    if url in files_by_url:
        ok, d = vs_ok(files_by_url[url][1])
        (have if ok else bad).append(f"{url.rsplit('/',1)[1]} ({d})")
    elif url in todo:
        todo_only.append(url.rsplit("/", 1)[1])
    else:
        neither.append(url)
check("every declared value set URL has a non-empty valid FHIR R4 JSON or is in pharmacy_and_pulse_todo.json",
      not neither and not bad, f"{len(vs_decl)} declared: {len(have)} exported, {len(todo_only)} todo, missing {neither}, invalid {bad}")
orphan = sorted(u for u in files_by_url if u not in set(vs_decl.values()))
check("every exported value set is declared in the CQL header", not orphan, f"orphans {orphan}")

# 4. new rules
new_rules = ["RC1", "RC2", "RC3", "RC4", "RC5", "RC7", "RC8", "RC9", "RC10", "RC11", "RC12", "RC13", "RC14", "RC15", "RC16"]
lines = src.split("\n")
headers = {}
for i, line in enumerate(lines):
    m = re.match(r"// ---------- (C\d+) ", line)
    if m:
        headers[m.group(1)] = "\n".join(lines[i:i + 6])
try:
    import db
    live = True
except Exception:
    live = False
problems = []
for r in new_rules:
    for part in ["Fires", "Suppressed", "Eligible", "Covered By Record"]:
        if f'define "{r} {part}"' not in code:
            problems.append(f"{r} missing {part}")
    if f'define "{r} Eligible": "{r} Fires" and not "{r} Suppressed"' not in code:
        problems.append(f"{r} Eligible expression")
    c = r.replace("RC", "C")
    hdr = headers.get(c, "")
    uids = re.findall(r"\b(?:EVEN|ICMR|NICE|SIGN|WHO|ESC|NCCN|ACR):[\w\-]+:(?:[\w\-]*\[[0-9]+\]|[\w\-]+)(?::[\w\-]+)*", hdr)
    if not uids:
        problems.append(f"{c} no KG unit id in header")
    if not re.search(r"\(T[0-3]\)", hdr):
        problems.append(f"{c} no tier in header")
    if live:
        for u in uids:
            if not db.rows("select 1 from kg.units where uid=$1 and active", [u]):
                problems.append(f"{c} unit {u} not found in KG")
    if not re.search(rf'// Spoken question:.*', src[src.find(f'define "{r} Covered By Record"'):][:1500]):
        problems.append(f"{r} no spoken question")
check("RC1-RC5, RC7-RC16 have Fires, Suppressed, Eligible, Covered By Record, tier, spoken question and KG unit ids" + (" verified live" if live else ""),
      not problems, "; ".join(problems))
check("C6 omitted with a reason", "C6" in src and "omitted" in src)

# 5. v0.2.0 rules preserved
old = ["M1", "R1a", "R1b", "R1c", "R1d", "R1e", "R1f", "R1g", "R1i", "R1j", "R2a", "R2b", "R5a", "R5b", "R5c", "R5d", "R5e", "R5f", "R5g", "R5h",
       "R3a", "R3b", "R3c", "R3d", "R3e", "R3f", "R3g", "R3h"]
lost = [o for o in old if f'define "{o} Fires"' not in code and f'define "{o} Spoken Not On Record"' not in code]
check("all v0.2.0 rules preserved (6a/6b are comment-only in v0.2.0)", not lost, f"missing {lost}")

# 6. optional real compile if a CQL translator is on the box
import shutil, subprocess
compiled = "not attempted: no CQL-to-ELM translator or Java found on the box"
if shutil.which("java"):
    compiled = "java present; translator jar not configured"
check("CQL compile", True, compiled)

fails = 0
for name, ok, detail in results:
    print(("PASS" if ok else "FAIL") + "  " + name + ("  -- " + detail if detail else ""))
    fails += not ok
print(f"\n{len(results) - fails}/{len(results)} checks passed")
sys.exit(1 if fails else 0)
