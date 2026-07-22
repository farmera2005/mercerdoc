#!/usr/bin/env bash
# One-command setup: creates .env, generates secrets, brings up the Docker
# Compose stack, waits for it to be healthy, and creates the first admin
# account. Safe to re-run: every step is idempotent (existing values are left
# alone, an existing admin account is detected and skipped).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

APP_URL="http://localhost:8080"
ENV_FILE=".env"
PLACEHOLDER="change-me-to-a-long-random-value"

# ---------- helpers ----------

is_tty() { [ -t 0 ]; }

random_secret() {
    if command -v openssl >/dev/null 2>&1; then
        openssl rand -base64 24 | tr -d '\n'
    elif command -v python3 >/dev/null 2>&1; then
        python3 -c "import secrets; print(secrets.token_urlsafe(24), end='')"
    else
        head -c 24 /dev/urandom | base64 | tr -d '\n'
    fi
}

# get_env_var KEY -> prints current value from .env (empty if unset/missing)
get_env_var() {
    local key="$1"
    [ -f "$ENV_FILE" ] || { echo ""; return; }
    grep "^${key}=" "$ENV_FILE" 2>/dev/null | head -n1 | cut -d'=' -f2-
}

# set_env_var KEY VALUE -> idempotently set/replace KEY in .env
set_env_var() {
    local key="$1" value="$2"
    if grep -q "^${key}=" "$ENV_FILE" 2>/dev/null; then
        awk -v k="$key" -v v="$value" '{ if ($0 ~ "^"k"=") print k"="v; else print }' "$ENV_FILE" > "$ENV_FILE.tmp"
        mv "$ENV_FILE.tmp" "$ENV_FILE"
    else
        printf '%s=%s\n' "$key" "$value" >> "$ENV_FILE"
    fi
}

step() { printf '\n\033[1m==> %s\033[0m\n' "$1"; }

# json_escape STR -> STR with backslash/quote/control chars escaped for
# embedding in a JSON string literal (so passwords/names with quotes,
# backslashes, or newlines can't break or inject into the request body).
json_escape() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\"/\\\"}"
    s="${s//$'\n'/\\n}"
    s="${s//$'\r'/\\r}"
    s="${s//$'\t'/\\t}"
    printf '%s' "$s"
}

# ---------- 0. prerequisites ----------

if ! command -v docker >/dev/null 2>&1; then
    echo "docker is required but not found. Install Docker first: https://docs.docker.com/get-docker/" >&2
    exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
    echo "docker compose (v2 plugin) is required but not found." >&2
    exit 1
fi

# ---------- 1. .env ----------

step "Checking .env"
if [ ! -f "$ENV_FILE" ]; then
    cp .env.example "$ENV_FILE"
    echo "Created .env from .env.example"
else
    echo ".env already exists, leaving existing values in place"
fi

current_password=$(get_env_var POSTGRES_PASSWORD)
if [ -z "$current_password" ] || [ "$current_password" = "$PLACEHOLDER" ]; then
    set_env_var POSTGRES_PASSWORD "$(random_secret)"
    echo "Generated a random POSTGRES_PASSWORD"
fi

# Optional AI keys: use ones already exported in the calling shell if present,
# otherwise prompt for them interactively, otherwise leave blank (those
# features stay disabled until you add a key later and restart).
for key in ANTHROPIC_API_KEY VOYAGE_API_KEY; do
    existing=$(get_env_var "$key")
    from_shell="${!key:-}"
    if [ -n "$existing" ]; then
        continue
    elif [ -n "$from_shell" ]; then
        set_env_var "$key" "$from_shell"
    elif is_tty; then
        case "$key" in
            ANTHROPIC_API_KEY) prompt="Anthropic API key for AI document scanning (from console.anthropic.com, blank to skip): " ;;
            VOYAGE_API_KEY) prompt="Voyage AI key for semantic search (from dash.voyageai.com, blank to skip): " ;;
        esac
        read -r -p "$prompt" value || value=""
        [ -n "$value" ] && set_env_var "$key" "$value"
    fi
done

# ---------- 2. bring up the stack ----------

step "Starting Docker Compose (this can take a few minutes on first run)"
docker compose up -d --build

step "Waiting for the app to become healthy"
attempts=0
max_attempts=60
until curl -sf "$APP_URL/api/health" >/dev/null 2>&1; do
    attempts=$((attempts + 1))
    if [ "$attempts" -ge "$max_attempts" ]; then
        echo "Timed out waiting for $APP_URL/api/health to respond." >&2
        echo "Check the logs with: docker compose logs backend" >&2
        exit 1
    fi
    printf '.'
    sleep 2
done
echo " ready"

# ---------- 3. first admin account ----------

step "Setting up the first admin account"

if is_tty; then
    read -r -p "Admin full name [Admin]: " admin_name
    admin_name="${admin_name:-Admin}"
    read -r -p "Admin email [admin@localhost]: " admin_email
    admin_email="${admin_email:-admin@localhost}"
    admin_password=""
    while [ -z "$admin_password" ]; do
        read -r -s -p "Admin password (min 8 characters): " admin_password
        echo
    done
    generated_password=false
else
    admin_name="${ADMIN_FULL_NAME:-Admin}"
    admin_email="${ADMIN_EMAIL:-admin@localhost}"
    if [ -n "${ADMIN_PASSWORD:-}" ]; then
        admin_password="$ADMIN_PASSWORD"
        generated_password=false
    else
        admin_password="$(random_secret)"
        generated_password=true
    fi
fi

response_file=$(mktemp)
json_payload=$(printf '{"email":"%s","password":"%s","full_name":"%s"}' \
    "$(json_escape "$admin_email")" "$(json_escape "$admin_password")" "$(json_escape "$admin_name")")
http_status=$(curl -s -o "$response_file" -w '%{http_code}' -X POST "$APP_URL/api/auth/bootstrap-admin" \
    -H "Content-Type: application/json" \
    -d "$json_payload")

case "$http_status" in
    200|201)
        echo "Admin account created."
        echo "  Email:    $admin_email"
        if [ "$generated_password" = true ]; then
            echo "  Password: $admin_password   (generated -- save this now, it will not be shown again)"
        else
            echo "  Password: (the one you entered)"
        fi
        ;;
    403)
        echo "An account already exists -- skipping admin creation (setup.sh is safe to re-run)."
        ;;
    *)
        echo "Failed to create admin account (HTTP $http_status):" >&2
        cat "$response_file" >&2
        rm -f "$response_file"
        exit 1
        ;;
esac
rm -f "$response_file"

# ---------- 4. summary ----------

step "Setup complete"
echo "App:        $APP_URL"
echo "API docs:   http://localhost:8000/docs"
echo "Logs:       docker compose logs -f"
echo
echo "Document encryption key: generated and stored inside the document_storage"
echo "Docker volume the first time the backend started. Run this to view/back it up:"
echo "  docker compose exec backend cat /data/storage/.secrets/master_key.txt"
if [ -z "$(get_env_var ANTHROPIC_API_KEY)" ]; then
    echo
    echo "Note: no ANTHROPIC_API_KEY set, so AI document scanning is disabled."
    echo "Add one to .env and run 'docker compose up -d' again to enable it."
fi
if [ -z "$(get_env_var VOYAGE_API_KEY)" ]; then
    echo "Note: no VOYAGE_API_KEY set, so semantic search is disabled."
    echo "Add one to .env and run 'docker compose up -d' again to enable it."
fi
