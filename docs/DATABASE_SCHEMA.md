# Database Schema Overview

Veri modeli esnek anket formatları için **normalize edilmiş** yapı kullanır (`supabase/migrations/0001_initial_schema.sql`).

## Tablolar
- `profiles`: `auth.users` ile 1-1 kullanıcı profili.
- `projects`: Kullanıcıya ait anket projeleri (`owner_id`).
- `datasets`: Projeye yüklenen CSV/XLSX dosyaları ve import durumu (`schema_json`, `file_path`).
- `questions`: Dosyadaki her anket sorusunun tanımı, tipi (`single_choice`, `multiple_choice`, `likert`, `numeric`, `open_text`, `date`) ve ayarları.
- `respondents`: Her yanıt satırı (`source_row_number`, `external_id`, `submitted_at`, `metadata`).
- `answers`: Normalize edilmiş cevaplar. Çoklu seçim yanıtlarında her seçilen seçenek ayrı satır olarak saklanır.
- `analysis_runs`: Analiz sürümü, uygulanan filtreler ve önbelleğe alınmış sonuçlar.
- `dashboard_layouts`: Kullanıcının özelleştirdiği grafik kartı yerleşimi.
- `ai_reports`: Gemini modeli, prompt sürümü ve üretilen rapor çıktısı.

## Güvenlik (RLS)
Tüm kullanıcı verisi tablolarında Row Level Security (RLS) aktiftir. Erişim yetkisi `projects.owner_id = auth.uid()` zinciri üzerinden doğrulanır.
