import json, re, io, os, sys, time
sys.path.insert(0, '/workspace/clinical-pathways')
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
F = '/workspace/clinical-pathways/full'
RC = '/home/box/.config/tailnet-box/rclone.conf'
R2 = 'box:tailnet-box/projects/clinical-pathways/extracted/full-2026-12-16'
PROMPT_V = 'flow-v2'
USD_PER_A100_H = 2.50  # assumed Modal A100-80GB list price, unverified
KINDS = ('symptom', 'test', 'decision', 'action', 'outcome', 'other')
SCHEMA = {
  "type": "object",
  "properties": {
    "page_type": {"type": "string", "enum": ["flowchart", "algorithm_table", "mixed", "not_flowchart"]},
    "title": {"type": "string", "maxLength": 200},
    "nodes": {"type": "array", "maxItems": 60, "items": {"type": "object", "properties": {
        "id": {"type": "string", "maxLength": 8},
        "kind": {"type": "string", "enum": ["symptom", "test", "decision", "action", "outcome"]},
        "label": {"type": "string", "maxLength": 200}, "details": {"type": "string", "maxLength": 300}},
        "required": ["id", "kind", "label", "details"]}},
    "edges": {"type": "array", "maxItems": 90, "items": {"type": "object", "properties": {
        "from": {"type": "string", "maxLength": 8}, "to": {"type": "string", "maxLength": 8},
        "condition": {"type": "string", "maxLength": 80}},
        "required": ["from", "to", "condition"]}}},
  "required": ["page_type", "title", "nodes", "edges"]}
SYSTEM = ("You convert clinical guideline flowcharts and algorithms into a directed graph. "
          "Use only text that is visible in the images. Do not add medical knowledge.")
RULES = """Extract the flowchart or algorithm on this page as nodes and edges.
- One node per box or distinct step. Put the box heading or short text in label (max 200 characters) and further text from the same box in details (max 300 characters, shorten if needed).
- kind: symptom = presentation or entry point; test = investigation or assessment; decision = question, branch point or criteria; action = treatment, management or referral; outcome = end state or follow-up.
- Branch words such as Yes, No, positive, negative or a threshold belong in the edge condition. Never make a node for them.
- Add an edge only where an arrow or connecting line is drawn. Do not link separate boxes or sections that have no drawn connection.
- Skip page headers, footers, page numbers, logos, references, footnotes, abbreviation lists and copyright text.
- Copy every threshold, dose, score and number exactly as printed.
- Use ids n1, n2, n3 ... in reading order. At most 60 nodes.
- If the page has several separate charts, include all of them.
- If the page has no flowchart, algorithm or decision diagram (for example only prose or a plain table), return page_type not_flowchart with empty nodes and edges."""
def user_prompt(ntiles):
    if ntiles == 0: view = "The image shows one guideline page."
    else: view = ("Image 1 is the full guideline page. Images 2-%d are zoomed tiles of the same page, top to bottom, with small overlaps. "
                  "Use the tiles to read small text, and do not duplicate nodes that appear in two tiles." % (ntiles + 1))
    return view + "\n" + RULES
def jpeg(im, maxside):
    im = im.copy(); im.thumbnail((maxside, maxside))
    b = io.BytesIO(); im.convert('RGB').save(b, 'JPEG', quality=85); return b.getvalue()
def make_images(im, dense):
    W, H = im.size; full = jpeg(im, 1536)
    if not dense: return [full], None
    n = 3 if (H / W > 1.6 or W / H > 1.6) else 2
    tiles, spec = [], []
    if H >= W:
        step = H / n; ov = int(0.06 * H)
        for i in range(n):
            box = (0, max(0, int(i * step) - ov), W, min(H, int((i + 1) * step) + ov)); tiles.append(jpeg(im.crop(box), 1536)); spec.append(box)
    else:
        step = W / n; ov = int(0.06 * W)
        for i in range(n):
            box = (max(0, int(i * step) - ov), 0, min(W, int((i + 1) * step) + ov), H); tiles.append(jpeg(im.crop(box), 1536)); spec.append(box)
    return [full] + tiles, spec
KMAP = {'condition': 'decision', 'criteria': 'decision', 'question': 'decision', 'branch': 'decision',
        'treatment': 'action', 'management': 'action', 'referral': 'action', 'intervention': 'action', 'therapy': 'action',
        'investigation': 'test', 'assessment': 'test', 'diagnosis': 'test', 'evaluation': 'test', 'exam': 'test',
        'presentation': 'symptom', 'entry': 'symptom', 'start': 'symptom', 'sign': 'symptom',
        'end': 'outcome', 'result': 'outcome', 'follow-up': 'outcome', 'followup': 'outcome'}
def norm_kind(k):
    k = (k or '').strip().lower()
    if k in KINDS: return k
    return KMAP.get(k, 'other')
def parse(text):
    try:
        js = json.loads(text)
        return js if isinstance(js, dict) else None
    except Exception:
        return None
def now(): return time.strftime('%Y-%m-%d %H:%M:%S')
