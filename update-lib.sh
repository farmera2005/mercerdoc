#!/usr/bin/env bash
# Shared functions for update.sh (interactive, admin-run) and
# update-daemon.sh (unattended, trigger-file-driven -- backs the in-app
# "Update now" button). Sourced, not executed directly.
#
# Every function here returns non-zero on failure instead of calling exit,
# so a caller running a long-lived loop (update-daemon.sh) can catch a
# failed attempt and keep running for the next one, while update.sh (a
# one-shot script) is free to just let `set -e` end the process.

update_lib_current_version() {
    docker compose exec -T backend cat /app/VERSION 2>/dev/null || echo "unknown"
}

# update_lib_fetch_and_compare BRANCH
# Sets UPDATE_LIB_LOCAL_HEAD / UPDATE_LIB_REMOTE_HEAD. Returns 0 if the
# branch has new commits upstream, 1 if already up to date, 2 if the
# branch isn't tracking a remote at all (prints an error).
update_lib_fetch_and_compare() {
    local branch="$1"
    git fetch origin --quiet
    UPDATE_LIB_LOCAL_HEAD=$(git rev-parse HEAD)
    # --verify is required here, not just cosmetic: plain `git rev-parse` on an
    # unresolvable ref still prints the argument back to stdout as a literal
    # (while exiting non-zero), so `2>/dev/null || echo ""` alone would never
    # actually end up empty -- verified empirically, this silently broke the
    # "not tracking a remote branch" check below in every case.
    UPDATE_LIB_REMOTE_HEAD=$(git rev-parse --verify "origin/${branch}" 2>/dev/null || echo "")
    if [ -z "$UPDATE_LIB_REMOTE_HEAD" ]; then
        echo "Couldn't find origin/${branch}. Is this checkout tracking a remote branch?" >&2
        return 2
    fi
    [ "$UPDATE_LIB_LOCAL_HEAD" != "$UPDATE_LIB_REMOTE_HEAD" ]
}

# update_lib_run_backup PASSWORD BACKUP_DIR
# On success, prints the host-side backup path to stdout and returns 0.
# On failure, prints an error to stderr and returns 1. Mirrors the backup
# step of POST /api/backup/export, but run directly inside the container
# (no admin session needed) via `python -m app.cli export-backup`.
update_lib_run_backup() {
    local password="$1" backup_dir="$2"
    local timestamp container_dir container_path host_path

    timestamp=$(date +%Y%m%d-%H%M%S)
    container_dir="/data/storage/.update-backups"
    container_path="${container_dir}/pre-update-${timestamp}.zip"
    mkdir -p "$backup_dir"
    host_path="${backup_dir}/pre-update-${timestamp}.zip"

    # Every command below has its own stdout redirected to stderr: this
    # function's stdout is reserved solely for the final `echo "$host_path"`,
    # since callers capture it via `host_path=$(update_lib_run_backup ...)`
    # and any stray output here (e.g. the CLI's own "Backup written to..."
    # message) would silently corrupt that captured value.
    docker compose exec -T backend mkdir -p "$container_dir" 1>&2 || { echo "Could not prepare backup directory in the container." >&2; return 1; }
    if ! docker compose exec -T backend python -m app.cli export-backup --password "$password" --output "$container_path" 1>&2; then
        echo "Backup failed." >&2
        return 1
    fi

    if ! docker compose cp "backend:${container_path}" "$host_path" 1>&2; then
        echo "Failed to copy the backup out of the container." >&2
        return 1
    fi
    docker compose exec -T backend rm -f "$container_path" 1>&2 || true

    if [ ! -s "$host_path" ]; then
        echo "Backup file is missing or empty after copying it out ($host_path)." >&2
        return 1
    fi
    echo "$host_path"
}

# update_lib_pull_build_restart BRANCH -- returns 0/1, never exits.
update_lib_pull_build_restart() {
    local branch="$1"
    git pull --ff-only origin "$branch" || { echo "git pull --ff-only failed." >&2; return 1; }
    docker compose build || { echo "docker compose build failed." >&2; return 1; }
    docker compose up -d || { echo "docker compose up -d failed." >&2; return 1; }
}

# update_lib_wait_healthy APP_URL [MAX_ATTEMPTS] -- polls every 2s, returns 0/1.
update_lib_wait_healthy() {
    local app_url="$1" max_attempts="${2:-60}" attempts=0
    until curl -sf "$app_url/api/health" >/dev/null 2>&1; do
        attempts=$((attempts + 1))
        if [ "$attempts" -ge "$max_attempts" ]; then
            return 1
        fi
        sleep 2
    done
}
