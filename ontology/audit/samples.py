import pandas as pd
nr=pd.read_pickle('/workspace/clinical-pathways/ontology/audit/nr_primary.pkl')
out=[]
for meth in ['fts','sub_exact','fts_or','acr_map_v1:llm']:
  for b in sorted(nr.lex.unique()):
    x=nr[(nr.match_method==meth)&(nr.lex==b)]
    if len(x)==0: continue
    out.append(f"===== {meth} | {b} | n={len(x)} distinct_q={x.qn.nunique()}")
    for _,r in x.sample(min(5,len(x)),random_state=7).iterrows():
        out.append(f"   {str(r.mention_text)[:45]} | q={str(r.query_text)[:40]} [{r.mention_type}] -> {str(r.preferred_term)[:60]} ({r.system}/{r.semantic_tag}) c={r.llm_confidence}")
open('/workspace/clinical-pathways/ontology/audit/nr_samples.txt','w').write('\n'.join(out))
