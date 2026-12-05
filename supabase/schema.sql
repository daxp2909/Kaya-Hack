-- SiteEye verification log (optional Supabase backend).
-- Run this once in the Supabase SQL editor, then set SUPABASE_URL and
-- SUPABASE_ANON_KEY (or SUPABASE_SERVICE_KEY) in .env.
-- SiteEye works fully without Supabase; logging is best-effort only.

create table if not exists verification_reports (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz default now(),
  tool        text not null,          -- verify_delivery | verify_placement
  verdict     text not null,          -- MATCHED | PARTIAL | MISMATCH | FLAGGED
  summary     text,
  report      jsonb not null          -- the full JSON report
);

-- Allow the anon key to insert (SiteEye logs reports server-side).
alter table verification_reports enable row level security;
create policy "siteeye insert" on verification_reports
  for insert to anon, authenticated with check (true);
create policy "siteeye read" on verification_reports
  for select to anon, authenticated using (true);
