"""v0.6.0 integrity checks for kg (orphans, primary uniqueness, status sanity)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import db

CHECKS = {
    'mention_concepts_orphan_mention': "select count(*) n from kg.mention_concepts mc left join kg.mentions m using (mention_id) where m.mention_id is null",
    'mention_concepts_orphan_concept': "select count(*) n from kg.mention_concepts mc left join kg.concepts c using (concept_id) where c.concept_id is null",
    'relations_orphan_endpoint': "select count(*) n from kg.concept_relations r left join kg.concepts a on a.concept_id = r.from_concept left join kg.concepts b on b.concept_id = r.to_concept where a.concept_id is null or b.concept_id is null",
    'synonyms_orphan': "select count(*) n from kg.concept_synonyms s left join kg.concepts c using (concept_id) where c.concept_id is null",
    'status_log_orphan': "select count(*) n from kg.binding_status_log l left join kg.mentions m using (mention_id) where m.mention_id is null",
    'mentions_orphan_unit': "select count(*) n from kg.mentions m left join kg.units u using (unit_id) where u.unit_id is null",
    'mentions_with_gt1_primary': "select count(*) n from (select mention_id from kg.mention_concepts where is_primary group by 1 having count(*) > 1) x",
    'mentions_with_gt1_accepted': "select count(*) n from (select mention_id from kg.mention_concepts where status = 'accepted' group by 1 having count(*) > 1) x",
    'rejected_rows_marked_primary': "select count(*) n from kg.mention_concepts where is_primary and status = 'rejected'",
    'accepted_rows_not_primary': "select count(*) n from kg.mention_concepts where status = 'accepted' and not is_primary",
    'self_loop_relations': "select count(*) n from kg.concept_relations where from_concept = to_concept",
    'concepts_unknown_system': "select count(*) n from kg.concepts c left join kg.concept_systems s using (system) where s.system is null",
}

def main():
    out = {k: int(db.rows(q)[0]['n']) for k, q in CHECKS.items()}
    print(json.dumps(out, indent=1))
    return out

if __name__ == '__main__':
    r = main()
    json.dump(r, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kg_enrich_v060', 'integrity.json'), 'w'), indent=1)
