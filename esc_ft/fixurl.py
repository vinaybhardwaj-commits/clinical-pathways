import json,sys
sys.path.insert(0,'/workspace/clinical-pathways')
from db import q
for u,p in json.load(open('esc_ft/stable.json')).items():
    q("update pathways set pdf_url=$2, extra=extra||jsonb_build_object('pdf_source','Oxford Academic (EHJ) via Firecrawl') where url=$1 and pdf_url like '%silverchair%'",[u,p])
print('fixed')
