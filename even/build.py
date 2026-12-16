import re, json, hashlib
STD='/workspace/clinical-pathways/even/standards.md'; GOV='/workspace/clinical-pathways/even/governance.md'
R2S='projects/clinical-pathways/even/even-outcome-standards-and-admission-criteria.md'
R2G='projects/clinical-pathways/even/even-managed-care-and-clinical-governance.md'
def unesc(s): return re.sub(r'\\([-+.()&_*#><\[\]=])',r'\1',s)
S=[unesc(l) for l in open(STD).read().split('\n')]
G=[unesc(l) for l in open(GOV).read().split('\n')]
def block(L,a,b):
    t='\n'.join(l for l in L[a-1:b] if not l.startswith('[image') and not re.match(r'^\**!\[\]\[image',l))
    t=re.sub(r'chrome-extension://\S+?\[',' [',t)
    return re.sub(r'\n{3,}','\n\n',t).strip()
def clean(c): return re.sub(r'\s+',' ',re.sub(r'\*\*|\*','',re.sub(r'\[([^\]]*)\]\([^)]*\)',r'\1',c))).strip()
def tables(L,a,b):
    out=[];cur=[]
    for l in L[a-1:b]+['']:
        if l.startswith('|'): cur.append(l)
        elif cur: out.append(cur);cur=[]
    res=[]
    for t in out:
        rs=[[clean(x) for x in r.strip().strip('|').split('|')] for r in t if not re.match(r'^\|\s*:?-{3,}',r.strip())]
        if rs and all(not x for x in rs[0][1:]) and len(rs)>1: title=rs[0][0]; rs=rs[1:]
        else: title=None
        hdr=rs[0]; body=[r for r in rs[1:] if any(r)]
        res.append({'title':title,'header':hdr,'rows':[dict((hdr[i] or 'col%d'%i, r[i]) for i in range(min(len(hdr),len(r))) if r[i]) for r in body]})
    return res
def kind(t):
    h=' '.join(t['header']).lower()
    if len(t['header'])==2 and 'risk factor' not in h and 'admission' not in t['header'][0].lower() and t['title'] is None:
        t['rows'].insert(0,{'Risk Factor':t['header'][0],'Adjustment Logic':t['header'][1]}); t['header']=['Risk Factor','Adjustment Logic']; return 'risk_adjustment'
    if 'risk factor' in h: return 'risk_adjustment'
    if 'total points' in h: return 'scoring_tiers'
    if h.startswith('metric'): return 'quality_metrics'
    if 'mcid' in h: return 'outcome_mcid'
    if 'admission' in h: return 'admission_discharge_criteria'
    if h.startswith('criteria'): return 'outcome_checklist'
    if 'cut' in h or 'mandatory' in h or 'indication' in h: return 'procedure_indications'
    return 'table'
def steps(L,a,b):
    d={}
    for t in tables(L,a,b):
        if not t['rows']: continue
        k=kind(t)
        rs=t['rows']
        if k=='admission_discharge_criteria': rs=[r for r in rs if len(r)>1]
        if k=='table': k='criteria'
        if rs: d.setdefault(k,[]).extend(rs)
    return d or None
items=[]
def add(slug,title,spec,cond,dt,summ,ft,ds,r2,extra):
    items.append(dict(url='even://standards/'+slug,title=title,specialty=spec,condition=cond,document_type=dt,summary=summ,full_text=ft,diagnostic_steps=ds,r2_key=r2,extra=extra))
# governance
add('managed-care-clinical-governance-plan','Managed care and clinical governance at Even: considerations and implementation plan','Clinical governance','Managed care',
    'policy','Even strategy for managed care and clinical governance across the marketplace and planned capitation models: ecosystem-level care protocols, continuity of care, foundational gaps, and short/medium/long-term product-tech and analytics plans for patient and doctor sides.',
    block(G,1,79),None,R2G,{'source_file':'managed care and clinical governance (attachment ac4acf24)','lines':'1-79'})
add('cepi-physician-index','Comprehensive Even Physician Index (CEPI): doctor scoring framework','Clinical governance','Physician performance',
    'policy','Doctor score for employed doctors (IP 50% + OP 30% + hygiene 20%) and visiting consultants (IP 50% + revenue 30% + hygiene 20%), with criteria, data sources (Pulse, KX), current analysis and build plan.',
    block(G,81,len(G)),steps(G,81,len(G)),R2G,{'source_file':'managed care and clinical governance (attachment ac4acf24)','lines':'81-end'})
# standards framework
tiers=tables(S,300,306)[0]['rows']
add('outcome-based-incentive-framework','Outcome-based compensation and incentive framework: clinical outcome checklist','Clinical governance','Doctor outcome incentives',
    'policy','Framework that scores doctors on IPD patient feedback, clinical indication documentation, PROM improvement and risk-adjusted quality metrics (max 60 points), with payout tiers 50-60 = 100%, 40-50 = 50%, <40 = 0% and audit. The IPD feedback questionnaire is marked as needing revision.',
    block(S,1,20)+'\n\n### SCORING AND INCENTIVE TIERS (as used in specialty sections)\n'+block(S,300,306),
    {'outcome_checklist':tables(S,1,14)[0]['rows'],'scoring_tiers':tiers},R2S,{'source_file':'outcome standards (attachment a35ef939)','lines':'1-20','draft_note':'IPD patient feedback: "Needs to be REVISED"'})
add('consent-plus-indication-sdm-format','Consent+ format: indication and shared decision making before surgery','Surgery (all)','Pre-operative consent and shared decision making',
    'template','Pre-surgery form: planned procedure, surgery class, clinical and radiological indication, PROM tool with current score, expected improvement, time to improvement and follow-up, signed off by the operating surgeon. Links a generic PROM reference (BJA Education); the generic PROM content is embedded as three images, not text.',
    block(S,22,40),{'form_fields':[r for t in tables(S,22,32) for r in t['rows']]},R2S,{'source_file':'outcome standards (attachment a35ef939)','lines':'22-40','images_not_extracted':3})
SPEC=[('orthopaedics-spine','Orthopaedics and Spine',42,96,'TKR, THR, shoulder/knee arthroscopy, ankle, wrist/hand, bunion, spine and trauma'),
('general-surgery','General Surgery',97,157,'cholecystectomy, hernias, proctology, appendix, pilonidal, thyroid, breast lump, circumcision, hydrocele, orchidopexy, bariatric'),
('urology','Urology',158,203,'TURP, cystoscopy, kidney stone, circumcision, hydrocele/varicocele, orchidopexy'),
('ent','ENT',204,250,'septoplasty, FESS, tonsillectomy, adenoidectomy, tympanoplasty, grommets, polypectomy, MRM'),
('obstetrics-gynaecology','Obstetrics and Gynaecology',251,307,'LSCS, NVD, hysterectomy, myomectomy, cystectomy, endometriosis, oophorectomy, prolapse, MTP, CIN treatment'),
('nephrology','Nephrology',308,347,'kidney biopsy, transplant work-up and follow-up, haemodialysis, peritoneal dialysis, AV fistula'),
('gastroenterology','Gastroenterology',348,396,'upper GI endoscopy, colonoscopy, ERCP; admission criteria for AGE, typhoid, GI bleeding'),
('internal-medicine','Internal Medicine',399,450,'admission and discharge criteria for AUFI, dengue, AGE, pneumonia, typhoid, UTI, URTI'),
('paediatrics','Paediatrics',451,499,'admission and discharge criteria for AUFI, dengue, AGE, pneumonia, asthma/bronchiolitis, typhoid, UTI, URTI'),
('noninterventional-cardiology','Non-interventional Cardiology',549,597,'MI, heart failure, cardiomyopathy, hypertensive urgency, PVD, DVT (criteria not yet written)')]
odd={'noninterventional-cardiology':'Admission/discharge criteria, quality metrics and risk factors are empty placeholders.',
 'urology':'PROM outcome table has 3 empty rows; no scoring tiers section.','ent':'PROM outcome table has 3 empty rows; no scoring tiers section.',
 'orthopaedics-spine':'No scoring tiers section. Outcome table lists OHS under TKR (likely meant THR).','general-surgery':'Quality metric targets marked "have to find benchmarks"; no scoring tiers section.',
 'nephrology':'No scoring tiers section.','obstetrics-gynaecology':'PROM outcome table has one empty row.','paediatrics':'This block appears 3 times in the file (lines 451-499, 500-547 and 598-645 under "Admission appropriateness"); loaded once.',
 'internal-medicine':'Says cases not meeting criteria go through "surgical peer review" (copy-paste from surgical sections).'}
for slug,spec,a,b,topics in SPEC:
    ds=steps(S,a,b)
    ex={'source_file':'outcome standards (attachment a35ef939)','lines':'%d-%d'%(a,b)}
    if slug in odd: ex['review_note']=odd[slug]
    add('outcome-standard/'+slug,'Even %s: indications, outcome (PROM/MCID) and quality standard'%spec,spec,topics,'care standard',
        'Even outcome-based standard for %s: indications/cut-offs, outcome measures with MCID-based scoring, risk-adjusted quality metrics and incentive tiers. Covers %s.'%(spec,topics),
        block(S,a,b),ds,R2S,ex)
COND=[('internal-medicine','Internal Medicine','Adult',416,426),('paediatrics','Paediatrics','Paediatric',466,477),('gastroenterology','Gastroenterology','Adult',350,360)]
for sslug,spec,pop,a,b in COND:
    for t in tables(S,a,b):
        rows_=t['rows']
        if sslug=='gastroenterology':
            idx=[i for i,r in enumerate(rows_) if list(r.values())[:1]==['Condition']]
            if not idx: continue
            rows_=[dict(zip(['name','Admission criteria','Discharge criteria'],list(r.values()))) for r in rows_[idx[0]+1:]]
        elif kind(t)!='admission_discharge_criteria': continue
        for r in rows_:
            vals=list(r.values()); name=vals[0]
            if name.lower() in ('surgery type',) or len(vals)<2: continue
            adm=r.get('Admission crieria') or r.get('Admission criteria') or (vals[1] if len(vals)>1 else '')
            dis=r.get('Discharge criteria') or (vals[2] if len(vals)>2 else '')
            cslug=re.sub(r'[^a-z0-9]+','-',name.lower().split('-')[0]).strip('-')
            ft='# %s: admission and discharge criteria (%s, Even %s standard)\n\n## Admission criteria\n%s\n\n## Discharge criteria\n%s\n'%(name,pop.lower(),spec,adm,dis or 'Not specified.')
            ex={'source_file':'outcome standards (attachment a35ef939)','section':spec,'population':pop}
            if not dis: ex['review_note']='Discharge criteria not specified.'
            add('admission-criteria/%s/%s'%(sslug,cslug),'%s: admission and discharge criteria (%s)'%(name,spec),spec,name,'appropriateness criteria',
                '%s admission appropriateness for %s patients at Even: when to admit and when to discharge.'%(name,pop.lower()),ft,
                {'population':pop,'admission_criteria':adm,'discharge_criteria':dis or None},R2S,ex)
json.dump(items,open('/workspace/clinical-pathways/even/even_items.json','w'),indent=1)
print(len(items))
for i in items: print(i['document_type'][:12],'|',i['url'][17:],'|',len(i['full_text']),'|',list((i['diagnostic_steps'] or {}).keys()))
