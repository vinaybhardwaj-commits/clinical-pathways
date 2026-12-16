import sys
sys.path.insert(0,'/workspace/clinical-pathways')
from db import rows
r=rows("""select count(*) n, count(full_text) ft, count(r2_key) r2, count(*) filter (where pdf_url like '%silverchair%') signed,
 count(*) filter (where extra ? 'licence_note' or extra ? 'private_use_only' or extra ? 'reason' or extra ? 'catalogue_only') lic,
 min(length(full_text)) minlen, count(*) filter (where (extra->>'full_text_truncated')::boolean) trunc,
 count(*) filter (where search is not null) srch from pathways where source_id=6""")
print(r)
for x in rows("select title from pathways where source_id=6 and (full_text is null or r2_key is null)"): print('MISSING',x)
PY=1
