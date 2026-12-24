-- Survey Analytics Platform başlangıç veritabanı şeması
-- Normalize edilmiş anket veri modeli.
-- owner_id alanı boş bırakılabilir (nullable) olduğu için MVP Auth olmadan çalışır;
-- ileride Auth + RLS etkinleştirildiğinde doğrudan kullanıma hazırdır.

-- UUID üretimi için pgcrypto eklentisini etkinleştir
create extension if not exists "pgcrypto";

-- Kayıt güncellendiğinde updated_at alanını otomatik UTC zamanına çeken tetikleyici fonksiyonu
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = timezone('utc', now());
  return new;
end;
$$;

-- 1. Profiller (ilerideki Auth entegrasyonu için)
create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text,
  created_at timestamptz not null default timezone('utc', now())
);

-- 2. Projeler (Auth'suz MVP için owner_id boş bırakılabilir)
create table if not exists public.projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references auth.users (id) on delete set null,
  name text not null,
  description text,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create index if not exists idx_projects_owner_id on public.projects (owner_id);

drop trigger if exists trg_projects_updated_at on public.projects;
create trigger trg_projects_updated_at
  before update on public.projects
  for each row execute function public.set_updated_at();

-- 3. Veri Setleri (yüklenen veya üretilen anket dosyaları)
create table if not exists public.datasets (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  name text not null,
  source_filename text not null,
  file_path text not null,
  file_type text not null check (file_type in ('csv', 'xlsx', 'xls', 'tsv', 'json', 'generated')),
  row_count integer not null default 0,
  column_count integer not null default 0,
  import_status text not null default 'uploaded'
    check (import_status in ('uploaded', 'inspected', 'mapped', 'importing', 'ready', 'failed')),
  schema_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists idx_datasets_project_id on public.datasets (project_id);

-- 4. Sorular (her anket kolonunun soru tanımı ve tipi)
create table if not exists public.questions (
  id uuid primary key default gen_random_uuid(),
  dataset_id uuid not null references public.datasets (id) on delete cascade,
  column_key text not null,
  question_text text not null,
  question_type text not null
    check (question_type in ('single_choice', 'multiple_choice', 'likert', 'numeric', 'open_text', 'date', 'demographic', 'ignored')),
  position integer not null default 0,
  options_json jsonb not null default '[]'::jsonb,
  settings_json jsonb not null default '{}'::jsonb,
  unique (dataset_id, column_key)
);

create index if not exists idx_questions_dataset_id on public.questions (dataset_id);

-- 5. Katılımcılar (kaynak dosyadaki her yanıt satırı)
create table if not exists public.respondents (
  id uuid primary key default gen_random_uuid(),
  dataset_id uuid not null references public.datasets (id) on delete cascade,
  source_row_number integer not null,
  external_id text,
  submitted_at timestamptz,
  metadata jsonb not null default '{}'::jsonb
);

create index if not exists idx_respondents_dataset_id on public.respondents (dataset_id);
create index if not exists idx_respondents_submitted_at on public.respondents (dataset_id, submitted_at);

-- 6. Cevaplar (normalize uzun tablo; çoklu seçimde her seçenek ayrı satır olarak saklanır)
create table if not exists public.answers (
  id uuid primary key default gen_random_uuid(),
  respondent_id uuid not null references public.respondents (id) on delete cascade,
  question_id uuid not null references public.questions (id) on delete cascade,
  value_text text,
  value_number numeric,
  value_json jsonb,
  is_missing boolean not null default false
);

create index if not exists idx_answers_question_id on public.answers (question_id);
create index if not exists idx_answers_respondent_id on public.answers (respondent_id);
create index if not exists idx_answers_question_value_text on public.answers (question_id, value_text)
  where is_missing = false;

-- 7. Analiz Çalıştırmaları (analiz sürümü, filtreler ve hesaplanan sonuç anlık görüntüsü)
create table if not exists public.analysis_runs (
  id uuid primary key default gen_random_uuid(),
  dataset_id uuid not null references public.datasets (id) on delete cascade,
  status text not null default 'completed' check (status in ('pending', 'running', 'completed', 'failed')),
  analysis_version text not null default '1.0.0',
  filters_json jsonb not null default '{}'::jsonb,
  result_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists idx_analysis_runs_dataset_id on public.analysis_runs (dataset_id);

-- 8. Dashboard Yerleşimleri (kullanıcıya özel grafik kartı düzenleri)
create table if not exists public.dashboard_layouts (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects (id) on delete cascade,
  name text not null,
  layout_json jsonb not null default '[]'::jsonb,
  is_default boolean not null default false,
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists idx_dashboard_layouts_project_id on public.dashboard_layouts (project_id);

-- 9. AI Raporları (Gemini modeli ve prompt sürümüyle üretilen raporlar)
create table if not exists public.ai_reports (
  id uuid primary key default gen_random_uuid(),
  dataset_id uuid not null references public.datasets (id) on delete cascade,
  analysis_run_id uuid references public.analysis_runs (id) on delete set null,
  provider text not null default 'gemini',
  model text not null,
  prompt_version text not null default 'v1',
  report_json jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists idx_ai_reports_dataset_id on public.ai_reports (dataset_id);

-- RLS'yi etkinleştir (backend service_role anahtarı kullanır; Auth eklendiğinde sahiplik politikaları devreye alınır)
alter table public.profiles enable row level security;
alter table public.projects enable row level security;
alter table public.datasets enable row level security;
alter table public.questions enable row level security;
alter table public.respondents enable row level security;
alter table public.answers enable row level security;
alter table public.analysis_runs enable row level security;
alter table public.dashboard_layouts enable row level security;
alter table public.ai_reports enable row level security;

-- Ham anket dosyaları için özel (private) Storage bucket oluştur
insert into storage.buckets (id, name, public)
values ('survey-files', 'survey-files', false)
on conflict (id) do nothing;

-- service_role rolünün public şemasındaki tablo ve dizilere erişim yetkisini garanti altına al
grant usage on schema public to service_role;
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
