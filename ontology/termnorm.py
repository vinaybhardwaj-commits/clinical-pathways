"""Shared normalisation keys for the local terminology index and the linker."""
import re, unicodedata
SPELL = [(r'haem', 'hem'), (r'anaem', 'anem'), (r'aemia', 'emia'), (r'oesoph', 'esoph'), (r'\boedem', 'edem'), (r'paed', 'ped'),
         (r'oestr', 'estr'), (r'faec', 'fec'), (r'diarrhoea', 'diarrhea'), (r'isation', 'ization'), (r'ise\b', 'ize'),
         (r'tumour', 'tumor'), (r'colour', 'color'), (r'behaviour', 'behavior'), (r'aetiol', 'etiol'), (r'leukaem', 'leukem'),
         (r'gynaec', 'gynec'), (r'orthopaed', 'orthoped'), (r'caesar', 'cesar'), (r'foetal', 'fetal'), (r'\bfoetus', 'fetus'),
         (r'sulph', 'sulf'), (r'aluminium', 'aluminum'), (r'litre', 'liter'), (r'centre', 'center'), (r'fibre', 'fiber'),
         (r'ischaem', 'ischem'), (r'oesophag', 'esophag'), (r'dyspnoea', 'dyspnea'), (r'apnoea', 'apnea'), (r'manoeuv', 'maneuv'),
         (r'paracetamol', 'acetaminophen'), (r'adrenaline', 'epinephrine'), (r'noradrenaline', 'norepinephrine'),
         (r'frusemide', 'furosemide'), (r'salbutamol', 'albuterol'), (r'lignocaine', 'lidocaine'), (r'x ray', 'xray'), (r'x-ray', 'xray')]
SPELL = [(re.compile(a), b) for a, b in SPELL]
TAG = re.compile(r'\s*\(([a-z /\-]+)\)\s*$')

def strip_tag(fsn):
    m = TAG.search(fsn or '')
    return (fsn[:m.start()], m.group(1)) if m else (fsn, None)

def norm(t):
    t = unicodedata.normalize('NFKD', t or '').encode('ascii', 'ignore').decode().lower()
    t = t.replace('&', ' and ')
    t = re.sub(r'[^a-z0-9+]+', ' ', t).strip()
    for a, b in SPELL:
        t = a.sub(b, t)
    return ' '.join(t.split())

def stem(w):
    if len(w) > 4 and w.endswith('ies'):
        return w[:-3] + 'y'
    if len(w) > 3 and w.endswith('s') and not w.endswith(('ss', 'us', 'is')):
        return w[:-1]
    return w

def compact(t):
    """Order-sensitive key without spaces and plural endings: 'snake bites' == 'snakebite'."""
    return ''.join(stem(w) for w in norm(t).split())
