import json, re, glob
lst = json.load(open('acr_list.json')); md = {}
for f in glob.glob('acr/chunk_*.json'): md.update(json.load(open(f)))
def parse(t):
    out = []; cur = None
    for line in t.split('\n'):
        m = re.match(r'^#+\s*Variant\s*(\d+):\s*(.+)$', line)
        if m:
            cur = {'variant': int(m.group(1)), 'description': m.group(2).strip(), 'procedures': []}; out.append(cur); continue
        if not cur or not line.startswith('|'): continue
        c = [re.sub(r'<br>.*$', '', s).replace('\\[','[').replace('\\]',']').strip() for s in line.split('|')[1:-1]]
        if len(c) >= 7 and re.search('appropriate', c[1], re.I):
            num = lambda x: int(x) if x.isdigit() else (x or None)
            cur['procedures'].append({'procedure': c[0], 'category': c[1], 'strength_of_evidence': c[2] or None, 'adult_rrl': c[3] or None, 'peds_rrl': c[4] or None, 'rating': num(c[5]), 'median': num(c[6])})
    return out
items = []; nov = 0
for a in lst:
    t = md.get(a['topicId']); t = t if isinstance(t, str) and t.strip() else None
    v = parse(t) if t else None
    if not v: nov += 1
    items.append({'title': a['topic'], 'specialty': 'Radiology: ' + a['panel'], 'condition': a['topic'], 'document_type': 'appropriateness criteria',
      'url': a['appendix'], 'summary': ('%d clinical variants with rated imaging procedures' % len(v)) if v else None, 'full_text': t, 'diagnostic_steps': v or None,
      'extra': {'acr_topic_id': a['topicId'], 'panels': a['panels'], 'narrative_url': a.get('narrative'), 'patient_summary_url': a.get('patient')}})
json.dump(items, open('acr_items.json','w'))
print(len(items), 'no variants:', nov, 'variants total:', sum(len(i['diagnostic_steps'] or []) for i in items))
