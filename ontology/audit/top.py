import pandas as pd
d=pd.read_csv('mention_bindings.csv.gz', dtype=str)
d['src']=d.source_name.str.split().str[0]
d['st']=d.status.fillna('unbound')
d['norm']=d.mention_text.str.lower().str.strip().str.replace(r'\s+',' ',regex=True)
out=open('top_freq.txt','w')
for st in ['accepted','needs_review','unbound']:
    x=d[d.st==st]
    g=x.groupby('norm').agg(n=('mention_id','size'), types=('mention_type',lambda s: ','.join(s.value_counts().index[:3])),
        pts=('preferred_term',lambda s: ' | '.join(f"{a}({b})" for a,b in s.value_counts().head(2).items())),
        sys=('system',lambda s: ','.join(s.value_counts().index[:2])), nsrc=('src','nunique'), methods=('match_method',lambda s:','.join(s.value_counts().index[:2])))
    g=g.sort_values('n',ascending=False).head(100)
    out.write(f"===== {st} distinct norms {x.norm.nunique()}\n")
    for k,r in g.iterrows(): out.write(f"{r.n:5d} {k[:45]:45s} [{r.types}] -> {r.pts[:90]} ({r.sys}) {r.methods} src={r.nsrc}\n")
# top concepts by accepted bindings
x=d[d.st=='accepted']
g=x.groupby(['system','code','preferred_term','semantic_tag'],dropna=False).agg(n=('mention_id','size'), top=('norm',lambda s: ', '.join(s.value_counts().index[:5]))).sort_values('n',ascending=False).head(80)
out.write("===== top accepted concepts\n")
for k,r in g.iterrows(): out.write(f"{r.n:5d} {k} <- {r.top}\n")
