#!/usr/bin/env python3
"""Apply the 17 Dec 2026 review of needs_review bindings on Even lines (Fable 5.1 reviewer lane,
decisions in code_review_17dec.tsv) to kg.mention_concepts as binding run even-code-review-17dec.

accept      -> status accepted, is_primary true
reject_all  -> status rejected, is_primary false
unsure      -> unchanged
Only rows still in needs_review are touched, so a second run changes nothing.
Writes one SQL transaction to stdout; pipe it to psql:  python3 apply_code_review.py | psql "$DATABASE_URL" -v ON_ERROR_STOP=1
"""
import csv, os, sys
here = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(here, 'code_review_17dec.tsv')), delimiter='\t'))
q = lambda s: "'" + s.replace("'", "''") + "'"
out = ["begin;",
"""create temp table cr(mention_id bigint, concept_id bigint, decision text, reason text) on commit drop;"""]
vals = []
for r in rows:
    if r['decision'] not in ('accept', 'reject_all'): continue
    cid = r['concept_id'] or 'null'
    vals.append(f"({int(r['mention_id'])},{cid},{q(r['decision'])},{q(r['reason'])})")
for i in range(0, len(vals), 500):
    out.append("insert into cr values " + ",".join(vals[i:i+500]) + ";")
out.append("""
with todo as (select count(*) n from cr join kg.mention_concepts mc using (mention_id) where mc.status='needs_review'
              and (cr.concept_id is null or mc.concept_id=cr.concept_id))
insert into kg.binding_runs (started_at, ended_at, mention_model, linker, params, cost_usd, notes)
select now(), now(), 'none (review)', 'even-code-review-17dec: claude-fable-5-1 review of needs_review bindings on EVEN units',
       '{"tag":"even-code-review-17dec","script":"even/protocols/apply_code_review.py","decisions":"even/protocols/code_review_17dec.tsv"}'::jsonb, 0,
       'even-code-review-17dec' from todo where n > 0;
create temp table run on commit drop as select max(run_id) id from kg.binding_runs where notes='even-code-review-17dec';
create temp table hit on commit drop as
  select mc.mention_id, mc.concept_id, cr.decision, cr.reason from cr join kg.mention_concepts mc using (mention_id)
  where mc.status='needs_review' and (cr.concept_id is null or mc.concept_id=cr.concept_id);
insert into kg.binding_status_log (run_id, mention_id, concept_id, old_concept_id, old_status, new_status, rule, note)
  select (select id from run), mention_id, concept_id, concept_id, 'needs_review',
         case when decision='accept' then 'accepted' else 'rejected' end, 'even_code_review', reason from hit;
update kg.mention_concepts mc set status = case when h.decision='accept' then 'accepted' else 'rejected' end,
       is_primary = (h.decision='accept')
  from hit h where mc.mention_id=h.mention_id and mc.concept_id=h.concept_id;
select decision, count(*) from hit group by 1;
commit;""")
print("\n".join(out))
