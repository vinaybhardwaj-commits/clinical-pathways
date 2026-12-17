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

    # ------------------------------------------------------------------ v2 helpers (SNOMED CT RF2 hierarchy, LOINC panels / playbook / map-to)
    def _has(self, table):
        if not hasattr(self, '_tables'):
            self._tables = {r[0] for r in self.con.execute("select name from sqlite_master where type = 'table'")}
        return table in self._tables

    def concept(self, system, code):
        r = self.con.execute('select system, code, pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (system, str(code))).fetchone()
        return dict(r) if r else None

    def snomed_parents(self, code):
        """Direct IS-A parents: [{code, pt, tag}]."""
        if not self._has('snomed_isa'):
            return []
        return [dict(r) for r in self.con.execute("""select i.parent_code as code, c.pt, c.tag from snomed_isa i
            left join concepts c on c.system = 'SNOMED' and c.code = i.parent_code where i.child_code = ? order by i.parent_code""", (str(code),))]

    def snomed_children(self, code):
        """Direct IS-A children: [{code, pt, tag}]."""
        if not self._has('snomed_isa'):
            return []
        return [dict(r) for r in self.con.execute("""select i.child_code as code, c.pt, c.tag from snomed_isa i
            left join concepts c on c.system = 'SNOMED' and c.code = i.child_code where i.parent_code = ? order by i.child_code""", (str(code),))]

    def snomed_ancestors(self, code, max_depth=None):
        """All IS-A ancestors (transitive closure), breadth-first: [{code, pt, tag, depth}] (depth 1 = direct parent)."""
        if not self._has('snomed_isa'):
            return []
        seen, out, frontier, depth = {str(code)}, [], [str(code)], 0
        while frontier and (max_depth is None or depth < max_depth):
            depth += 1; nxt = []
            for ch in frontier:
                for p in self.con.execute('select parent_code from snomed_isa where child_code = ? order by parent_code', (ch,)):
                    if p[0] not in seen:
                        seen.add(p[0]); nxt.append(p[0])
                        c = self.concept('SNOMED', p[0]) or {}
                        out.append({'code': p[0], 'pt': c.get('pt'), 'tag': c.get('tag'), 'depth': depth})
            frontier = nxt
        return out

    def snomed_descendants(self, code):
        """All IS-A descendants (transitive closure): [{code, pt, tag, depth}]."""
        if not self._has('snomed_isa'):
            return []
        seen, out, frontier, depth = {str(code)}, [], [str(code)], 0
        while frontier:
            depth += 1; nxt = []
            for p in frontier:
                for ch in self.con.execute('select child_code from snomed_isa where parent_code = ? order by child_code', (p,)):
                    if ch[0] not in seen:
                        seen.add(ch[0]); nxt.append(ch[0])
                        c = self.concept('SNOMED', ch[0]) or {}
                        out.append({'code': ch[0], 'pt': c.get('pt'), 'tag': c.get('tag'), 'depth': depth})
            frontier = nxt
        return out

    def snomed_is_a(self, code, ancestor):
        return str(code) == str(ancestor) or any(a['code'] == str(ancestor) for a in self.snomed_ancestors(code))

    def snomed_definition(self, code):
        if not self._has('snomed_definitions'):
            return []
        return [r[0] for r in self.con.execute('select definition from snomed_definitions where code = ?', (str(code),))]

    def snomed_attributes(self, code, type_id=None):
        """Defining attribute relationships: [{type_id, destination_code, destination_pt, relationship_group}]."""
        if not self._has('snomed_relationships'):
            return []
        q = """select r.type_id, r.destination_code, c.pt as destination_pt, r.relationship_group from snomed_relationships r
               left join concepts c on c.system = 'SNOMED' and c.code = r.destination_code where r.source_code = ?"""
        args = [str(code)]
        if type_id:
            q += ' and r.type_id = ?'; args.append(str(type_id))
        return [dict(r) for r in self.con.execute(q + ' order by r.relationship_group, r.type_id', args)]

    def loinc_details(self, loinc):
        if not self._has('loinc_details'):
            return None
        r = self.con.execute('select * from loinc_details where loinc = ?', (str(loinc),)).fetchone()
        return dict(r) if r else None

    def loinc_panel_members(self, loinc, recursive=False):
        """Members of a LOINC panel/form (the panel's own self-row excluded): [{loinc, loinc_name, sequence, parent_loinc, observation_required}]."""
        if not self._has('loinc_panels'):
            return []
        def direct(p):
            # A panel LOINC can appear under several ParentId instances; keep each member code once.
            rows = [dict(r) for r in self.con.execute("""select loinc, loinc_name, sequence, parent_loinc, observation_required from loinc_panels
                where parent_loinc = ? and loinc <> parent_loinc order by cast(sequence as integer), loinc""", (p,))]
            seen, out = set(), []
            for r in rows:
                if r['loinc'] not in seen:
                    seen.add(r['loinc']); out.append(r)
            return out
        out = direct(str(loinc))
        if recursive:
            seen, i = {str(loinc)}, 0
            while i < len(out):
                m = out[i]; i += 1
                if m['loinc'] in seen:
                    continue
                seen.add(m['loinc']); out += direct(m['loinc'])
        return out

    def loinc_panels_containing(self, loinc):
        if not self._has('loinc_panels'):
            return []
        return [dict(r) for r in self.con.execute("""select distinct parent_loinc, parent_name from loinc_panels
            where loinc = ? and parent_loinc <> loinc order by parent_loinc""", (str(loinc),))]

    def loinc_radiology_parts(self, loinc):
        """RSNA Radiology Playbook parts for a LOINC radiology code: [{part_type_name, part_name, part_number, rid, preferred_name, rpid, ...}]."""
        if not self._has('loinc_radiology_playbook'):
            return []
        return [dict(r) for r in self.con.execute('select * from loinc_radiology_playbook where loinc = ? order by part_sequence_order, part_type_name', (str(loinc),))]

    def loinc_replacement(self, loinc):
        """MapTo replacements for a deprecated/discouraged LOINC: [{map_to, comment, pt}]."""
        if not self._has('loinc_map_to'):
            return []
        return [dict(r) for r in self.con.execute("""select m.map_to, m.comment, c.pt from loinc_map_to m
            left join concepts c on c.system = 'LOINC' and c.code = m.map_to where m.loinc = ?""", (str(loinc),))]
