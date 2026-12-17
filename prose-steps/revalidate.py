#!/usr/bin/env python3
"""Re-run validation (quote + number grounding, schema) on saved pilot outputs with the current validator."""
import json, os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_prose_steps as X
out = sys.argv[1] if len(sys.argv) > 1 else 'pilot_out'
maxc = int(sys.argv[2]) if len(sys.argv) > 2 else 9000
agg = []
for f in sorted(glob.glob(os.path.join(out, '*.kg.json'))):
    d = json.load(open(f)); pid = d['pathway']['id']
    t = json.load(open(os.path.join('pilot_input', '%s.json' % pid)))['full_text']
    chunks, _, _ = X.chunk(t, maxc)
    src_by_chunk = {i: X.chunk_text(t, c) for i, c in enumerate(chunks)}
    bad = 0; qm = {'exact': 0, 'partial': 0, 'not_found': 0}
    for u in d['kg']['units']:
        txt = src_by_chunk[u['extra']['chunk']]
        sn = X.norm(txt); src_nums = X.nums(txt) | X.nums(sn) | X.nums(txt.replace(',', '.'))
        claimed = X.nums(u['text']) | X.nums(u['details']) | set().union(set(), *[X.nums(th['raw_text']) for th in d['kg']['thresholds'] if th['unit_uid'] == u['uid']])
        u['extra']['ungrounded_numbers'] = sorted(n for n in claimed if n not in src_nums)
        q = X.quote_status(u['extra']['quote'], sn); q = q if q in qm else 'not_found'
        u['extra']['quote_match'] = q; qm[q] += 1; bad += bool(u['extra']['ungrounded_numbers'])
    d['stats'].update({'quote_exact': qm['exact'], 'quote_partial': qm['partial'], 'quote_not_found': qm['not_found'], 'units_with_ungrounded_numbers': bad})
    json.dump(d, open(f, 'w'), indent=1, ensure_ascii=False)
    agg.append((pid, d['stats']['units'], qm, bad))
for a in agg: print(*a)
