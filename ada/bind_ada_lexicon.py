# Tag ADA Standards of Care (Section 9) lines with medical codes: longest word-bounded exact match of kg.concept_synonyms (no LLM). Adapted from even/protocols/bind_even_lexicon.py.
# One candidate concept = accepted, several = needs_review. Writes kg.mentions (extractor ada-lexicon-v1) and kg.mention_concepts. Idempotent: reuses its binding run, mentions are keyed.
# Usage: DATABASE_URL=... python3 -I ada/bind_ada_lexicon.py [--dry]   (without DATABASE_URL, ~/scratch/lemma-kg/cp.uri is read)
import json, re, os, urllib.request, http.client, collections, sys
DB=os.environ.get('DATABASE_URL') or open(os.path.expanduser('~/scratch/lemma-kg/cp.uri')).read().strip(); HOST=DB.split('@')[1].split('/')[0]
def q(sql,p=None):
    req=urllib.request.Request("https://%s/sql"%HOST,data=json.dumps({"query":sql,"params":p or []}).encode(),method="POST",headers={"Neon-Connection-String":DB,"Content-Type":"application/json"})
    for attempt in range(3):          # the large synonym read sometimes ends early on the Neon HTTP endpoint
        try:
            with urllib.request.urlopen(req,timeout=300) as r: return json.loads(r.read()).get('rows',[])
        except urllib.error.HTTPError as e: raise RuntimeError(e.read().decode()[:800])
        except http.client.IncompleteRead:
            if attempt==2: raise
DRY='--dry' in sys.argv
KINDS=('preferred','synonym','short','display','consumer','preferred_gb','brand','prescribable_name')
BADTAG={'qualifier value','occupation','physical object','environment','person','social concept','record artifact','staging scale','namespace concept','linkage concept','attribute','core metadata concept','foundation metadata concept','geographic location','event','special concept','inactive concept','physical force'}
STOP=set('test tests level levels daily history patient patients treatment management therapy check review normal high low start stop dose doses other more less plus use used case cases type form may care oral every week weeks month months year years day days time times rate risk result results total control target targets referral refer consult follow screening diagnosis disease diseases complication complications medication medications medicine medicines disorder disorders person food acid spray serum blood syndrome symptom symptoms sign signs finding findings condition conditions tablet tablets injection drug drugs adult adults child children male female women men nasal follow up general elevation activities activity support related colour color suspicion metabolism consultation present increase decrease change changes pulse'.split()) | {'follow up','uncertain diagnosis'}
syn=[]
mx=int(q("select max(concept_id) m from kg.concepts")[0]['m'])
for lo in range(0,mx+1,6000):      # read in slices: one 7.6 MB response sometimes ends early on the Neon HTTP endpoint
    syn+=q("""select s.synonym, s.kind, c.concept_id, c.system, c.code, coalesce(c.semantic_tag, c.concept_kind, c.system) tag, c.concept_kind
         from kg.concept_synonyms s join kg.concepts c on c.concept_id=s.concept_id
         where c.active and s.kind = any($1::text[]) and coalesce(c.concept_kind,'') <> 'hierarchy_ancestor' and c.concept_id >= $2 and c.concept_id < $3
         order by s.concept_id""",[list(KINDS),lo,lo+6000])
def norm(s): return ' '.join(re.findall(r'[a-z0-9]+(?:\.[0-9]+)?',s.lower()))
PRI={'disorder':1,'finding':2,'ingredient':1,'substance':4,'procedure':3,'observable entity':3,'regime/therapy':4,'body structure':5,'morphologic abnormality':5,'organism':4}
lex=collections.defaultdict(dict); abbr=collections.defaultdict(dict)
for r in syn:
    if r['tag'] in BADTAG: continue
    s=r['synonym'].strip(); n=norm(s)
    if not n or n in STOP: continue
    toks=n.split()
    if len(n)<4:
        if re.fullmatch(r'[A-Z][A-Za-z0-9]{1,3}',s) and s.upper()==s: abbr[s][int(r['concept_id'])]=r
        continue
    if len(toks)>8: continue
    lex[n][int(r['concept_id'])]=r
print('lexicon terms',len(lex),'abbreviations',len(abbr))
units=q("""select unit_id, uid, text from kg.units u where u.source_id=(select id from sources where name='ADA Standards of Care in Diabetes') and u.unit_type in ('recommendation','section') and u.node_class='clinical' order by unit_id""")
def pick(cands):
    def key(r): return (PRI.get(r['tag'],6) if r['system'] in ('SNOMED','RXNORM') else (3 if r['system']=='LOINC' else 7), r['system']!='SNOMED')
    best=sorted(cands.values(),key=key)
    return best[0], len({(c['system'],c['code']) for c in cands.values()})==1 or len(cands)==1
MT={'disorder':'condition','finding':'condition','ingredient':'drug','substance':'drug','medicinal product':'drug','procedure':'action','regime/therapy':'action','observable entity':'measurement','body structure':'anatomy','organism':'condition'}
# spans already tagged by any extractor (this pass on an earlier run, the alias pass, the RxNorm drug pass) are never tagged again
taken=collections.defaultdict(list)
for r in q("select m.unit_id, m.span_start s, m.span_end e from kg.mentions m join kg.units u using(unit_id) where u.source_id=(select id from sources where name='ADA Standards of Care in Diabetes') and m.span_start is not null"):
    taken[int(r['unit_id'])].append((r['s'],r['e']))
recs=[]
for u in units:
    text=u['text']
    words=[(m.group(0).lower(),m.start(),m.end()) for m in re.finditer(r'[A-Za-z0-9]+(?:\.[0-9]+)?',text)]
    i=0
    while i<len(words):
        hit=None
        for L in range(min(8,len(words)-i),0,-1):
            n=' '.join(w for w,_,_ in words[i:i+L])
            if n in lex: hit=(L,lex[n]); break
        if not hit:
            w=text[words[i][1]:words[i][2]]
            if w in abbr: hit=(1,abbr[w])
        if hit:
            L,c=hit; best,unique=pick(c); s,e=words[i][1],words[i+L-1][2]
            if any(not(e<=x or s>=y) for x,y in taken[int(u['unit_id'])]): i+=L; continue
            pre=text[max(0,s-25):s].lower()
            asr='negated' if re.search(r'\b(no|not|without|absence of|r/o|rule out|ruling out)\b[^.;|]{0,20}$',pre) else 'present'
            recs.append({'key':'ada-lex1:%s:%d'%(u['uid'],s),'unit':int(u['unit_id']),'text':text[s:e],'q':' '.join(w for w,_,_ in words[i:i+L]),'s':s,'e':e,
                         'mt':MT.get(best['tag'],'other'),'asr':asr,'cid':int(best['concept_id']),'status':'accepted' if unique else 'needs_review','n':len(c)})
            i+=L
        else: i+=1
st=collections.Counter(r['status'] for r in recs)
print('units',len(units),'mentions',len(recs),dict(st),'units with a mention',len({r['unit'] for r in recs}))
print('top terms',collections.Counter(r['q'] for r in recs).most_common(40))
if DRY: sys.exit()
TAG='ada-lexicon-v1-19dec'
run=q("select run_id from kg.binding_runs where params->>'tag'=$1",[TAG])
if not run:
    run=q("""insert into kg.binding_runs(mention_model,linker,terminology,params,cost_usd,notes) values('none (lexicon)','ada-lexicon-v1: longest exact match of graph synonyms, word-bounded; 3-letter capitalised abbreviations; one concept = accepted, several = needs_review',
 '{"source":"kg.concept_synonyms"}'::jsonb,$1::jsonb,0,'ADA Standards of Care in Diabetes 2027 Section 9 (source ADA), 19 Dec 2026') returning run_id""",[json.dumps({'tag':TAG,'script':'ada/bind_ada_lexicon.py','kinds':KINDS,'excluded_tags':sorted(BADTAG)})])
run=int(run[0]['run_id'])
for i in range(0,len(recs),1000):
    q("""with r as (select * from jsonb_to_recordset($1::jsonb) r(key text, unit bigint, text text, q text, s int, e int, mt text, asr text, cid bigint, status text, n int)),
      m as (insert into kg.mentions(run_id,unit_id,origin,mention_text,query_text,span_start,span_end,mention_type,role,assertion,extractor,confidence,mention_key)
            select $2, unit, 'text', text, q, s, e, mt, 'subject', asr, 'ada-lexicon-v1', case when status='accepted' then 1 else 0.5 end, key from r
            on conflict (mention_key) do nothing returning mention_id, mention_key)
      insert into kg.mention_concepts(mention_id,concept_id,rank,match_method,match_score,status,is_primary)
      select m.mention_id, r.cid, 1, 'exact:ada_lexicon', 1, r.status, true from m join r on r.key=m.mention_key
      on conflict do nothing""",[json.dumps(recs[i:i+1000]),run])
q("update kg.binding_runs set ended_at=now() where run_id=$1 and ended_at is null",[run])
print('run',run, q("""select mc.status, count(*) from kg.mentions m join kg.mention_concepts mc using(mention_id) where m.run_id=$1 group by 1""",[run]))
