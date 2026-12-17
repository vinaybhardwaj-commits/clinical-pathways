import pandas as pd
nr=pd.read_pickle('/workspace/clinical-pathways/ontology/audit/nr_primary.pkl')
nr['pair']=nr.qn+' => '+nr.preferred_term.fillna('')+' ['+nr.system.fillna('')+']'
out=[]; sid=0
for meth in ['fts','sub_exact','fts_or','acr_map_v1:llm']:
    x=nr[nr.match_method==meth]
    # mention-weighted random sample of 20
    s=x.sample(20, random_state=11)
    for _,r in s.iterrows():
        sid+=1
        out.append(f"S{sid:03d} {meth} {r.lex} | {str(r.mention_text)[:50]} | q={r.qn[:45]} [{r.mention_type}] -> {str(r.preferred_term)[:65]} ({r.system}/{r.semantic_tag}) c={r.llm_confidence} {r.src}")
    # top pairs
    gg=x.groupby('pair').agg(n=('mention_id','size'), lex=('lex','first'), types=('mention_type',lambda s:','.join(s.value_counts().index[:2]))).sort_values('n',ascending=False).head(15)
    for k,r in gg.iterrows():
        sid+=1
        out.append(f"T{sid:03d} {meth} {r.lex} n={r.n} | {k[:140]} [{r.types}]")
open('/workspace/clinical-pathways/ontology/audit/judge_sample.txt','w').write('\n'.join(out))
