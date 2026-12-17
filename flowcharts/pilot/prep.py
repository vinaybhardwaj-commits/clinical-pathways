# render candidate pages to hi-res JPEGs (max side 2400), stream PDFs, delete after
import sys, os, json, subprocess, tempfile, warnings
warnings.filterwarnings('ignore')
import pymupdf
from concurrent.futures import ThreadPoolExecutor
RC = '/home/box/.config/tailnet-box/rclone.conf'
P = '/workspace/clinical-pathways/pilot'
cands = json.load(open(sys.argv[1]))
bykey = {}
for c in cands: bykey.setdefault(c['key'], []).append(c['page'])
os.makedirs(P + '/imgs', exist_ok=True)
def one(key):
    td = tempfile.mkdtemp(dir=P + '/tmp'); pdf = td + '/a.pdf'
    try:
        subprocess.run(['rclone', '--config', RC, 'copyto', 'box:tailnet-box/projects/clinical-pathways/' + key, pdf], check=True, timeout=600)
        doc = pymupdf.open(pdf)
        for pn in bykey[key]:
            out = '%s/imgs/%s__p%03d.jpg' % (P, key.replace('/', '__')[:-4], pn)
            if os.path.exists(out): continue
            pg = doc[pn - 1]; z = 2400 / max(pg.rect.width, pg.rect.height)
            pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
            pix.save(out, jpg_quality=85)
        return key, 'ok'
    except Exception as e:
        return key, 'ERR ' + str(e)[:150]
    finally:
        subprocess.run(['rm', '-rf', td])
with ThreadPoolExecutor(10) as ex:
    for k, s in ex.map(one, list(bykey)):
        if s != 'ok': print(k, s)
print('done', len(os.listdir(P + '/imgs')))
