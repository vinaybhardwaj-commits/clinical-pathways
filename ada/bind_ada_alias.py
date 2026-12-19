# Second pass after bind_ada_lexicon.py: curated ADA abbreviations and class names (A1C, SGLT2i, GLP-1 RA, DPP-4i, SU, TZD, DKA, CKD, HF, MASLD, eGFR, UACR, T1D, T2D ...).
# Only fills spans the lexicon pass left empty. Extractor ada-alias-v1, status accepted. Adapted from even/protocols/bind_even_alias.py.
# Idempotent: mentions are keyed. Usage: DATABASE_URL=... python3 -I ada/bind_ada_alias.py   (without DATABASE_URL, ~/scratch/lemma-kg/cp.uri is read)
import json,re,os,urllib.request,collections
DB=os.environ.get('DATABASE_URL') or open(os.path.expanduser('~/scratch/lemma-kg/cp.uri')).read().strip(); HOST=DB.split('@')[1].split('/')[0]
def q(sql,p=None):
    req=urllib.request.Request("https://%s/sql"%HOST,data=json.dumps({"query":sql,"params":p or []}).encode(),method="POST",headers={"Neon-Connection-String":DB,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=300) as r: return json.loads(r.read()).get('rows',[])
    except urllib.error.HTTPError as e: raise RuntimeError(e.read().decode()[:800])
TAG='ada-lexicon-v1-19dec'
RUN=int(q("select run_id from kg.binding_runs where params->>'tag'=$1",[TAG])[0]['run_id'])
A=[(r'\bt2\s?d(m)?\b|\btype\s?(2|ii)\s?diabetes\b','SNOMED','44054006','condition'),(r'\bt1\s?d(m)?\b|\btype\s?(1|i)\s?diabetes\b','SNOMED','46635009','condition'),
   (r'\bhb\s?a1c\b|\ba1c\b|\bglyc(at|osyl)ated ha?emoglobin\b','LOINC','4548-4','measurement'),
   (r'\bsglt2\s?i\b|\bsglt2 inhibitors?\b|\bsglt inhibit(ors?|ion)\b','ATC','A10BK','drug'),
   (r'\bglp-?1\s?ras?\b|\bglp-?1 receptor agonists?\b','ATC','A10BJ','drug'),
   (r'\bdpp-?4\s?i\b|\bdpp-?4 inhibitors?\b|\bdipeptidyl peptidase[- ]4 inhibitors?\b','ATC','A10BH','drug'),
   (r'\bsulfonylureas?\b','ATC','A10BB','drug'),(r'\bthiazolidinediones?\b','ATC','A10BG','drug'),
   (r'\bgip/glp-?1\s?ras?\b|\bdual gip/glp-?1\b','ATC','A10BX16','drug'),
   (r'\bdka\b|\bdiabetic ketoacidosis\b','SNOMED','420422005','condition'),(r'\bckd\b|\bchronic kidney disease\b','SNOMED','709044004','condition'),
   (r'\bhfpef\b|\bhfref\b|\bheart failure\b|\bhf\b','SNOMED','84114007','condition'),(r'\bmasld\b|\bsteatotic liver disease\b','SNOMED','197321007','condition'),
   (r'\begfr\b','LOINC','33914-3','measurement'),(r'\buacr\b|\balbumin-to-creatinine ratio\b','LOINC','9318-7','measurement'),
   (r'\bhypoglyc(a)?emia\b','SNOMED','302866003','condition'),(r'\bobesity\b','SNOMED','414916001','condition'),
   (r'\bstatins?\b','ATC','C10AA','drug'),(r'\bace\s?inhibitors?\b|\bacei\b','ATC','C09AA','drug'),(r'\barbs?\b|\bangiotensin receptor blockers?\b','ATC','C09CA','drug')]
cid={(r['system'],r['code']):int(r['concept_id']) for r in q("select concept_id, system, code from kg.concepts where (system||':'||code) = any($1::text[])",[[a[1]+':'+a[2] for a in A]])}
miss=[a[1]+':'+a[2] for a in A if (a[1],a[2]) not in cid]
assert not miss, miss
units=q("select unit_id, uid, text from kg.units u where u.source_id=(select id from sources where name='ADA Standards of Care in Diabetes') and u.unit_type in ('recommendation','section') and u.node_class='clinical' order by unit_id")
spans=collections.defaultdict(list)
for r in q("select m.unit_id, m.span_start s, m.span_end e from kg.mentions m where m.run_id=$1",[RUN]): spans[int(r['unit_id'])].append((r['s'],r['e']))
recs=[]
for u in units:
    t=u['text']; uid=int(u['unit_id'])
    for rx,sy,co,mt in A:
        for m in re.finditer(rx,t,re.I):
            s,e=m.start(),m.end()
            if any(not(e<=a or s>=b) for a,b in spans[uid]): continue
            spans[uid].append((s,e))
            recs.append({'key':'ada-alias1:%s:%d'%(u['uid'],s),'unit':uid,'text':t[s:e],'q':m.group(0).lower(),'s':s,'e':e,'mt':mt,'cid':cid[(sy,co)]})
print('alias mentions',len(recs),collections.Counter(r['q'] for r in recs).most_common(25))
for i in range(0,len(recs),1000):
    q("""with r as (select * from jsonb_to_recordset($1::jsonb) r(key text, unit bigint, text text, q text, s int, e int, mt text, cid bigint)),
      m as (insert into kg.mentions(run_id,unit_id,origin,mention_text,query_text,span_start,span_end,mention_type,role,assertion,extractor,confidence,mention_key)
            select $2, unit, 'text', text, q, s, e, mt, 'subject', 'present', 'ada-alias-v1', 1, key from r on conflict (mention_key) do nothing returning mention_id, mention_key)
      insert into kg.mention_concepts(mention_id,concept_id,rank,match_method,match_score,status,is_primary)
      select m.mention_id, r.cid, 1, 'alias:ada_curated', 1, 'accepted', true from m join r on r.key=m.mention_key on conflict do nothing""",[json.dumps(recs[i:i+1000]),RUN])
q("""update kg.binding_runs set notes=notes||'; plus ada-alias-v1 curated abbreviations (A1C, SGLT2i, GLP-1 RA, DPP-4i, sulfonylurea, TZD, DKA, CKD, HF, MASLD, eGFR, UACR, T1D, T2D, hypoglycemia, obesity, statin, ACEi, ARB)'
     where run_id=$1 and notes not like '%ada-alias-v1%'""",[RUN])
print(q("""select m.extractor, mc.status, count(*) from kg.mentions m join kg.mention_concepts mc using(mention_id) where m.run_id=$1 group by 1,2 order by 1,2""",[RUN]))
