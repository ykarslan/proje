-- Grant table and sequence privileges in public schema to service_role
-- (Required if tables were created in a session whose default privileges did not grant service_role)

grant usage on schema public to service_role;
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
