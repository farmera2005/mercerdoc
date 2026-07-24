#!/usr/bin/env bash
# Persistent host-side companion to the in-app "Update now" button (Settings
# -> Software version). Polls a trigger file that the backend writes when an
# admin clicks the button, and when one appears, runs the same backup / pull
# / rebuild / restart sequence as update.sh -- unattended, non-interactive.
#
# This deliberately runs OUTSIDE any container. Updating the backend means
# stopping and replacing the very container that would be running the
# update; a process doing that from inside its own soon-to-be-replaced
# container risks being killed mid-sequence (after the old container is
# stopped, but before the new one is confirmed up), leaving the stack down
# with nothing left to finish the job. Running here means this script is
# never a casualty of the containers it's restarting.
#
# Install as a systemd service (see mercerdoc-update-daemon.service.example)
# so it survives reboots and restarts on crash -- a `nohup ... &` alone won't.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./update-lib.sh

APP_URL="http://localhost:8080"
BACKUP_DIR="./backups"
POLL_INTERVAL_SECONDS="${UPDATE_DAEMON_POLL_SECONDS:-5}"
CONTROL_DIR="/data/storage/.update-control"

log() { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1"; }

write_daemon_status() {
    local status="$1"; shift
    local field_args=()
    for kv in "$@"; do
        field_args+=(--field "$kv")
    done
    docker compose exec -T backend python -m app.cli write-update-status "$status" "${field_args[@]}" \
        || log "warning: failed to write status '$status' (backend may be mid-restart)"
}

read_trigger() {
    docker compose exec -T backend cat "${CONTROL_DIR}/trigger.json" 2>/dev/null
}

# process_one_trigger -- runs one full update attempt. Returns 0/1, never
# exits, so the caller's loop keeps going regardless of outcome.
process_one_trigger() {
    if ! docker compose ps --status running --services 2>/dev/null | grep -qx backend; then
        log "backend isn't running; skipping this tick"
        return 1
    fi

    if [ -z "$(read_trigger)" ]; then
        return 1
    fi

    log "trigger found, starting update"
    current_version=$(update_lib_current_version)

    # Consumes the trigger and runs the backup; prints the container-side
    # backup path on success. Writes its own status (backing_up/backed_up/failed).
    container_backup_path=$(docker compose exec -T backend python -m app.cli run-triggered-update)
    if [ -z "$container_backup_path" ]; then
        log "backup step failed or found no trigger; see status.json for details"
        return 1
    fi

    write_daemon_status "updating" "current_version=${current_version}"

    host_timestamp=$(date +%Y%m%d-%H%M%S)
    mkdir -p "$BACKUP_DIR"
    host_backup_path="${BACKUP_DIR}/in-app-update-${host_timestamp}.zip"
    if ! docker compose cp "backend:${container_backup_path}" "$host_backup_path" 1>&2; then
        write_daemon_status "failed" "error=Could not copy backup out of the container"
        log "failed to copy backup out of the container"
        return 1
    fi
    docker compose exec -T backend rm -f "$container_backup_path" 1>&2 || true

    if [ ! -s "$host_backup_path" ]; then
        write_daemon_status "failed" "error=Backup file is missing or empty after copying it out"
        log "backup file missing/empty after copy: $host_backup_path"
        return 1
    fi
    log "backup verified: $host_backup_path"

    current_branch=$(git rev-parse --abbrev-ref HEAD)
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        write_daemon_status "failed" "error=Uncommitted local changes in this checkout; resolve manually" "backup_path=${host_backup_path}"
        log "uncommitted local changes -- refusing to pull"
        return 1
    fi

    # No set -e in this script at all (unlike update.sh), so capturing $?
    # after a direct function call here is always safe -- no need to
    # toggle -e off/on around it (and doing so here would be actively
    # harmful: it would leave -e permanently enabled for the rest of this
    # long-running daemon process, so the very next unchecked failure
    # anywhere would kill the whole daemon instead of just this attempt).
    update_lib_fetch_and_compare "$current_branch"
    compare_result=$?
    case "$compare_result" in
        2)
            write_daemon_status "failed" "error=This checkout isn't tracking a remote branch (origin/${current_branch})" "backup_path=${host_backup_path}"
            log "origin/${current_branch} not found -- can't tell what's new"
            return 1
            ;;
        1)
            write_daemon_status "success" \
                "from_version=${current_version}" "to_version=${current_version}" "backup_path=${host_backup_path}" \
                "note=Already up to date; no rebuild was needed"
            log "already up to date with origin/${current_branch}; skipping rebuild"
            return 0
            ;;
    esac

    if ! update_lib_pull_build_restart "$current_branch"; then
        write_daemon_status "failed" "error=Pull/build/restart failed; check the daemon log" "backup_path=${host_backup_path}"
        log "pull/build/restart failed"
        return 1
    fi

    log "waiting for the app to become healthy"
    if ! update_lib_wait_healthy "$APP_URL" 60; then
        write_daemon_status "failed" "error=App did not become healthy after restart" "backup_path=${host_backup_path}"
        log "app did not become healthy in time"
        return 1
    fi

    new_version=$(update_lib_current_version)
    write_daemon_status "success" \
        "from_version=${current_version}" "to_version=${new_version}" "backup_path=${host_backup_path}"
    log "update complete: ${current_version} -> ${new_version}"
    return 0
}

# Guarded so this file can be sourced (e.g. by tests, to call
# process_one_trigger directly) without kicking off the infinite loop.
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    log "update-daemon starting, polling every ${POLL_INTERVAL_SECONDS}s"
    while true; do
        process_one_trigger || true
        sleep "$POLL_INTERVAL_SECONDS"
    done
fi
