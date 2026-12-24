#!/bin/sh
# NFR-4 restore test, run inside the database container (`make restore-test`):
# back up a database, restore it into an empty one, then compare every table's row
# count and check the app role can still read. Never touches the source database.
set -eu
export PGOPTIONS="--client-min-messages=warning"
source_db="${1:-gymee}"
target_db="${source_db}_restore"
dump="/tmp/${source_db}.dump"
counts="SELECT string_agg(format('SELECT %L AS t, count(*) FROM %I', tablename, tablename), ' UNION ALL ' ORDER BY tablename) FROM pg_tables WHERE schemaname = 'public'"
started=$(date +%s)

pg_dump -U postgres --format=custom "$source_db" > "$dump"
backed_up=$(date +%s)
psql -U postgres -q -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS $target_db WITH (FORCE)" \
  -c "CREATE DATABASE $target_db OWNER gymee_owner"
pg_restore -U postgres --exit-on-error --dbname "$target_db" "$dump"
restored=$(date +%s)

# Superuser reads ignore row-level security, so these are true totals.
psql -U postgres -At -d "$source_db" -c "$(psql -U postgres -At -d "$source_db" -c "$counts")" | sort > /tmp/source-counts
psql -U postgres -At -d "$target_db" -c "$(psql -U postgres -At -d "$target_db" -c "$counts")" | sort > /tmp/target-counts
if ! diff /tmp/source-counts /tmp/target-counts; then
  echo "FAIL: row counts differ between $source_db and $target_db" >&2
  exit 1
fi
# The app role must still be able to read: grants and policies came back with the tables.
psql -U postgres -q -v ON_ERROR_STOP=1 -d "$target_db" -c "SET ROLE gymee_app; SELECT count(*) FROM gyms;" > /dev/null

tables=$(wc -l < /tmp/source-counts)
rows=$(awk -F'|' '{s += $2} END {print s}' /tmp/source-counts)
size=$(du -h "$dump" | cut -f1)
echo "restored $source_db into $target_db: $tables tables, $rows rows, identical counts"
echo "backup $((backed_up - started)) s ($size), restore $((restored - backed_up)) s; NFR-4 allows 4 hours"
# Kept only when a check fails, for a look at what went wrong.
psql -U postgres -q -c "DROP DATABASE $target_db WITH (FORCE)"
rm -f "$dump"
