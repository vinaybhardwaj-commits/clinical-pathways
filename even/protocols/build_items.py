# Build the Even protocol and governance-metric pathway rows.
# Inputs: blocks.json from parse_gdoc_json.py (Google Docs API JSON of 'Clinical Protocols at EVEN -FINAL') and the Markdown export of 'Clinical Gov Metrics - Monitoring'.
# Usage: python3 -I even/protocols/build_items.py <gov_metrics.md> <out_items.json>   (run in the folder that holds blocks.json)
import json,re,sys,hashlib
B=json.load(open('blocks.json'))
gov=open(sys.argv[1]).read()
def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')[:60]
items=[]
PROTO_DOC='1nCtTaFW74dqj_b7bTzdJmkwyGzRpr5zlFim-EeH5gG0'
# sections: H1 telemedicine (3..39), TC script (40..81) together; each H2 under Disease Specific (83..3422); templates (3423..)
h2=[i for i,(k,s,t) in enumerate(B) if s=='HEADING_2' and 83<=i<3423]
spans=[('telemedicine-and-tc-script','Telemedicine protocols and teleconsult script','General practice','Teleconsultation',3,82)]
for a,b in zip(h2,h2[1:]+[3423]):
    spans.append((slug(B[a][2]),B[a][2].rstrip(':'),None,B[a][2].rstrip(':'),a,b))
spans.append(('chronic-programme-templates','Chronic conditions management programme templates','General practice','Chronic care programmes',3423,len(B)))
SPEC={'diabetes':'Endocrinology','hypertension':'Cardiology','dyslipidemia':'Cardiology','cvd-risk':'Cardiology','uric':'Rheumatology','obesity':'Endocrinology','hypothyroid':'Endocrinology','fatty-liver':'Gastroenterology','incidental-abnormal-liver':'Gastroenterology','dyspepsia':'Gastroenterology','irritable':'Gastroenterology','diarrhoea':'Gastroenterology','polycystic':'Gynaecology','fever':'Internal medicine','malaria':'Internal medicine','dengue':'Internal medicine','urti':'ENT','management-of-cough':'Respiratory','sore-throat':'ENT','acute-rhinosinusitis':'ENT','lower-respiratory':'Respiratory','allergic':'ENT','allergy':'Allergy','chronic-urticaria':'Dermatology','neck':'Orthopaedics','back':'Orthopaedics','anaemia':'Haematology','fatigue':'Internal medicine','vitamin':'Internal medicine','osteoporosis':'Endocrinology','delay-periods':'Gynaecology','animal-bite':'Internal medicine','urinary-tract-calculi':'Urology','abnormal-renal':'Nephrology','altitude':'Internal medicine','asthma':'Respiratory','headache':'Neurology'}
for sl,title,spec,cond,a,b in spans:
    if spec is None: spec=next((v for k,v in SPEC.items() if sl.startswith(k)),'Internal medicine')
    lines=[];path=[];txt=[]
    for k,s,t in B[a:b]:
        if s.startswith('HEADING'):
            lvl=int(s[-1]); path=[p for p in path if p[0]<lvl]+[(lvl,t.rstrip(':'))]
            txt.append('#'*lvl+' '+t); continue
        txt.append(t if k=='p' else '| '+t+' |')
        t2=re.sub(r'\s+',' ',t).strip()
        if len(t2)>=20 or re.search(r'\d',t2):
            lines.append({'section':' > '.join(p[1] for p in path),'text':t2})
    ft='\n'.join(txt)
    items.append(dict(url='even://protocols/'+sl,title='Even clinical protocol: '+title,specialty=spec,condition=cond,document_type='care standard',
      summary='Section "%s" of Even\'s Clinical Protocols at EVEN - FINAL (Google Doc, owner Binita), the protocol Even doctors follow for OPD care.'%title,
      full_text=ft[:400000],diagnostic_steps={'protocol_lines':lines} if lines else None,r2_key=None,
      extra={'source_file':'Clinical Protocols at EVEN -FINAL','google_doc_id':PROTO_DOC,'block_range':'%d-%d'%(a,b-1),'loaded':'2026-12-17','full_text_truncated':len(ft)>400000}))
# governance metrics doc
def table_after(hdr):
    m=gov.split(hdr,1)[1]
    rows=[l for l in m.split('\n') if l.startswith('|')]
    out=[];started=False
    for l in m.split('\n'):
        if l.startswith('|'): started=True; out.append(l)
        elif started: break
    cells=[[re.sub(r'\\|\*\*','',c).strip() for c in l.strip().strip('|').split('|')] for l in out if not re.match(r'^\|\s*:?-{3,}',l)]
    h=cells[0]; return [dict((h[i],r[i]) for i in range(min(len(h),len(r))) if r[i]) for r in cells[1:] if any(r)]
gd={'ipd_parameters':table_after('## **IPD parameters**'),'opd_parameters':table_after('## **OPD parameters**'),
    'zero_tolerance':table_after('## **Zero-tolerance list**'),'red_flag_medicines':table_after('## **Red-flag medicines routed to the clinical auditor**')}
items.append(dict(url='even://governance/clinical-gov-metrics-monitoring',title='Even clinical governance metrics: OPD and IPD monitoring',specialty='Clinical governance',condition='Clinical governance metrics',
  document_type='policy',summary='Even\'s clinical governance metrics: IPD parameters I1-I6, OPD parameters O1-O6, zero-tolerance list Z1-Z6 and red-flag medicines routed to the clinical auditor, with standards, baselines and data sources, plus the 10 Jun-9 Dec 2026 prescription checker shadow-run report.',
  full_text=re.sub(r'\\([-+.()&_*#><\[\]=])',r'\1',gov)[:400000],diagnostic_steps=gd,r2_key=None,
  extra={'source_file':'Clinical Gov Metrics - Monitoring','google_doc_id':'1UDkRs5r958iy7KqbxqTAgEazIxc--kVCb7m1VtTtgL0','loaded':'2026-12-17'}))
for it in items: it['content_hash']=hashlib.sha256(it['full_text'].encode()).hexdigest()
json.dump(items,open(sys.argv[2] if len(sys.argv)>2 else 'even_protocol_items.json','w'))
print(len(items), sum(len(i['diagnostic_steps']['protocol_lines']) for i in items if i['diagnostic_steps'] and 'protocol_lines' in i['diagnostic_steps']), {k:len(v) for k,v in gd.items()})
for i in items[:5]: print(i['url'],i['specialty'],len(i['full_text']))
