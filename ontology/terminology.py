"""Lookup API over ontology/terminology.db: exact, compact, abbreviation-expanded and FTS candidates."""
import json, os, re, sqlite3, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from termnorm import norm, compact

GENERIC_TAIL = {'agent', 'agents', 'therapy', 'drug', 'drugs', 'medication', 'treatment', 'test', 'testing', 'level', 'levels'}
KIND_RANK = {'preferred': 0, 'fsn': 1, 'synonym': 2, 'component': 3, 'short': 4, 'consumer': 4, 'brand': 2}
TYPE_SYSTEMS = {'drug': ['RXNORM', 'SNOMED'], 'lab': ['LOINC', 'SNOMED'], 'test': ['SNOMED', 'LOINC'],
                'condition': ['SNOMED', 'ICD10CM'], 'finding': ['SNOMED', 'ICD10CM'], 'procedure': ['SNOMED'],
                'imaging': ['SNOMED'], 'anatomy': ['SNOMED'], 'organism': ['SNOMED']}
TAG_PREF = {'drug': {'substance', 'product', 'medicinal product', 'ingredient', 'brand name', 'precise ingredient', 'multiple ingredients'},
            'condition': {'disorder', 'finding', 'morphologic abnormality', 'billable', 'category'},
            'finding': {'finding', 'disorder', 'observable entity'},
            'procedure': {'procedure', 'regime/therapy'}, 'imaging': {'procedure'}, 'test': {'procedure', 'observable entity'},
            'lab': {'procedure', 'observable entity'}}

class Index:
    def __init__(self, path=os.path.join(HERE, 'terminology.db')):
        self.con = sqlite3.connect(path); self.con.row_factory = sqlite3.Row
        self.abbr = {r['abbr_norm']: dict(r) for r in self.con.execute('select * from abbreviations')}

    def _rows(self, where, arg, per_system=6):
        r = self.con.execute(f"""select c.cid, c.system, c.code, c.pt, c.tag, c.tty, c.active, t.term, t.kind
            from terms t join concepts c on c.cid = t.cid where {where}
            order by case t.kind when 'preferred' then 0 when 'fsn' then 1 when 'synonym' then 2 when 'brand' then 2 else 3 end,
                     length(c.pt) limit 400""", (arg,)).fetchall()
        cnt, out = {}, []
        for x in r:
            cnt[x['system']] = cnt.get(x['system'], 0) + 1
            if cnt[x['system']] <= per_system:
                out.append(x)
        return out

    def expand_abbr(self, text):
        k = text.strip().lower()
        if k in self.abbr:
            e = self.abbr[k]['expansion']
            return self.expand_tokens(e) or e
        return None

    def expand_tokens(self, text):
        out, changed = [], False
        for tok in re.split(r'(\s+|/)', text):
            k = tok.strip().lower().strip('.,;:()')
            if k and k in self.abbr and (tok.isupper() or any(ch.isdigit() for ch in tok) or k in ('iv', 'im', 'sc')):
                out.append(self.abbr[k]['expansion']); changed = True
            else:
                out.append(tok)
        return ''.join(out) if changed else None

    def alias(self, text):
        n = norm(text)
        if not n:
            return []
        r = self.con.execute("""select c.cid, c.system, c.code, c.pt, c.tag, c.tty, c.active, a.alias as term, a.exactness as kind
            from aliases a join concepts c on c.cid = a.cid where a.norm = ? or a.compact = ?""", (n, compact(text))).fetchall()
        return [dict(self._fmt(x, 'alias_exact' if x['kind'] == 'equivalent' else 'alias_approx'), kind='preferred') for x in r]

    def exact(self, text):
        n = norm(text)
        if not n:
            return []
        r = self._rows('t.norm = ?', n)
        if not r:
            r = self._rows('t.compact = ?', compact(text))
        return [self._fmt(x, 'exact') for x in r]

    def fts(self, text, limit=25, mode='and'):
        toks = [t for t in norm(text).split() if len(t) > 1]
        if not toks:
            return []
        qy = (' OR ' if mode == 'or' else ' ').join('"%s"' % t for t in toks)
        try:
            r = self.con.execute(f"""select c.cid, c.system, c.code, c.pt, c.tag, c.tty, c.active, t.term, t.kind, bm25(terms_fts) s
                from terms_fts f join terms t on t.rowid = f.rowid join concepts c on c.cid = t.cid
                where terms_fts match ? order by length(t.norm), s limit {limit}""", (qy,)).fetchall()
        except sqlite3.OperationalError:
            return []
        return [self._fmt(x, 'fts') for x in r]

    def _fmt(self, x, how):
        return {'system': x['system'], 'code': x['code'], 'pt': x['pt'], 'tag': x['tag'], 'matched': x['term'],
                'kind': x['kind'], 'active': x['active'], 'how': how}

    def candidates(self, text, mtype=None, k=12):
        seen, out = set(), []
        def push(lst, how):
            for c in lst:
                key = (c['system'], c['code'])
                if key in seen or not c['active']:
                    continue
                seen.add(key); c = dict(c); c['how'] = how; out.append(c)
        exp = self.expand_abbr(text) or self.expand_tokens(text)
        for t in [text] + ([exp] if exp else []):
            for c in self.alias(t):
                push([c], c['how'])
        push(self.exact(text), 'exact')
        if exp:
            push(self.exact(exp), 'abbr_exact')
        base = exp or text
        toks = norm(base).split()
        if len(toks) > 1 and toks[-1] in GENERIC_TAIL:
            push(self.exact(' '.join(toks[:-1])), 'sub_exact')
        push(self.fts(base, 40), 'fts')
        if exp:
            push(self.fts(text), 'fts')
        if len(out) < k:
            for i in range(1, len(toks)):
                push(self.exact(' '.join(toks[i:])), 'sub_exact')
            push(self.fts(base, 25, 'or'), 'fts_or')
        qn = len(toks) or 1
        sys_pref = TYPE_SYSTEMS.get(mtype or '', [])
        tag_pref = TAG_PREF.get(mtype or '', set())
        def score(c):
            s = {'alias_exact': -1, 'exact': 0, 'abbr_exact': 1, 'alias_approx': 2, 'sub_exact': 3, 'fts': 4, 'fts_or': 6}[c['how']]
            if c['how'] in ('fts', 'fts_or', 'sub_exact'):
                s += 0.3 * abs(len(norm(c['matched']).split()) - qn)
            s += 0 if not sys_pref else (sys_pref.index(c['system']) * 0.5 if c['system'] in sys_pref else 2)
            s += 0 if (not tag_pref or (c['tag'] or '') in tag_pref) else 1
            s += KIND_RANK.get(c['kind'], 3) * 0.1
            return s
        out.sort(key=score)
        return out[:k], exp
