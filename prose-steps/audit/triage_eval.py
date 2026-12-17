import json, re, os, bisect
CUE=re.compile(r'(recommend|should|\bmust\b|\boffer\b|consider|is indicated|are indicated|good practice|\bclass\s+(i|iia|iib|iii)\b|\blevel\s+[abc]\b|first[- ]line|contraindicat|algorithm|do not|avoid|advis|^\s*\W?\s*(measure|give|use|start|refer|assess|check|test|treat|prescribe|monitor|perform|arrange|record|discuss|explain|ensure|provide|administer|initiate|continue|stop|screen)\b)', re.I|re.M)
EVI=re.compile(r'(\bRR\b|\bOR\b|95\s*%\s*CI|\bCI\b|certainty|risk of bias|inconsisten|imprecision|indirectness|no\.? of (studies|participants)|participants|\bGRADE\b|absolute effect|relative effect|heterogeneity|forest plot|search strateg|included studies|excluded studies|PICO)', re.I)
def skip_page(pg):
    c=len(CUE.findall(pg)); e=len(EVI.findall(pg))
    if c==0 and len(pg.strip())>0: return 'no_cue'
    if e>=8 and e>=4*c: return 'evidence_table'
    return None
for pid in [1504,633]:
    d=json.load(open('pilot_out_v3e/%d.kg.json'%pid)); t=json.load(open('pilot_input/%d.json'%pid))['full_text']
    pages=t.split('\f'); starts=[]; pos=0
    for p in pages: starts.append(pos); pos+=len(p)+1
    sk=[skip_page(p) for p in pages]
    lost=[u['text'][:60] for u in d['kg']['units'] if u['text_span'] and sk[bisect.bisect_right(starts,int(u['text_span'][1:].split(',')[0]))-1]]
    print(pid, len(lost), lost[:6])
D=json.load(open('full_out_dry/dry_run.json'))
r={'md':4.83,'pdf':2.10}
tot=0; tot_sav=0
for k,v in D.items():
    m='md' if v['mode']=='markdown' else 'pdf'; c=v['kept_chars']
    if m=='pdf' and c>400000:
        pid=int(k); t=None
        for d_ in ('full_texts','backfill_texts'):
            for ext in ('.txt','.md'):
                p=os.path.join(d_,'%d%s'%(pid,ext))
                if os.path.exists(p): t=open(p,errors='replace').read()
        if t:
            sv=sum(len(pg) for pg in t.split('\f') if skip_page(pg)); frac=sv/len(t); c2=c*(1-frac); tot_sav+=c-c2; c=c2
    tot+=c*r[m]/1e6
print('projected usd with triage on >400k pdf docs:', round(tot,1), 'chars saved', int(tot_sav))
