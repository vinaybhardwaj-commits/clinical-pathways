# Flatten a Google Docs API documents.get JSON into blocks.json: (kind, namedStyle, text) per paragraph or table row.
# Usage: python3 -I even/protocols/parse_gdoc_json.py <read_doc.json>
import json,sys,collections
d=json.load(open(sys.argv[1]))['content']
tabs=d['tabs']
def walk_tabs(ts):
    for t in ts:
        yield t
        yield from walk_tabs(t.get('childTabs',[]))
out=[]  # (kind, style, text)
def ptext(p):
    s=''.join(e.get('textRun',{}).get('content','') for e in p.get('elements',[]))
    return s.replace('\u000b','\n').strip()
def content(c):
    for el in c:
        if 'paragraph' in el:
            p=el['paragraph']; st=p.get('paragraphStyle',{}).get('namedStyleType','')
            t=ptext(p); bullet='bullet' in p
            if t: out.append(('p',st,('- ' if bullet else '')+t))
        elif 'table' in el:
            for r in el['table']['tableRows']:
                cells=[]
                for cell in r['tableCells']:
                    cells.append(' / '.join(ptext(x['paragraph']) for x in cell['content'] if 'paragraph' in x and ptext(x['paragraph'])))
                if any(cells): out.append(('row','', ' | '.join(cells)))
for t in walk_tabs(tabs):
    out.append(('tab','',t['tabProperties'].get('title','')))
    content(t['documentTab']['body']['content'])
json.dump(out,open('blocks.json','w'))
c=collections.Counter(s for k,s,_ in out); print(len(out),c)
for k,s,t in out:
    if k=='tab' or s.startswith('HEADING_1') or s=='TITLE': print(k,s,t[:90])
