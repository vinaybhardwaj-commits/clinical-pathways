import sys, os, json, re, subprocess, tempfile, warnings
warnings.filterwarnings('ignore')
import pymupdf
key = sys.argv[1]
src, name = key.split('/', 1)
out = '/workspace/clinical-pathways/pilot/scan2/%s__%s.json' % (src, name[:-4])
if os.path.exists(out): sys.exit(0)
RC = '/home/box/.config/tailnet-box/rclone.conf'
td = tempfile.mkdtemp(dir='/workspace/clinical-pathways/pilot/tmp')
pdf = os.path.join(td, 'a.pdf')
CAP = re.compile(r'(?im)^\s*(figure|fig\.|central illustration|algorithm|flow ?chart)\s*[\dA-Z]*[.:]?.{0,160}')
FLOWW = re.compile(r'(?i)algorithm|flow ?chart|flow diagram|pathway|decision|management of|approach to|diagnos')
try:
    subprocess.run(['rclone', '--config', RC, 'copyto', 'box:tailnet-box/projects/clinical-pathways/' + key, pdf], check=True, timeout=600)
    doc = pymupdf.open(pdf)
    feats = []
    for i, pg in enumerate(doc):
        t = pg.get_text()
        words = len(t.split())
        try:
            dr = pg.get_cdrawings()
            nd = len(dr); nitems = sum(len(d.get('items', [])) for d in dr)
            nrect = sum(1 for d in dr for it in d.get('items', []) if it[0] in ('re', 'qu'))
            nline = sum(1 for d in dr for it in d.get('items', []) if it[0] == 'l')
        except Exception:
            nd = nitems = nrect = nline = -1
        area = abs(pg.rect)
        imgfrac = 0.0
        try:
            for im in pg.get_image_info():
                b = pymupdf.Rect(im['bbox']); imgfrac += abs(b & pg.rect) / area
        except Exception: pass
        caps = [m.group(0).strip()[:140] for m in CAP.finditer(t)]
        flowcap = [c for c in caps if FLOWW.search(c)]
        feats.append(dict(page=i + 1, words=words, nd=nd, items=nitems, rect=nrect, line=nline, imgfrac=round(min(imgfrac, 1), 2),
                          yn=len(re.findall(r'(?i)\b(yes|no)\b', t)), flowcap=flowcap[:2], w=round(pg.rect.width), h=round(pg.rect.height)))
    json.dump(dict(key=key, n=len(doc), pages=feats), open(out, 'w'))
except Exception as e:
    json.dump(dict(key=key, err=str(e)[:200]), open(out, 'w'))
finally:
    subprocess.run(['rm', '-rf', td])
