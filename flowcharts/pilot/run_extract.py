# usage: run_extract.py <model_key> <selected.json>
import sys, os, json, time, io, subprocess
sys.path.insert(0, '/workspace/clinical-pathways')
from db import q, rows
import modal
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
KEY = sys.argv[1]; SEL = json.load(open(sys.argv[2]))
P = '/workspace/clinical-pathways/pilot'
MDIR = KEY.replace('/', '-')
DATE = 'pilot-2026-12-16'
PROMPT_V = 'flow-v1'
SCHEMA = {
  "type": "object",
  "properties": {
    "page_type": {"type": "string", "enum": ["flowchart", "algorithm_table", "mixed", "not_flowchart"]},
    "title": {"type": "string"},
    "nodes": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string"},
        "kind": {"type": "string", "enum": ["symptom", "test", "decision", "action", "outcome"]},
        "label": {"type": "string"}, "details": {"type": "string"}},
        "required": ["id", "kind", "label", "details"]}},
    "edges": {"type": "array", "items": {"type": "object", "properties": {
        "from": {"type": "string"}, "to": {"type": "string"}, "condition": {"type": "string"}},
        "required": ["from", "to", "condition"]}}},
  "required": ["page_type", "title", "nodes", "edges"]}
SYSTEM = ("You convert clinical guideline flowcharts and algorithms into a directed graph. "
          "Use only text that is visible in the images. Do not add medical knowledge.")
def user_prompt(ntiles):
    view = "The image shows one guideline page." if ntiles == 0 else (
        "Image 1 is the full guideline page. Images 2-%d are zoomed tiles of the same page, top to bottom, with small overlaps. "
        "Use the tiles to read small text, and do not duplicate nodes that appear in two tiles." % (ntiles + 1))
    return view + """
Extract the flowchart or algorithm on this page as nodes and edges.
- One node per box or distinct step. Put the box heading or short text in label, and any further text from the same box in details.
- kind: symptom = presentation or entry point; test = investigation or assessment; decision = question, branch point or criteria; action = treatment, management or referral; outcome = end state or follow-up.
- Edges follow the arrows and connecting lines. condition = the text on the branch (for example Yes, No, HR >130/min), else an empty string.
- Copy every threshold, dose, score and number exactly as printed.
- Use ids n1, n2, n3 ... in reading order.
- If the page has several separate charts, include all of them.
- If the page has no flowchart, set page_type to not_flowchart and give the main steps as a chain of nodes."""
def jpeg(im, maxside):
    im = im.copy(); im.thumbnail((maxside, maxside))
    b = io.BytesIO(); im.convert('RGB').save(b, 'JPEG', quality=85); return b.getvalue()
def make_images(path, dense):
    im = Image.open(path); W, H = im.size
    full = jpeg(im, 1536)
    if not dense: return [full], None
    n = 3 if (H / W > 1.6 or W / H > 1.6) else 2
    tiles = []; spec = []
    if H >= W:
        step = H / n; ov = int(0.06 * H)
        for i in range(n):
            box = (0, max(0, int(i * step) - ov), W, min(H, int((i + 1) * step) + ov)); tiles.append(jpeg(im.crop(box), 1536)); spec.append(box)
    else:
        step = W / n; ov = int(0.06 * W)
        for i in range(n):
            box = (max(0, int(i * step) - ov), 0, min(W, int((i + 1) * step) + ov), H); tiles.append(jpeg(im.crop(box), 1536)); spec.append(box)
    return [full] + tiles, spec
settings = dict(cls='ReaderA100', key=KEY, max_tokens=4000, temperature=0.0, loop_guard=True, guided_json=True,
                full_max_side=1536, tiles='dense pages: full + 2-3 bands, 6% overlap', batch=8)
run_id = rows("insert into extraction_runs(model_key,prompt_version,settings) values($1,$2,$3::jsonb) returning id",
              [KEY, PROMPT_V, json.dumps(settings)])[0]['id']
print('run_id', run_id, flush=True)
Reader = modal.Cls.from_name('mrd-medgemma', 'ReaderA100')
R = Reader(key=KEY)
os.makedirs(P + '/out/' + MDIR, exist_ok=True)
def store(s, res, secs, nimg, spec):
    text = res.get('text') if isinstance(res, dict) else str(res)
    try: js = json.loads(text); ok = True
    except Exception: js = None; ok = False
    rec = dict(run_id=run_id, model=KEY, prompt_version=PROMPT_V, source=s['source'], pathway_id=s['pathway_id'], r2_key=s['key'],
               title=s.get('title'), page_no=s['page'], n_images=nimg, crop_spec=spec, seconds=round(secs, 2),
               in_tok=res.get('in_tok'), out_tok=res.get('out_tok'), finish=res.get('finish'), parse_ok=ok, output=text)
    with open('%s/out/%s/%s.jsonl' % (P, MDIR, s['source']), 'a') as f: f.write(json.dumps(rec) + '\n')
    pid = rows("""insert into pages(pathway_id,page_no,page_type,run_id,extracted,raw_text,parse_ok,n_images,crop_spec,seconds,in_tok,out_tok,finish)
        values($1,$2,$3,$4,$5::jsonb,$6,$7,$8,$9::jsonb,$10,$11,$12,$13) returning id""",
        [s['pathway_id'], s['page'], (js or {}).get('page_type'), run_id, json.dumps(js) if js else None, None if ok else text, ok, nimg,
         json.dumps(spec), round(secs, 2), res.get('in_tok'), res.get('out_tok'), res.get('finish')])[0]['id']
    if not js: return
    seen = set(); nodes = []
    for n in js.get('nodes', []):
        k = str(n.get('id', '')).strip()
        if not k or k in seen: continue
        seen.add(k); kd = n.get('kind') if n.get('kind') in ('symptom','test','decision','action','outcome') else None; nodes.append(dict(id=k, kind=kd, label=(n.get('label') or '')[:2000] or '(blank)', details=(n.get('details') or '')[:4000]))
    if nodes:
        q("""insert into flow_nodes(page_id,node_key,kind,label,details) select $1, x.id, x.kind, x.label, x.details
             from jsonb_to_recordset($2::jsonb) as x(id text, kind text, label text, details text) on conflict do nothing""", [pid, json.dumps(nodes)])
    edges = [dict(f=str(e.get('from')), t=str(e.get('to')), c=e.get('condition') or '') for e in js.get('edges', [])]
    if edges:
        q("""insert into flow_edges(page_id,from_node,to_node,condition_label)
             select $1, a.id, b.id, x.c from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text)
             join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [pid, json.dumps(edges)])
t0 = time.time(); B = settings['batch']
for i in range(0, len(SEL), B):
    chunk = SEL[i:i + B]; items = []; meta = []
    for s in chunk:
        imgs, spec = make_images(s['img'], s['dense'])
        items.append(dict(id=s["key"] + "#" + str(s["page"]), system=SYSTEM, user=user_prompt(len(imgs) - 1), prompt=user_prompt(len(imgs) - 1), jpegs=imgs))
        meta.append((len(imgs), spec))
    tb = time.time()
    try:
        res_ = R.run_batch.remote(items=items, max_tokens=settings['max_tokens'], temperature=0.0, loop_guard=True, guided_json=SCHEMA)
        byid = {o['id']: o for o in res_['results']}
        out = [byid.get(it['id'], {'text': '', 'out_tok': 0}) for it in items]
        print('  server wall_s', res_.get('wall_s'), 'load_s', res_.get('load_s'), flush=True)
    except Exception as e:
        print('BATCH ERR', i, type(e).__name__, str(e)[:500], flush=True); raise
    secs = time.time() - tb
    tot_out = sum((o.get('out_tok') or 1) for o in out) or 1
    for s, o, (nimg, spec) in zip(chunk, out, meta):
        store(s, o, secs * (o.get('out_tok') or 1) / tot_out, nimg, spec)
    print('batch', i // B, 'n', len(chunk), 'secs', round(secs, 1), 'elapsed', round(time.time() - t0), flush=True)
q("update extraction_runs set ended_at=now(), notes=$2 where id=$1", [run_id, 'wall %.0fs for %d pages' % (time.time() - t0, len(SEL))])
print('DONE run', run_id, 'wall', round(time.time() - t0), flush=True)
