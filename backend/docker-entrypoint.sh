#!/bin/sh
# Container start-up: bring the database schema up to date, optionally load the
# demo data and demo users, then start the API (the CMD).
set -e

if [ "${SEED_DEMO_DATA:-0}" = "1" ]; then
    python -m scripts.migrate --seed
    python -m scripts.create_user --demo
else
    python -m scripts.migrate
fi

exec "$@"
