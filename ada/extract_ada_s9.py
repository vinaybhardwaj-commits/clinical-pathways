#!/usr/bin/env python3
"""Extract ADA Standards of Care in Diabetes 2027, Section 9, from the source PDF into ada_s9_items.json.

Source: Diabetes Care 2027;50(Suppl. 1):S209-S246, doi 10.2337/dc27-S009 (PDF page 1 = S209).
Even holds ADA's permission to use the Standards of Care (stated by V, 19 Dec 2026). The PDF is not in git (R2).

Usage: python3 -I ada/extract_ada_s9.py <section9.pdf> [out.json]      (needs poppler: pdftohtml, pdftotext)
Text comes from the PDF text layer (no OCR, no LLM). Recommendations, prose and Tables 9.1 to 9.3 are parsed by
position and font. Figure boxes are in ada/s9_figures.json: transcribed by hand (Sonnet 5.5) from the rendered pages
and checked against the PDF text layer; figure captions come from the PDF text layer.
"""
import collections, html, json, os, re, subprocess, sys
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/oc/lemma-ada/src/ada-soc-2027-s9.pdf')
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'ada_s9_items.json')
TEXT_FIXES = {'onindividuals': 'on individuals'}   # the PDF text layer has no space here (rec 9.27b)
RED = '#841621'                       # grade letters are set in this colour
SOFT_JOIN = {'guide-lines', 'but-tock', 'but-tocks', 'even-tually', 'more-over', 'some-times', 'man-ufacturers', 'delay-ing', 'data-base'}
HARD_JOIN = {'postprandial-to'}


def page_label(pg):
    return 'S%d' % (208 + pg)


def norm_ws(s):
    return re.sub(r'\s+', ' ', s.replace('\xa0', ' ')).strip()


# ----------------------------------------------------------------------------- pdftohtml -xml
def load_xml():
    raw = subprocess.run(['pdftohtml', '-xml', '-i', '-stdout', PDF], capture_output=True, text=True).stdout
    raw = raw[raw.index('<pdf2xml'):]
    raw = re.sub(r' link to page \d+ ', '', raw)
    root = ET.fromstring(raw)
    fs, pages = {}, {}
    def ser(e):
        o = e.text or ''
        for c in e:
            inner = ser(c)
            if c.tag == 'b': inner = '<b>' + inner + '</b>'
            elif c.tag == 'i': inner = '<i>' + inner + '</i>'
            o += inner + (c.tail or '')
        return o
    for pg in root.iter('page'):
        for f in pg.iter('fontspec'):
            fs[f.get('id')] = (int(f.get('size')), f.get('family').split('+')[-1], f.get('color'))
        pages[int(pg.get('number'))] = [dict(top=int(t.get('top')), left=int(t.get('left')), w=int(t.get('width')), h=int(t.get('height')),
                                             font=fs[t.get('font')], text=ser(t)) for t in pg.iter('text')]
    return pages


P = load_xml()


def sig_nonprose(it):
    fam, sz, col = it['font'][1], it['font'][0], it['font'][2]
    return (fam.startswith('Inter') or fam.startswith('DIN') or (fam == 'Calibri' and sz == 12 and col != RED)
            or (fam == 'Museo-700' and sz == 12) or (fam == 'Museo-700Italic' and sz == 9))


def excl_range(pg):
    its = [i for i in P[pg] if sig_nonprose(i) and i['top'] >= 68]
    return (min(i['top'] for i in its), max(i['top'] + i['h'] for i in its)) if its else None


FULL_TABLE_PAGES = {3, 10, 11, 12, 13}             # no prose on these pages
RANGE_X = {4: (0, 570), 19: (320, 10 ** 6)}      # Table 9.1 and Table 9.3 share the page with prose columns
BASE = {0: (90, 339, 588), 1: (72, 321, 570)}     # column left edges, even and odd pages


def prose_items(pg):
    out, rng = [], (excl_range(pg) if pg > 1 else None)
    for it in P[pg]:
        fam, sz, col = it['font'][1], it['font'][0], it['font'][2]
        if it['top'] < 68 or fam == 'ArialMT' or fam.startswith('Inter') or fam.startswith('DIN'): continue
        if pg == 1 and it['left'] >= 590: continue
        if rng and rng[0] - 2 <= it['top'] <= rng[1]:
            xs = RANGE_X.get(pg, (0, 10 ** 6))
            if xs[0] <= it['left'] < xs[1]: continue
        main = ((fam in ('Calibri', 'STIX') and sz == 14) or (fam == 'Calibri' and col == RED)
                or (fam == 'Museo-700' and sz == 13) or (fam == 'Museo-700Italic' and sz == 11))
        sub = (fam == 'Calibri' and sz in (11, 10, 9, 8, 7)) or (fam == 'STIX' and sz in (12, 8)) or fam in ('MyriadPro', 'TeX_CM_Roman', 'TeX_CM_Maths_Symbols')
        if pg == 1 and not main: continue
        if main or sub:
            d = dict(it); d['main'] = main; out.append(d)
    return out


def colof(pg, left):
    if pg == 1: return 0
    x0 = 90 if pg % 2 == 0 else 72
    return max(0, min(2, int((left - x0 + 30) // 261)))


def lines_for(pg):
    cols = collections.defaultdict(list)
    for i in prose_items(pg): cols[colof(pg, i['left'])].append(i)
    res = []
    for c in sorted(cols):
        lines = []
        for i in sorted([i for i in cols[c] if i['main']], key=lambda i: (i['top'] + i['h'] / 2, i['left'])):
            cy = i['top'] + i['h'] / 2
            for L in reversed(lines[-3:]):
                if abs(L['cy'] - cy) <= 7: L['items'].append(i); break
            else: lines.append(dict(cy=cy, items=[i]))
        for i in [i for i in cols[c] if not i['main']]:         # superscripts, symbols, small caps
            cy = i['top'] + i['h'] / 2
            best = min(lines, key=lambda L: abs(L['cy'] - cy), default=None)
            if best is not None and abs(best['cy'] - cy) <= 10: best['items'].append(i)
            else: lines.append(dict(cy=cy, items=[i]))
        for L in lines:
            L['items'].sort(key=lambda i: i['left'])
            L['col'], L['pg'] = c, pg
            L['left'] = min(i['left'] for i in L['items']); L['top'] = min(i['top'] for i in L['items'])
            res.append(L)
    return res


def flat(L):
    out, prev = '', None
    for it in L['items']:
        t = html.unescape(re.sub(r'</?[bi]>', '', it['text']))
        red = it['font'][2] == RED
        if red:
            g = t.strip(); t = ' \u27e6%s\u27e7 ' % g if g else ''
        if prev is not None and not red:
            gap = it['left'] - (prev['left'] + prev['w'])
            if out and not out.endswith(' ') and not t.startswith(' ') and gap > 2 and not (it['font'][0] <= 9 and gap <= 3): out += ' '
        out += t; prev = it
    return out.strip()


def lkind(L):
    fams = {i['font'][1] for i in L['items']}
    return 'h' if fams == {'Museo-700'} else ('h3' if fams == {'Museo-700Italic'} else 'p')


RECSTART = re.compile(r'^(9\.\d+[a-z]?)\s+(?=[A-Z])')


class Joiner:
    """Join wrapped lines. A line-end hyphen is soft (typesetting) or real (compound): decided from the words used elsewhere in the section."""
    def __init__(self, texts):
        self.plain, self.hyph, self.log = collections.Counter(), collections.Counter(), []
        for t in texts:
            toks = t.split()
            for j, tok in enumerate(toks):
                w = re.sub(r'^[^\w]+|[^\w]+$', '', tok).lower()
                if j == len(toks) - 1 and tok.endswith('-'): continue
                if '-' in w: self.hyph[w] += 1
                elif w.isalpha(): self.plain[w] += 1

    def join(self, a, b):
        if not a: return b
        if a.endswith('-') and re.search(r'\w-$', a):
            f1 = re.search(r'(\w+)-$', a).group(1); mb = re.match(r'(\w+)', b); f2 = mb.group(1) if mb else ''
            j, h = (f1 + f2).lower(), (f1 + '-' + f2).lower()
            if h in HARD_JOIN or '/' in a.split()[-1]: keep, why = True, 'override'
            elif h in SOFT_JOIN: keep, why = False, 'override'
            elif self.plain[j] > 0: keep, why = False, 'plain'
            elif self.hyph[h] > 0: keep, why = True, 'hyph'
            elif self.plain[f1.lower()] > 0 and self.plain[f2.lower()] > 0 and len(f1) >= 3 and len(f2) >= 3: keep, why = True, 'both'
            else: keep, why = False, 'default'
            self.log.append((f1 + '-' + f2, 'keep' if keep else 'soft', why))
            return (a if keep else a[:-1]) + b
        if a[-1:] in ('/', '\u2013'): return a + b          # line broken after a slash or an en dash
        return a + ' ' + b


def build_prose():
    lines = []
    for pg in [p for p in range(1, 29) if p not in FULL_TABLE_PAGES]:
        for L in sorted(lines_for(pg), key=lambda L: (L['col'], L['top'])):
            L['text'] = norm_ws(flat(L)); L['kind'] = lkind(L)
            L['rel'] = L['left'] - (BASE[pg % 2][L['col']] if pg > 1 else 72)
            lines.append(L)
    for k, L in enumerate(lines):                      # the reference list is not loaded
        if L['kind'] == 'h' and L['text'].lower().startswith('references'): lines = lines[:k]; break
    J = Joiner([L['text'] for L in lines])
    paras, cur, sec = [], None, [None, None, None]

    def close():
        nonlocal cur
        if cur: paras.append(cur); cur = None
    for L in lines:
        t = L['text']
        if not t: continue
        if L['kind'] == 'h':
            caps = t == t.upper()
            if cur and cur['type'] == 'h' and cur['caps'] == caps and cur['pg_end'] == L['pg']:
                cur['text'] = J.join(cur['text'], t); continue
            close(); cur = dict(type='h', caps=caps, text=t, pg=L['pg'], pg_end=L['pg']); continue
        if cur and cur['type'] == 'h':
            h = cur; close()
            sec = [h['text'], None, None] if h['caps'] else [sec[0], h['text'], None]
            paras[-1]['sec'] = list(sec)
        if L['kind'] == 'h3':
            close()
            if t.lower().startswith('recommendation'): continue
            if paras and paras[-1]['type'] == 'h3' and paras[-1]['pg'] == L['pg']:
                paras[-1]['text'] = J.join(paras[-1]['text'], t); sec = [sec[0], sec[1], paras[-1]['text']]; paras[-1]['sec'] = list(sec); continue
            sec = [sec[0], sec[1], t]; paras.append(dict(type='h3', text=t, pg=L['pg'], pg_end=L['pg'], sec=list(sec))); continue
        m = RECSTART.match(t)
        if m and 'b>' in L['items'][0]['text']:
            close(); cur = dict(type='rec', rec_id=m.group(1), text=t[m.end():], pg=L['pg'], pg_end=L['pg'], sec=list(sec), rel=L['rel']); continue
        if cur and cur['type'] == 'rec':
            if abs(L['rel'] - cur['rel']) <= 3: cur['text'] = J.join(cur['text'], t); cur['pg_end'] = L['pg']; continue
            close()
        if cur and cur['type'] == 'p' and L['rel'] <= 3 and cur['sec'] == sec:
            cur['text'] = J.join(cur['text'], t); cur['pg_end'] = L['pg']; continue
        close(); cur = dict(type='p', text=t, pg=L['pg'], pg_end=L['pg'], sec=list(sec), rel=L['rel'])
    close()
    return paras, J


# ----------------------------------------------------------------------------- tables (rotated pages): pdftotext -bbox
PDFTXT = ['pdftotext', '-bbox']


def words(pg):
    out = subprocess.run(PDFTXT + ['-f', str(pg), '-l', str(pg), PDF, '-'], capture_output=True, text=True).stdout
    ws = re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', out)
    return [dict(x0=float(a), y0=float(b), x1=float(c), y1=float(d), t=html.unescape(e)) for a, b, c, d, e in ws]


def rot_words(pg, xmax=None, vmax=565):
    """Table text is rotated: row axis = x, column axis = -y. Header strip (y < 45) and download sidebar dropped."""
    res = []
    for w in words(pg):
        if w['t'].startswith('Downloaded') or w['x0'] < 30 or w['y0'] < 45 or w['x0'] >= vmax: continue
        if xmax and w['x0'] > xmax: continue
        res.append(dict(v=w['x0'], u0=-w['y1'], u1=-w['y0'], t=w['t']))
    return res


def lines_of(ws, tol=3.0):
    lines = []
    for w in sorted(ws, key=lambda w: (w['v'], w['u0'])):
        if lines and abs(lines[-1]['v'] - w['v']) <= tol: lines[-1]['w'].append(w)
        else: lines.append(dict(v=w['v'], w=[w]))
    for L in lines: L['w'].sort(key=lambda w: w['u0'])
    return lines


def col_of(u, bands):
    return sum(1 for b in bands if u >= b)


def parse_table(pages, bands, ref_flush, vstart, xmax=None, vfoot=None, footpage=None):
    rows, foot = [], []
    for pg in pages:
        ws = [w for w in rot_words(pg, (xmax or {}).get(pg)) if w['v'] >= vstart.get(pg, 0)]
        ls = [L for L in lines_of(ws) if not (L['w'][0]['t'] == 'Table' and L['w'][0]['u0'] < -740)]
        flush = min(L['w'][0]['u0'] for L in ls)
        bd = [b + (flush - ref_flush) for b in bands]; cur = None
        for L in ls:
            if vfoot and footpage == pg and L['v'] >= vfoot.get(pg, 10 ** 6):
                foot.append((pg, [w['t'] for w in L['w']])); continue
            cells = collections.defaultdict(list)
            for w in L['w']: cells[col_of(w['u0'], bd)].append(w['t'])
            txt = {k: ' '.join(v) for k, v in cells.items()}
            if any(v.startswith('Continued on') for v in txt.values()): continue
            if abs(L['w'][0]['u0'] - flush) <= 2.5 and col_of(L['w'][0]['u0'], bd) == 0:
                cur = dict(pg=pg, lines=[]); rows.append(cur)
            if cur is not None: cur['lines'].append(txt)
    return rows, foot


def tj(a, b):
    """Join wrapped table lines: a soft hyphen (U+00AD) is dropped, a plain hyphen is a real one."""
    if not a: return b
    if a.endswith('\u00ad'): return a[:-1] + b
    if a.endswith('-') and len(a) > 1 and a[-2].isalpha(): return a + b
    if a[-1:] in ('/', '\u2013'): return a + b
    return a + ' ' + b


def cell_items(J, line_texts):
    """Bullets start with the bullet character; other lines continue the item above."""
    items = []
    for t in line_texts:
        if t.startswith('\u2022'): items.append(t[1:].strip())
        elif items: items[-1] = tj(items[-1], t)
        else: items.append(t)
    return [re.sub(r'\bm 2\b', 'm2', x.replace('\u00ad', '')) for x in items]


def foot_text(J, foot):
    s = ''
    for pg, ts in foot:
        s = tj(s, ' '.join(ts))
    return norm_ws(s.replace('\u00ad', ''))


def caption_lines(pg, label, xmin=0):
    its = [i for i in P[pg] if i['top'] >= 68 and i['left'] >= xmin]
    start = [i for i in its if re.match(r'^(<b>)?%s' % re.escape(label), i['text']) and i['font'][0] == 12 and i['font'][1] in ('Calibri', 'Museo-700')]
    t0 = start[0]['top']
    pro = [i['top'] for i in its if i['font'][0] == 14 and i['top'] > t0]
    t1 = min(pro) if pro else 10 ** 6
    cap = [i for i in its if t0 - 2 <= i['top'] < t1 and i['font'][0] in (12, 8, 9, 10) and i['font'][1] in ('Calibri', 'STIX', 'Museo-700', 'MyriadPro', 'TeX_CM_Roman') and i['font'][2] != RED]
    lines = []
    for i in sorted(cap, key=lambda i: (i['top'] + i['h'] / 2, i['left'])):
        cy = i['top'] + i['h'] / 2
        for L in reversed(lines[-2:]):
            if abs(L['cy'] - cy) <= 7: L['items'].append(i); break
        else: lines.append(dict(cy=cy, items=[i]))
    out = []
    for L in lines:
        L['items'].sort(key=lambda i: i['left']); out.append(norm_ws(flat(L)))
    return out


def caption(J, pg, label, xmin=0):
    s = ''
    for t in caption_lines(pg, label, xmin): s = J.join(s, t)
    return re.sub(r'\bm 2\b', 'm2', s).replace('\u00ad', '')


# ----------------------------------------------------------------------------- build
def main():
    paras, J = build_prose()
    items = []

    def add(kind, key, text, pg, **attrs):
        items.append(dict(key=key, kind=kind, text=text, pdf_page=pg, page=page_label(pg), attrs=attrs))

    # preface (ADA boilerplate paragraph on the first page)
    n = 0
    for p in paras:
        if p['type'] == 'rec':
            graded = p['text']; grades = re.findall(r'\u27e6(\w)\u27e7', graded)
            clean = norm_ws(re.sub(r'\s*\u27e6\w\u27e7', '', graded))
            marked = norm_ws(re.sub(r'\u27e6(\w)\u27e7', r'[Grade \1]', graded))
            add('recommendation', 'rec:' + p['rec_id'], clean, p['pg'], rec_id=p['rec_id'], grade='/'.join(grades), grades=grades,
                text_with_grades=marked, page_end=page_label(p['pg_end']), section=[x for x in p['sec'] if x])
        elif p['type'] == 'p':
            n += 1
            add('preface' if p['pg'] == 1 and not p['sec'][0] else 'prose', 'p:%03d' % n, p['text'], p['pg'],
                page_end=page_label(p['pg_end']), section=[x for x in p['sec'] if x])

    # Table 9.1 (pages 3-4)
    b1 = [-635, -508, -372, -236]
    cols1 = ['Plans', 'Timing and distribution', 'Advantages', 'Disadvantages', 'Dose adjustments']
    rows1, foot1 = parse_table([3, 4], b1, -749, {3: 75, 4: 85}, xmax={3: None, 4: 380}, vfoot={4: 300}, footpage=4)
    group = None; k = 0
    for r in rows1:
        first = r['lines'][0]
        if len(r['lines']) == 1 and all(first.get(c, '-') == '-' for c in range(2, 5)) and any('-' in first.get(c, '').split() for c in range(1, 5)):
            group = norm_ws(' '.join(t for c in (0, 1) for t in first.get(c, '').split() if t != '-')); continue
        k += 1
        cells = {cols1[c]: cell_items(J, [l[c] for l in r['lines'] if c in l and l[c] != '-']) for c in range(5)}
        name = ' '.join(cells['Plans'])
        text = 'Table 9.1, %s. ' % group + 'Plan: %s. ' % name + ' '.join('%s: %s.' % (c, '; '.join(cells[c])) for c in cols1[1:] if cells[c])
        add('table_row', 't9.1:%02d' % k, norm_ws(text), r['pg'], table='9.1', group=group, row=name, cells=cells)
    add('table_caption', 't9.1:caption', 'Table 9.1\u2014Examples of subcutaneous insulin treatment plans', 3, table='9.1')
    add('table_note', 't9.1:note', foot_text(J, foot1), 4, table='9.1')

    # Table 9.2 (pages 10-13)
    b2 = [-700, -639, -586, -534, -482, -428, -376, -306, -262, -205, -168]
    cols2 = ['Drug class', 'Efficacy', 'Hypoglycemia', 'Weight change', 'Effects on cardiovascular outcomes: MACE', 'Effects on cardiovascular outcomes: HF',
             'Effects on kidney outcomes: progression of CKD', 'Dosing and use considerations', 'Effects on MASH outcomes', 'Route of administration', 'Cost', 'Clinical considerations']
    rows2, foot2 = parse_table([10, 11, 12, 13], b2, -754, {10: 138, 11: 118, 12: 170, 13: 118}, vfoot={13: 482}, footpage=13)
    for k, r in enumerate(rows2, 1):
        cells = {cols2[c]: cell_items(J, [l[c] for l in r['lines'] if c in l]) for c in range(12)}
        name = ' '.join(cells['Drug class'])
        text = 'Table 9.2, %s. ' % name + ' '.join('%s: %s.' % (c, '; '.join(cells[c])) for c in cols2[1:] if cells[c])
        add('table_row', 't9.2:%02d' % k, norm_ws(text), r['pg'], table='9.2', row=name, cells=cells)
    add('table_caption', 't9.2:caption', 'Table 9.2\u2014Medications for lowering glucose: summary of characteristics', 10, table='9.2')
    add('table_note', 't9.2:note', foot_text(J, foot2), 13, table='9.2')

    # Table 9.3 (page 19): small, four rows; text from the PDF text layer by position
    t93 = [('A1C <7.0% (<53 mmol/mol) (or average FPG <130 mg/dL [<7.2 mmol/L])', '20%', '50%'),
           ('A1C 7.1\u20138.0% (54\u201364 mmol/mol) (or average FPG 130\u2013200 mg/dL [7.2\u201311.1 mmol/L)', '10\u201320%', '25%'),
           ('A1C >8.0% (>64 mmol/mol) (or average FPG >200 mg/dL [>11.1 mmol/L]) with glycemic variability, impaired awareness of hypoglycemia, or severe hypoglycemic events', '10%', '25%'),
           ('A1C >8.0% (>64 mmol/mol) (or average FPG >200 mg/dL [>11.1 mmol/L]) without glycemic variability, impaired awareness of hypoglycemia, or severe hypoglycemic events', 'No adjustment', '10\u201320%')]
    for k, (c0, basal, bolus) in enumerate(t93, 1):
        add('table_row', 't9.3:%02d' % k, 'Table 9.3, %s. Basal dose reduction: %s. Bolus dose reduction: %s.' % (c0, basal, bolus), 19, table='9.3',
            row=c0, cells={'Glycemic management or characteristics at baseline': c0, 'Basal dose reduction': basal, 'Bolus dose reduction': bolus})
    add('table_caption', 't9.3:caption', 'Table 9.3\u2014Recommendations for empiric basal and bolus insulin dose reductions during GLP-1 RA\u2013based therapy initiation', 19, table='9.3')
    add('table_note', 't9.3:note', 'FPG, fasting plasma glucose; GLP-1 RA, glucagon-like peptide-1 receptor agonist. Adapted with permission from Van Dril et al. (229).', 19, table='9.3')

    # Figures: captions from the PDF text layer, boxes from s9_figures.json
    for f in json.load(open(os.path.join(HERE, 's9_figures.json'))):
        fid = f['figure']
        add('figure_caption', 'f%s:caption' % fid, caption(J, f['pdf_page'], 'Figure ' + fid), f['pdf_page'], figure=fid)
        for nd in f['nodes']:
            add('figure_node', 'f%s:%s' % (fid, nd['key']), 'Figure %s, %s: %s' % (fid, nd['label'], nd['text']), f['pdf_page'], figure=fid, node=nd['key'], label=nd['label'])
        if f['flows']:
            names = {nd['key']: nd['label'] for nd in f['nodes']}
            add('figure_flow', 'f%s:flow' % fid, 'Figure %s, arrows: ' % fid + '; '.join('%s \u2192 %s%s' % (a['src'], a['dst'], ' (%s)' % a['note'] if a['note'] else '') for a in f['flows']) + '.',
                f['pdf_page'], figure=fid, flows=f['flows'])
    for it in items:
        for a, b in TEXT_FIXES.items(): it['text'] = it['text'].replace(a, b)
        it['text'] = norm_ws(it['text'])
        if it['kind'] == 'recommendation':
            it['text'] = norm_ws(re.sub(r'\.\s*(,\s*)+(?=\()', ' ', it['text']))   # 9.27a: grade letters between commas
    json.dump(dict(source='ADA Standards of Care in Diabetes\u20142027, Section 9. Pharmacologic Approaches to Glycemic Treatment', citation='Diabetes Care 2027;50(Suppl. 1):S209\u2013S246',
                   doi='10.2337/dc27-S009', pages='S209-S246', pdf_pages=38, items=items, hyphen_joins=[list(j) for j in J.log]),
              open(OUT, 'w'), ensure_ascii=False, indent=1)
    c = collections.Counter(i['kind'] for i in items)
    print(dict(c), 'items', len(items), '->', OUT)


if __name__ == '__main__':
    main()
