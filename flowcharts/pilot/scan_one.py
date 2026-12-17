import sys, os, json, re, subprocess, tempfile
key = sys.argv[1]  # e.g. icmr/foo.pdf
src, name = key.split('/', 1)
out = '/workspace/clinical-pathways/pilot/scan/%s__%s.json' % (src, name[:-4])
if os.path.exists(out): sys.exit(0)
RC = '/home/box/.config/tailnet-box/rclone.conf'
td = tempfile.mkdtemp(dir='/workspace/clinical-pathways/pilot/tmp')
pdf = os.path.join(td, 'a.pdf')
try:
    subprocess.run(['rclone', '--config', RC, 'copyto', 'box:tailnet-box/projects/clinical-pathways/' + key, pdf], check=True, timeout=600)
    t = subprocess.run(['pdftotext', '-enc', 'UTF-8', pdf, '-'], capture_output=True, timeout=600).stdout.decode('utf8', 'replace')
    pages = t.split('\f')
    if pages and not pages[-1].strip(): pages = pages[:-1]
    feats = []
    for i, p in enumerate(pages):
        lines = [l.strip() for l in p.split('\n') if l.strip()]
        words = len(p.split())
        short = sum(1 for l in lines if len(l.split()) <= 5)
        low = p.lower()
        feats.append(dict(page=i + 1, words=words, lines=len(lines), shortfrac=round(short / max(1, len(lines)), 2),
            yn=len(re.findall(r'\b(yes|no)\b', low)),
            cue=len(re.findall(r'algorithm|flow ?chart|flow diagram|pathway|decision tree|central illustration', low)),
            arrows=p.count('\u2192') + p.count('\u2193') + p.count('\u25ba'),
            head=' '.join(lines[:3])[:120]))
    json.dump(dict(key=key, n=len(pages), pages=feats), open(out, 'w'))
except Exception as e:
    json.dump(dict(key=key, err=str(e)[:200]), open(out, 'w'))
finally:
    subprocess.run(['rm', '-rf', td])
