#!/bin/sh
# Runs once each time the backend container starts. Generates and persists any
# secrets that weren't explicitly provided via environment variables, then runs
# migrations and starts the API. Safe to run on every boot: it only generates a
# secret the first time and reuses the persisted value on every run after that.
set -e

SECRETS_DIR="${STORAGE_ROOT:-/data/storage}/.secrets"
mkdir -p "$SECRETS_DIR"
chmod 700 "$SECRETS_DIR"

# ensure_secret ENV_VAR_NAME FILENAME PYTHON_GENERATOR_EXPR
# If ENV_VAR_NAME is already set (e.g. by docker-compose/.env), leave it alone.
# Otherwise reuse the persisted file from a previous run, or generate + persist
# a new value on first run, then export it for the app process to inherit.
ensure_secret() {
    env_var_name="$1"
    file_name="$2"
    generator_expr="$3"

    current_value=$(eval "printf '%s' \"\${$env_var_name:-}\"")
    if [ -n "$current_value" ]; then
        return
    fi

    secret_file="$SECRETS_DIR/$file_name"
    if [ ! -f "$secret_file" ]; then
        echo "[entrypoint] $env_var_name not set; generating and persisting to $secret_file"
        python3 -c "$generator_expr" > "$secret_file"
        chmod 600 "$secret_file"
    fi

    eval "$env_var_name=\$(cat \"$secret_file\")"
    export "${env_var_name?}"
}

ensure_secret MASTER_KEY_B64 master_key.txt \
    "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
ensure_secret JWT_SECRET jwt_secret.txt \
    "import secrets; print(secrets.token_urlsafe(48))"

if [ -f "$SECRETS_DIR/master_key.txt" ]; then
    echo "=================================================================="
    echo "[entrypoint] Document encryption key: $SECRETS_DIR/master_key.txt"
    echo "[entrypoint] (inside the 'document_storage' Docker volume)"
    echo "[entrypoint] Back this file up somewhere safe and separate from"
    echo "[entrypoint] your database backups. If it's lost, every document"
    echo "[entrypoint] stored so far becomes permanently unrecoverable."
    echo "=================================================================="
fi

alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
