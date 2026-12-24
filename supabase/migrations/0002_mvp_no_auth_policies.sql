-- MVP No-Auth Policies (Yalnızca publishable/anon key ile Auth olmadan geliştirme yaparken kullanın!)
-- Güvenlik notu: Auth eklediğinizde bu politikaları ve anon izinlerini kaldırıp owner_id = auth.uid() politikalarına geçin.
-- Alternatif olarak backend .env dosyasına Supabase Secret / Service Role Key girerseniz bu dosyaya gerek kalmaz.

grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on public.projects to anon, authenticated;
grant select, insert, update, delete on public.datasets to anon, authenticated;
grant select, insert, update, delete on public.questions to anon, authenticated;
grant select, insert, update, delete on public.respondents to anon, authenticated;
grant select, insert, update, delete on public.answers to anon, authenticated;
grant select, insert, update, delete on public.analysis_runs to anon, authenticated;
grant select, insert, update, delete on public.dashboard_layouts to anon, authenticated;
grant select, insert, update, delete on public.ai_reports to anon, authenticated;

drop policy if exists "mvp_projects_all" on public.projects;
create policy "mvp_projects_all" on public.projects for all using (true) with check (true);

drop policy if exists "mvp_datasets_all" on public.datasets;
create policy "mvp_datasets_all" on public.datasets for all using (true) with check (true);

drop policy if exists "mvp_questions_all" on public.questions;
create policy "mvp_questions_all" on public.questions for all using (true) with check (true);

drop policy if exists "mvp_respondents_all" on public.respondents;
create policy "mvp_respondents_all" on public.respondents for all using (true) with check (true);

drop policy if exists "mvp_answers_all" on public.answers;
create policy "mvp_answers_all" on public.answers for all using (true) with check (true);

drop policy if exists "mvp_analysis_runs_all" on public.analysis_runs;
create policy "mvp_analysis_runs_all" on public.analysis_runs for all using (true) with check (true);

drop policy if exists "mvp_dashboard_layouts_all" on public.dashboard_layouts;
create policy "mvp_dashboard_layouts_all" on public.dashboard_layouts for all using (true) with check (true);

drop policy if exists "mvp_ai_reports_all" on public.ai_reports;
create policy "mvp_ai_reports_all" on public.ai_reports for all using (true) with check (true);

-- survey-files Storage bucket için erişim politikası
drop policy if exists "mvp_storage_survey_files_all" on storage.objects;
create policy "mvp_storage_survey_files_all"
  on storage.objects for all
  using (bucket_id = 'survey-files')
  with check (bucket_id = 'survey-files');
