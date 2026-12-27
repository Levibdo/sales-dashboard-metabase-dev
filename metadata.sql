-- Somente no volume novo de metadados. O Metabase executa suas próprias migrações.
\getenv app_password METABASE_PASSWORD
CREATE ROLE metabase_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    PASSWORD :'app_password';
REVOKE ALL ON DATABASE metabase FROM PUBLIC;
-- CREATE neste banco permite instalar extensões confiáveis como citext.
GRANT CONNECT, CREATE, TEMPORARY ON DATABASE metabase TO metabase_app;
GRANT USAGE, CREATE ON SCHEMA public TO metabase_app;
