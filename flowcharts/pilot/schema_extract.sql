create table if not exists extraction_runs (
  id serial primary key, started_at timestamptz default now(), ended_at timestamptz,
  model_key text not null, prompt_version text not null, settings jsonb, notes text);
create table if not exists pages (
  id bigserial primary key, pathway_id bigint not null references pathways(id),
  page_no int not null, page_type text, run_id int not null references extraction_runs(id),
  extracted jsonb, raw_text text, parse_ok boolean, n_images int, crop_spec jsonb,
  seconds numeric, in_tok int, out_tok int, finish text, created_at timestamptz default now(),
  unique (run_id, pathway_id, page_no));
create table if not exists flow_nodes (
  id bigserial primary key, page_id bigint not null references pages(id) on delete cascade,
  node_key text not null, kind text check (kind in ('symptom','test','decision','action','outcome')),
  label text not null, details text, unique (page_id, node_key));
create table if not exists flow_edges (
  id bigserial primary key, page_id bigint not null references pages(id) on delete cascade,
  from_node bigint not null references flow_nodes(id) on delete cascade,
  to_node bigint not null references flow_nodes(id) on delete cascade, condition_label text);
create table if not exists page_reviews (
  id bigserial primary key, page_id bigint not null references pages(id) on delete cascade,
  missed_branches int, wrong_conditions int, made_up_nodes int, usable boolean, notes text, reviewer text,
  created_at timestamptz default now());
create index if not exists pages_pathway on pages(pathway_id);
create index if not exists flow_nodes_page on flow_nodes(page_id);
create index if not exists flow_edges_page on flow_edges(page_id);