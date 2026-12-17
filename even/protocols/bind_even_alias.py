# Second pass after bind_even_lexicon.py: curated Even abbreviations (HbA1c, DM, HTN, CKD, ACEi, ARB, NSAID, statin, eGFR, UACR, TG, LDL, URTI, antibiotics, OHA).
# Only fills spans the lexicon pass left empty. Extractor even-alias-v1, status accepted. Set RUN to the lexicon run id.
# Usage: DATABASE_URL=... python3 -I even/protocols/bind_even_alias.py
import json,re,os,urllib.request,collections
DB=os.environ['DATABASE_URL']; HOST=DB.split('@')[1].split('/')[0]
def q(sql,p=None):
    req=urllib.request.Request("https://%s/sql"%HOST,data=json.dumps({"query":sql,"params":p or []}).encode(),method="POST",headers={"Neon-Connection-String":DB,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=300) as r: return json.loads(r.read()).get('rows',[])
    except urllib.error.HTTPError as e: raise RuntimeError(e.read().decode()[:800])
RUN=int(os.environ.get('RUN','9'))
A=[(r'\bt2\s?dm\b|\btype\s?(2|ii)\s?dm\b','SNOMED','44054006','condition'),(r'\bdm\b','SNOMED','73211009','condition'),
   (r'\bhb\s?a1c\b|\bglyc(at|osyl)ated ha?emoglobin\b','LOINC','4548-4','measurement'),(r'\bhtn\b|\bht\b','SNOMED','38341003','condition'),
   (r'\bckd\b','SNOMED','709044004','condition'),(r'\bace\s?-?\s?inhibitors?\b|\bacei\b|\bacei/arb\b','ATC','C09AA','drug'),
   (r'\barbs?\b|\bangiotensin(-2| ii| 2)? receptor blockers?\b','ATC','C09CA','drug'),(r'\bnsaids?\b','ATC','M01A','drug'),
   (r'\bstatins?\b','ATC','C10AA','drug'),(r'\begfr\b','LOINC','33914-3','measurement'),
   (r'\buacr\b|\bmicroalbumin(uria)?\b|\balbumin(-| to | )creatinine ratio\b|\bacr\b','LOINC','9318-7','measurement'),
   (r'\btg\b','LOINC','2571-8','measurement'),(r'\bldl(-c)?\b','SNOMED','102739008','measurement'),(r'\btotal cholesterol\b','LOINC','2093-3','measurement'),
   (r'\burti\b','SNOMED','54150009','condition'),(r'\bbenzodiazepines?\b','ATC','N05BA','drug'),(r'\bantibiotics?\b','ATC','J01','drug'),
   (r'\bohas?\b|\boral hypoglycae?mic','ATC','A10','drug')]
cid={(r['system'],r['code']):int(r['concept_id']) for r in q("select concept_id, system, code from kg.concepts where (system||':'||code) = any($1::text[])",[[a[1]+':'+a[2] for a in A]])}
units=q("select unit_id, uid, text from kg.units where unit_type='even_criterion' and pathway_id between 1550 and 1591")
spans=collections.defaultdict(list)
for r in q("select m.unit_id, m.span_start s, m.span_end e from kg.mentions m where m.run_id=$1",[RUN]): spans[int(r['unit_id'])].append((r['s'],r['e']))
recs=[]
for u in units:
    t=re.sub(r'^text: ','',u['text']); t=re.sub(r'; section: .*$','',t); uid=int(u['unit_id'])
    for rx,sy,co,mt in A:
        for m in re.finditer(rx,t,re.I):
            s,e=m.start(),m.end()
            if any(not(e<=a or s>=b) for a,b in spans[uid]): continue
            spans[uid].append((s,e))
            recs.append({'key':'even-alias1:%s:%d'%(u['uid'],s),'unit':uid,'text':t[s:e],'q':m.group(0).lower(),'s':s,'e':e,'mt':mt,'cid':cid[(sy,co)]})
print('alias mentions',len(recs),collections.Counter(r['q'] for r in recs).most_common(25))
for i in range(0,len(recs),1000):
    q("""with r as (select * from jsonb_to_recordset($1::jsonb) r(key text, unit bigint, text text, q text, s int, e int, mt text, cid bigint)),
      m as (insert into kg.mentions(run_id,unit_id,origin,mention_text,query_text,span_start,span_end,mention_type,role,assertion,extractor,confidence,mention_key)
            select $2, unit, 'text', text, q, s, e, mt, 'subject', 'present', 'even-alias-v1', 1, key from r on conflict (mention_key) do nothing returning mention_id, mention_key)
      insert into kg.mention_concepts(mention_id,concept_id,rank,match_method,match_score,status,is_primary)
      select m.mention_id, r.cid, 1, 'alias:even_curated', 1, 'accepted', true from m join r on r.key=m.mention_key on conflict do nothing""",[json.dumps(recs[i:i+1000]),RUN])
q("update kg.binding_runs set notes=notes||'; plus even-alias-v1 curated abbreviations (HbA1c, DM, HTN, CKD, ACEi, ARB, NSAID, statin, eGFR, UACR, TG, LDL, URTI, antibiotics, OHA)' where run_id=$1",[RUN])
print(q("""select m.extractor, mc.status, count(*) from kg.mentions m join kg.mention_concepts mc using(mention_id) where m.run_id=$1 group by 1,2""",[RUN]))
