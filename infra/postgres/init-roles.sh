#!/bin/sh
# Runs once when the database volume is first created.
# gymee_owner owns the tables and runs migrations. gymee_app is what the API uses:
# it owns nothing and has NOBYPASSRLS, so row-level security always applies (B4).
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<SQL
-- BYPASSRLS lets migrations and the few named cross-gym lookup functions (SECURITY
-- DEFINER, owned by this role) work while FORCE ROW LEVEL SECURITY binds the app role.
CREATE ROLE gymee_owner LOGIN BYPASSRLS PASSWORD '${GYMEE_OWNER_PASSWORD}';
CREATE ROLE gymee_app LOGIN PASSWORD '${GYMEE_APP_PASSWORD}' NOSUPERUSER NOBYPASSRLS NOCREATEROLE NOCREATEDB;
CREATE DATABASE gymee OWNER gymee_owner;
CREATE DATABASE gymee_test OWNER gymee_owner;
SQL
for db in gymee gymee_test; do
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" <<SQL
REVOKE ALL ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO gymee_owner;
GRANT USAGE ON SCHEMA public TO gymee_app;
ALTER DEFAULT PRIVILEGES FOR ROLE gymee_owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO gymee_app;
ALTER DEFAULT PRIVILEGES FOR ROLE gymee_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO gymee_app;
ALTER DEFAULT PRIVILEGES FOR ROLE gymee_owner IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO gymee_app;
SQL
done
