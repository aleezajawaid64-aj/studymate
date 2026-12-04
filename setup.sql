-- =====================================================================
-- StudyMate database setup
-- Run this whole file ONCE in Supabase -> SQL Editor -> New query -> Run
-- =====================================================================

-- 1) Turn on pgvector so Postgres can store and compare embeddings
create extension if not exists vector;

-- 2) Tables -----------------------------------------------------------

-- One row per uploaded PDF
create table if not exists documents (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name        text not null,
  created_at  timestamptz default now()
);

-- One row per small piece (chunk) of a PDF, with its embedding
create table if not exists chunks (
  id           bigserial primary key,
  user_id      uuid not null default auth.uid() references auth.users(id) on delete cascade,
  document_id  uuid not null references documents(id) on delete cascade,
  page         int,
  content      text not null,
  embedding    vector(384)          -- bge-small-en-v1.5 gives 384 numbers per text
);

-- Quizzes made by the Quiz Maker agent (score is empty until the student takes it)
create table if not exists quizzes (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  topic       text not null,
  questions   jsonb not null,
  score       int,
  total       int not null,
  created_at  timestamptz default now(),
  taken_at    timestamptz
);

-- Study plans made by the Planner agent
create table if not exists study_plans (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  subject     text not null,
  exam_date   date not null,
  plan        text not null,
  created_at  timestamptz default now()
);

-- Fast similarity search on embeddings
create index if not exists chunks_embedding_idx
  on chunks using hnsw (embedding vector_cosine_ops);

-- 3) Row Level Security: every user can ONLY see/change their own rows --

alter table documents   enable row level security;
alter table chunks      enable row level security;
alter table quizzes     enable row level security;
alter table study_plans enable row level security;

create policy "own documents"   on documents   for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own chunks"      on chunks      for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own quizzes"     on quizzes     for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own study plans" on study_plans for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- 3b) Allow logged-in users to use the tables at all (RLS above still limits them to their own rows)
grant usage on schema public to authenticated;
grant select, insert, update, delete on documents, chunks, quizzes, study_plans to authenticated;
grant usage, select on sequence chunks_id_seq to authenticated;

-- 4) Search function used by RAG ----------------------------------------
-- Takes the question's embedding and returns the closest chunks
-- from the LOGGED-IN user's notes only.

create or replace function match_chunks(
  query_embedding vector(384),
  match_count int default 5
)
returns table (
  id bigint,
  document_name text,
  page int,
  content text,
  similarity float
)
language sql stable
as $$
  select
    c.id,
    d.name as document_name,
    c.page,
    c.content,
    1 - (c.embedding <=> query_embedding) as similarity
  from chunks c
  join documents d on d.id = c.document_id
  where c.user_id = auth.uid()
  order by c.embedding <=> query_embedding
  limit match_count;
$$;

grant execute on function match_chunks(vector, int) to authenticated;
