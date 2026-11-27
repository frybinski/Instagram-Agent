#!/usr/bin/env bash
# Ensures a reachable test database: Docker if a daemon runs, else the local PostgreSQL 16 cluster. Repeatable.
set -euo pipefail
if docker info >/dev/null 2>&1; then
  docker ps -a --format '{{.Names}}' | grep -qx postloop-db || docker run -d --name postloop-db \
    -e POSTGRES_USER=postloop -e POSTGRES_PASSWORD=postloop -e POSTGRES_DB=postloop -p 5432:5432 postgres:16
  until docker exec postloop-db pg_isready -q; do sleep 1; done
  docker exec postloop-db createdb -U postloop postloop_test 2>/dev/null || true
  docker start postloop-db >/dev/null
  exit 0
fi
pg_lsclusters | grep -q ' online' || pg_ctlcluster 16 main start
run() { su postgres -c "psql -tAc \"$1\""; }
[ "$(run "SELECT 1 FROM pg_roles WHERE rolname='postloop'")" = 1 ] || run "CREATE ROLE postloop LOGIN SUPERUSER PASSWORD 'postloop'"
for db in postloop postloop_test; do
  [ "$(run "SELECT 1 FROM pg_database WHERE datname='$db'")" = 1 ] || run "CREATE DATABASE $db OWNER postloop"
done
