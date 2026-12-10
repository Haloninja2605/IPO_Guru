#!/bin/sh
set -eu

if [ "${RUN_DB_INIT:-false}" = "true" ]; then
    flask --app run.py init-db
fi

exec "$@"
