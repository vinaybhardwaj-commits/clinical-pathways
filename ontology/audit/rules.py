import pandas as pd, re
d=pd.read_csv('/workspace/clinical-pathways/ontology/audit/mention_bindings.csv.gz', dtype=str)
d['norm']=d.mention_text.str.lower().str.strip().str.replace(r'\s+',' ',regex=True)
d['st']=d.status.fillna('unbound')
n=d.norm
tag=d.semantic_tag.fillna('')
pt=d.preferred_term.fillna('').str.lower()
R = {}
# A: bare programmatic / non-clinical single words or phrases (exact normalized match)
A = ['training','train','trained','retraining','refresher training','staff training','health worker training','healthcare worker training',
     'support','supportive','support services','supervision','supervisory visit','supervisory visits','supportive supervision',
     'storage','store','reporting','report','reports','documentation','record keeping','record-keeping','data collection','data',
     'monitoring','monitor','monitored','implementation','implement','supply','supplies','supply chain','procurement','stock','stock-outs','stockouts',
     'logistics','transport','transportation','communication','communications','dissemination','funding','budget','costs','cost','policy','policies',
     'planning','coordination','management','quality assurance','quality improvement','audit','evaluation','staff','workforce','capacity building',
     'mentoring','mentorship','awareness','advocacy','stakeholders','governance','leadership','services','service','health services',
     'information','education','community','programme','program','programmes','programs','meeting','meetings','team','teams','research','linkage',
     'review','follow-up','follow up','observation','observe','assessment','evaluation','testing','negative','positive']
R['A_bare_programmatic_or_generic_exact'] = n.isin(A)
# A2: programmatic phrases containing staff/provider training, supervision, data/reporting
R['A2_staff_training_or_supervision_phrases'] = n.str.contains(r'\b(staff|health[- ]?care workers?|health workers?|provider|providers|personnel|lay providers?|chw|community health workers?)\b.*\b(train\w*|supervis\w*|mentor\w*)\b|\b(train\w*|supervis\w*|mentor\w*)\b.*\b(staff|health[- ]?care workers?|health workers?|providers?|personnel)\b', regex=True) & ~R['A_bare_programmatic_or_generic_exact']
R['A3_guideline_or_document_reference'] = n.str.contains(r'\b(nice|who|esc|sign|nccn|national|international|local)?\s*(guideline|guidelines|guidance|recommendation|recommendations)\b', regex=True)
# B: bound to non-clinical SNOMED hierarchies
R['B1_concept_functional_training'] = pt.eq('functional training')
R['B2_concept_metadata_supplier_geo_or_attribute'] = tag.isin(['foundation metadata concept','supplier','geographic location'])
R['B3_concept_occupation'] = tag.eq('occupation')
R['B4_concept_environment'] = tag.eq('environment')
R['B5_concept_social_or_record'] = tag.isin(['social concept','record artifact'])
# C: generic catch-alls (mention_type other / generic words bound to umbrella concepts)
R['C1_mention_type_other'] = d.mention_type.eq('other')
R['C2_bare_treatment_or_therapy'] = n.isin(['treatment','therapy','treatments','intervention','interventions','management','care'])
R['C3_umbrella_concepts_therapy_support_evaluation'] = pt.isin(['therapy','support','evaluation procedure','general treatment'])
