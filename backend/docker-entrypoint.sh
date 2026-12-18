#!/bin/sh
# Container start-up: bring the database schema up to date, optionally load the
# demo data and demo users, then start the API (the CMD).
set -e

if [ "${SEED_DEMO_DATA:-0}" = "1" ]; then
    python -m scripts.migrate --seed
    # The default demo password is published in the repository. On a public
    # server, demo accounts are only created with a password you chose
    # (DEMO_PASSWORD); docker-compose.yml opts in to the default for local use.
    if [ -n "${DEMO_PASSWORD}" ] || [ "${ALLOW_DEFAULT_DEMO_PASSWORD:-0}" = "1" ]; then
        python -m scripts.create_user --demo
    else
        echo "Demo users NOT created: set DEMO_PASSWORD to create admin/procurement/sales/executive demo accounts."
    fi
else
    python -m scripts.migrate
fi

exec "$@"
