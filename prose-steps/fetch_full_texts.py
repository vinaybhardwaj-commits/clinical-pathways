#!/usr/bin/env python3
"""Pull PDFs from R2 (tailnet-box) to /tmp and extract complete text with pdftotext -layout
(same settings as pdf_load.py, but no 400k cap). Usage: fetch_full_texts.py <rows.json> <out_dir>"""
import json, os, re, subprocess, sys, concurrent.futures as cf
RC = ['rclone', '--config', '/home/box/.config/tailnet-box/rclone.conf']
rows_f, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True); tmp = '/tmp/cp_pdfs'; os.makedirs(tmp, exist_ok=True)
R = json.load(open(rows_f))
def one(r):
    pid = int(r['id']); dst = os.path.join(out, '%d.txt' % pid)
    if os.path.exists(dst) and os.path.getsize(dst) > 0: return pid, 'exists', os.path.getsize(dst)
    if not r.get('r2_key'): return pid, 'no_r2_key', 0
    f = os.path.join(tmp, '%d.pdf' % pid)
    p = subprocess.run(RC + ['copyto', 'box:tailnet-box/' + r['r2_key'], f], capture_output=True, text=True)
    if p.returncode or not os.path.exists(f): return pid, 'r2_error:' + p.stderr[-150:], 0
    t = subprocess.run(['pdftotext', '-layout', f, '-'], capture_output=True, text=True).stdout
    try: os.remove(f)   # temp copy in /tmp only
    except OSError: pass
    if len(re.sub(r'\s', '', t)) <= 200: return pid, 'no_text_layer', 0
    open(dst, 'w').write(t); return pid, 'ok', len(t)
res = {}
with cf.ThreadPoolExecutor(8) as ex:
    for pid, st, n in ex.map(one, R):
        res[pid] = {'status': st, 'chars': n}; print(pid, st, n, flush=True)
json.dump(res, open(os.path.join(out, '_manifest.json'), 'w'), indent=0)
