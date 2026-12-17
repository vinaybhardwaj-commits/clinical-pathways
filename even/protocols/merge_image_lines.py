# Append image transcriptions (image_transcriptions/out*.jsonl) to the protocol items as diagnostic_steps.image_lines.
# Skips the two images with no downloadable content (82, 99) and photos/logos with no clinical text.
# Usage: python3 -I even/protocols/merge_image_lines.py even/protocols/even_protocol_items.json
import json,re,hashlib,collections,sys,glob,os
P=sys.argv[1]; D=os.path.dirname(os.path.abspath(__file__))
items=json.load(open(P))
def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')[:60]
byurl={i['url']:i for i in items}
recs=[json.loads(l) for f in sorted(glob.glob(os.path.join(D,'image_transcriptions','out*.jsonl'))) for l in open(f)]
for r in sorted(recs,key=lambda x:x['n']):
    if r['n'] in (82,99) or r['kind']=='decorative' or (r['kind']=='photo' and len(r['lines'])<2): continue
    it=byurl['even://protocols/'+slug(r['section'])]; ds=it['diagnostic_steps'] or {}
    for ln in r['lines']:
        ln=re.sub(r'\s+',' ',ln).strip()
        if ln: ds.setdefault('image_lines',[]).append({'section':r['section'],'image':r['n'],'image_kind':r['kind'],'image_title':r['title'],'text':ln})
    it['diagnostic_steps']=ds
    it['full_text']+='\n\n[Image %d, %s%s]\n'%(r['n'],r['kind'],(': '+r['title']) if r['title'] else '')+'\n'.join(r['lines'])
    it['extra']['image_lines_transcribed']='2026-12-17 by claude-sonnet-5-5 from the doc images'
for it in items: it['content_hash']=hashlib.sha256(it['full_text'].encode()).hexdigest()
json.dump(items,open(P,'w'))
