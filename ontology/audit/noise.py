import pandas as pd, re, json
d=pd.read_csv('/workspace/clinical-pathways/ontology/audit/mention_bindings.csv.gz', dtype=str)
d['norm']=d.mention_text.str.lower().str.strip().str.replace(r'\s+',' ',regex=True)
d['st']=d.status.fillna('unbound')
n=d.norm; tag=d.semantic_tag.fillna(''); pt=d.preferred_term.fillna('').str.lower()
rules = collections = {}
# Tier 1: high-confidence programmatic / non-clinical noise -> reject or exclude from concept index
T1_exact = ['training','train','trained','retraining','refresher training','staff training','health worker training','healthcare worker training',
 'supervision','supervisory visit','supervisory visits','supportive supervision','storage','store','reporting','reports','report',
 'documentation','record keeping','record-keeping','data collection','data','implementation','implement','supply','supplies','supply chain',
 'procurement','stock','stock-outs','stockouts','logistics','transport','transportation','dissemination','funding','budget','costs','cost',
 'policy','policies','quality assurance','quality improvement','audit','stakeholders','governance','leadership','capacity building',
 'mentoring','mentorship','advocacy','research','meetings','meeting','workforce','programmes','programme','programs','program',
 'health services','services','service','support services','linkage','staff']
rules['T1a_bare_programmatic_exact'] = n.isin(T1_exact)
staff_tr = n.str.contains(r'(?:staff|health[- ]?care workers?|health workers?|hcws?|providers?|personnel|lay providers?|community health workers?|managers?|supervisors?|contact supervisors?).*(?:train\w*|supervis\w*|mentor\w*)|(?:train\w*|supervis\w*|mentor\w*).*(?:staff|health[- ]?care workers?|health workers?|hcws?|providers?|personnel|lay providers?|community health workers?|managers?)', regex=True)
rules['T1b_staff_training_supervision_phrases'] = staff_tr & ~rules['T1a_bare_programmatic_exact']
rules['T1c_concept_functional_training_staff'] = pt.eq('functional training') & ~n.str.contains(r'pelvic|exercise|muscle|balance|strength|fitness|gait|bladder|bowel|cognitive|memory|physical|resistance|rehab|walking|breathing|toilet|speech|vocational', regex=True)
rules['T1d_guideline_document_reference'] = n.str.contains(r'\b(?:guidelines?|guidance)\b', regex=True)
rules['T1e_concept_metadata_supplier'] = tag.isin(['foundation metadata concept','supplier'])
# Tier 2: generic but sometimes meaningful -> flag / down-weight, context decides
T2_exact = ['support','supportive','monitoring','monitor','monitored','observation','observe','follow-up','follow up','review','assessment',
 'evaluation','testing','management','information','education','communication','communications','community','awareness','negative','positive']
rules['T2a_bare_generic_exact'] = n.isin(T2_exact)
rules['T2b_bare_treatment_therapy_intervention'] = n.isin(['treatment','therapy','treatments','intervention','interventions','care'])
rules['T2c_mention_type_other'] = d.mention_type.eq('other')
rules['T2d_concept_umbrella_support_therapy_evaluation_general'] = pt.isin(['support','therapy','evaluation procedure','general treatment','preventive procedure'])
rules['T2e_concept_occupation_environment_social_record'] = tag.isin(['occupation','environment','social concept','record artifact','geographic location'])
