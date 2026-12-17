"""Phase-1 pilot: rule-based mention splitting + open terminology lookup for 100 sampled nodes."""
import json, re, time, difflib, collections, concurrent.futures as cf
import term_clients as T
from label_class import classify, norm

ABBR = {
 'ecg':'electrocardiogram','ekg':'electrocardiogram','cbc':'complete blood count','cxr':'chest x-ray',
 'stemi':'ST segment elevation myocardial infarction','nstemi':'non-ST segment elevation myocardial infarction',
 'acs':'acute coronary syndrome','mi':'myocardial infarction','hf':'heart failure','af':'atrial fibrillation',
 'pci':'percutaneous coronary intervention','cabg':'coronary artery bypass graft','dapt':'dual antiplatelet therapy',
 'usg':'ultrasonography','us':'ultrasound','ct':'computed tomography','mri':'magnetic resonance imaging',
 'cct':'cardiac computed tomography','fnab':'fine needle aspiration biopsy','fna':'fine needle aspiration',
 'ilnd':'inguinal lymph node dissection','rt':'radiotherapy','dst':'drug susceptibility test','att':'anti-tuberculosis treatment',
 'mdr-tb':'multidrug resistant tuberculosis','tb':'tuberculosis','hiv':'human immunodeficiency virus infection',
 'fasd':'fetal alcohol spectrum disorder','ctc':'computed tomography colonography','spo2':'oxygen saturation',
 'iop':'intraocular pressure','bso':'bilateral salpingo-oophorectomy','sln':'sentinel lymph node','hct':'hematopoietic cell transplantation',
 'dbp':'diastolic blood pressure','sbp':'systolic blood pressure','bp':'blood pressure','pe':'pulmonary embolism',
 'cteph':'chronic thromboembolic pulmonary hypertension','ccs':'chronic coronary syndrome','pvr':'pulmonary vascular resistance',
 'lft':'liver function test','tft':'thyroid function test','inr':'international normalized ratio','icu':'intensive care unit',
 'iv':'intravenous','copd':'chronic obstructive pulmonary disease','ckd':'chronic kidney disease','aki':'acute kidney injury',
 'dm':'diabetes mellitus','t2dm':'type 2 diabetes mellitus','cad':'coronary artery disease','lvef':'left ventricular ejection fraction',
 'echo':'echocardiography','tte':'transthoracic echocardiography','pft':'pulmonary function test','abg':'arterial blood gas',
 'csf':'cerebrospinal fluid','lp':'lumbar puncture','uti':'urinary tract infection','uri':'upper respiratory infection',
 'gerd':'gastroesophageal reflux disease','ibd':'inflammatory bowel disease','osa':'obstructive sleep apnea',
 'dvt':'deep vein thrombosis','vte':'venous thromboembolism','tia':'transient ischemic attack','cva':'cerebrovascular accident',
 'nsclc':'non-small cell lung cancer','sclc':'small cell lung cancer','dlbcl':'diffuse large B-cell lymphoma',
 'cll':'chronic lymphocytic leukemia','cml':'chronic myeloid leukemia','aml':'acute myeloid leukemia','all':'acute lymphoblastic leukemia',
 'hcc':'hepatocellular carcinoma','crc':'colorectal cancer','fap':'familial adenomatous polyposis','pdt':'photodynamic therapy',
 'cea':'carcinoembryonic antigen','psa':'prostate specific antigen','crp':'c-reactive protein','esr':'erythrocyte sedimentation rate',
 'tsh':'thyroid stimulating hormone','hba1c':'hemoglobin A1c','egfr':'estimated glomerular filtration rate',
 'pft':'pulmonary function testing','bnp':'natriuretic peptide','cpap':'continuous positive airway pressure',
 'ors':'oral rehydration solution','ors':'oral rehydration salts','imnci':'integrated management of neonatal and childhood illness',
 'anc':'antenatal care','pph':'postpartum hemorrhage','pih':'pregnancy induced hypertension','lbw':'low birth weight',
}
STOP_PHRASES = {'yes','no','or','and','none','positive','negative','preferred','other recommended','useful in certain circumstances',
 'progression','surveillance','observation','observe','treatment','follow up','start treatment','high risk','low risk','intermediate',
 'unstable','stable','primary','secondary','resectable','unresectable','icmr','stw','category 2b','high','low','normal','abnormal'}
LEAD = re.compile(r'(?i)^(diagnosis|treatment|management|workup|evaluation|intervention|assessment|prevention|step \d+|red flags?|desirable investigations|initial therapy|standard consolidation|therapy)\s*[:\-]\s*')
NAVREF = re.compile(r'\((?:[A-Z][A-Z0-9_\-]{1,}(?:[- ]?[A-Z0-9]+)*)(?:[,\s]+\d+ of \d+)?\)')
CLASSREC = re.compile(r'(?i)\(\s*class\s+[ivx]+[abc]?\s*\)|\(\s*category\s+\w+\s*\)|\((?:preferred|other recommended)\)')
FOOT = re.compile(r'(?<=[a-z\)])\s*\*{1,3}(?=\s|$)|[*#†‡]+')
SPLIT = re.compile(r'\s*(?:;|•|\n|\||/(?![\d])|\bor\b|\band/or\b|\band\b|\bplus\b|±|\+|,)\s*', re.I)
PREP = re.compile(r'(?i)\s+(?:for|with|in|after|before|during|following|if|when|unless|to|due to|because of)\s+')

def clean(label):
    s = (label or '').strip()
    s = CLASSREC.sub(' ', s)
    s = NAVREF.sub(' ', s)
    s = FOOT.sub(' ', s)
    s = re.sub(r'\s+', ' ', s).strip(' .:-')
    s = LEAD.sub('', s).strip()
    return s

def mentions(label):
    s = clean(label)
    out = []
    def add(x, how):
        x = x.strip(' .,:;?-()')
        x = re.sub(r'(?i)^(consider|perform|obtain|start|initiate|continue|repeat|assess|check|if|refer for|refer to|treat for|history of|suspected|suspicion for|signs of|symptoms of|patient presents with history of|patient at high risk of)\s+', '', x).strip()
        if len(x) >= 2 and norm(x) and not re.fullmatch(r'[\d\W]+', x):
            if not any(norm(x) == norm(o['text']) for o in out):
                out.append({'text': x, 'how': how})
    add(s, 'full')
    parts = [p for p in SPLIT.split(s) if p and p.strip()]
    if len(parts) > 1:
        for p in parts:
            add(p, 'split')
            for q in PREP.split(p):
                if norm(q) != norm(p): add(q, 'split_prep')
    else:
        for q in PREP.split(s):
            if norm(q) != norm(s): add(q, 'prep')
    # parenthetical content
    for m in re.findall(r'\(([^)]{2,60})\)', label or ''):
        if not re.fullmatch(r'(?i)class.*|category.*|\d+ of \d+|[A-Z0-9\-]+', m.strip()):
            add(m, 'paren')
    return out[:14]

def sim(a, b):
    a, b = norm(a), norm(b)
    if not a or not b: return 0.0
    if a == b: return 1.0
    r = difflib.SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    j = len(ta & tb) / len(ta | tb)
    cont = 0.0
    if ta <= tb: cont = 0.6 + 0.3 * len(ta) / len(tb)
    return max(r, j, cont)

def strip_tag(t):
    return re.sub(r'\s*\([a-z\- /]+\)\s*$', '', t or '')

def lookup(m):
    text = m['text']
    key = norm(text)
    queries = [text]
    expanded = None
    if key in ABBR or text.lower() in ABBR:
        expanded = ABBR.get(key) or ABBR.get(text.lower())
        queries.append(expanded)
    cands = []
    for qi, q in enumerate(queries):
        exp = qi > 0
        for c in T.ols_snomed(q):
            cands.append(dict(c, q=q, expanded=exp))
        for c in T.rxnorm_exact(q):
            cands.append(dict(c, q=q, expanded=exp))
        for c in T.loinc(q):
            cands.append(dict(c, q=q, expanded=exp))
        for c in T.icd10cm(q):
            cands.append(dict(c, q=q, expanded=exp))
        for c in T.nlm_conditions(q):
            cands.append(dict(c, q=q, expanded=exp))
    # RxNorm approximate only for short mentions (drug-name-like)
    if len(text.split()) <= 4:
        for q in queries:
            for c in T.rxnorm_approx(q, 3):
                cands.append(dict(c, q=q, expanded=(q != text)))
    # score
    scored = []
    for c in cands:
        base = strip_tag(c['term'])
        s = sim(c['q'], base)
        for syn in c.get('synonyms') or []:
            s = max(s, sim(c['q'], strip_tag(syn)))
        if c['system'] == 'SNOMED' and s < 0.97:
            det = T.ols_snomed_detail(c['code'])
            for syn in det.get('synonyms', []):
                s = max(s, sim(c['q'], strip_tag(syn)))
            if det.get('label'):
                tag = re.search(r'\(([a-z\- /]+)\)\s*$', det['label'])
                if tag: c['semantic_tag'] = tag.group(1)
        # prefer exact lexical equality; penalize long LOINC names partly
        c = dict(c, sim=round(s, 3))
        scored.append(c)
    scored.sort(key=lambda c: (-c['sim'], {'SNOMED':0,'RxNorm':1,'LOINC':2,'ICD10':3}[c['system']]))
    # dedupe by system+code
    seen, ded = set(), []
    for c in scored:
        k = (c['system'], c['code'])
        if k in seen: continue
        seen.add(k); ded.append(c)
    best = ded[0] if ded else None
    accept = bool(best and best['sim'] >= 0.85 and (len(norm(text)) >= 4 or best.get('expanded')))
    return {'mention': text, 'how': m['how'], 'expanded': expanded, 'accepted': accept,
            'best': best if accept else None, 'top': ded[:4]}

def bind_node(n):
    cls = classify(n['label'])
    ms = mentions(n['label'])
    res = [lookup(m) for m in ms]
    return {'pilot_idx': n['pilot_idx'], 'node_id': n['id'], 'source': n['source'], 'kind': n['kind'],
            'pathway_id': n['pathway_id'], 'page_no': n['page_no'], 'title': n['title'],
            'label': n['label'], 'details': n['details'], 'label_class': cls,
            'clean_label': clean(n['label']), 'mentions': res}

if __name__ == '__main__':
    S = json.load(open('pilot_sample_100.json'))
    t0 = time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        out = list(ex.map(bind_node, S))
    out.sort(key=lambda x: x['pilot_idx'])
    json.dump(out, open('pilot_bindings_rules.json', 'w'), indent=1)
    el = time.time() - t0
    nm = sum(len(o['mentions']) for o in out)
    print('nodes', len(out), 'mentions', nm, 'secs', round(el, 1))
    for h, v in T.STATS.items():
        v = sorted(v); print(h, 'uncached calls', len(v), 'median s', round(v[len(v)//2], 3), 'p90', round(v[int(len(v)*.9)], 3))
