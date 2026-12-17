# Deterministic stratified sample of 100 default Run 7 nodes: proportional by source (min 3 per source) and by kind within source.
import json, collections, hashlib
from label_class import classify
N=json.load(open('default_nodes_run7.json'))
SRC={1:'ICMR',2:'NCCN',5:'SIGN',6:'ESC',7:'NICE',8:'WHO'}
TARGET=100
by_src=collections.Counter(n['source_id'] for n in N)
srcs=sorted(by_src)
alloc={s:3 for s in srcs}
rem=TARGET-sum(alloc.values())
tot=sum(by_src.values())
frac={s:rem*by_src[s]/tot for s in srcs}
for s in srcs: alloc[s]+=int(frac[s])
left=TARGET-sum(alloc.values())
for s in sorted(srcs,key=lambda s:-(frac[s]-int(frac[s])))[:left]: alloc[s]+=1
def h(n): return hashlib.md5(('pilot-v1|%s'%n['id']).encode()).hexdigest()
sample=[]
for s in srcs:
    xs=[n for n in N if n['source_id']==s]
    kinds=collections.Counter(n['kind'] for n in xs)
    ka={k:0 for k in kinds}
    # proportional by kind, largest remainder; give 1 to each kind if allocation allows
    a=alloc[s]
    if a>=len(kinds):
        for k in kinds: ka[k]=1
    rest=a-sum(ka.values())
    fr={k:rest*kinds[k]/len(xs) for k in kinds}
    for k in kinds: ka[k]+=int(fr[k])
    left=a-sum(ka.values())
    for k in sorted(kinds,key=lambda k:-(fr[k]-int(fr[k])))[:left]: ka[k]+=1
    for k in kinds:
        ys=sorted([n for n in xs if n['kind']==k], key=h)[:ka[k]]
        sample+=ys
sample.sort(key=lambda n:(n['source_id'], n['kind'] or '', n['id']))
for i,n in enumerate(sample,1):
    n['pilot_idx']=i; n['source']=SRC[n['source_id']]; n['label_class']=classify(n['label'])
json.dump(sample, open('pilot_sample_100.json','w'), indent=1)
print(len(sample), alloc)
print(collections.Counter((n['source']) for n in sample))
print(collections.Counter(n['kind'] for n in sample))
print(collections.Counter(n['label_class'] for n in sample))
for n in sample: print(n['pilot_idx'], n['source'], n['kind'], n['label_class'], '|', (n['label'] or '').replace('\n',' ')[:150], '||', (n['details'] or '').replace('\n',' ')[:80])
