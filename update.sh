#!/usr/bin/env bash
# Updates an existing Mercer Filing Cabinet deployment in place: takes a full
# encrypted backup first, then pulls the latest code, rebuilds the containers,
# and restarts (database migrations run automatically on backend boot, same
# as every other start). Meant to be run by an admin on the server -- nothing
# here runs unattended or on a schedule.
#
# (There's also an "Update now" button in Settings, backed by
# update-daemon.sh -- a persistent version of this same logic, driven by a
# trigger file instead of a terminal. This script and that daemon share their
# core steps via update-lib.sh.)
#
# Safe-by-default: refuses to proceed over uncommitted local changes, over a
# non-fast-forward pull, or without a verified-good backup already copied out
# to ./backups on the host.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
source ./update-lib.sh

APP_URL="http://localhost:8080"
BACKUP_DIR="./backups"

is_tty() { [ -t 0 ]; }
step() { printf '\n\033[1m==> %s\033[0m\n' "$1"; }
die() { echo "$1" >&2; exit 1; }

# ---------- 0. prerequisites ----------

command -v git >/dev/null 2>&1 || die "git is required but not found."
command -v docker >/dev/null 2>&1 || die "docker is required but not found."
docker compose version >/dev/null 2>&1 || die "docker compose (v2 plugin) is required but not found."

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    die "There are uncommitted changes to tracked files in this checkout. Commit, stash, or discard them before updating (git status)."
fi

if ! docker compose ps --status running --services 2>/dev/null | grep -qx backend; then
    die "The backend container isn't running (docker compose ps). Start the stack first with: docker compose up -d"
fi

# ---------- 1. what's changing ----------

step "Checking for updates"
current_version=$(update_lib_current_version)
echo "Currently running: $current_version"

current_branch=$(git rev-parse --abbrev-ref HEAD)
set +e
update_lib_fetch_and_compare "$current_branch"
compare_result=$?
set -e

case "$compare_result" in
    2) die "Couldn't find origin/${current_branch}. Is this checkout tracking a remote branch?" ;;
    1)
        echo "Already up to date with origin/${current_branch} (${UPDATE_LIB_LOCAL_HEAD:0:12})."
        read -r -p "Nothing new to pull -- rebuild and restart anyway? [y/N] " reply || reply=""
        case "$reply" in
            [yY]*) ;;
            *) echo "Nothing to do."; exit 0 ;;
        esac
        ;;
    0)
        echo "New commits available on origin/${current_branch}:"
        git log --oneline "${UPDATE_LIB_LOCAL_HEAD}..${UPDATE_LIB_REMOTE_HEAD}"
        echo
        if ! is_tty; then
            die "Run this interactively so you can confirm the update and enter a backup password."
        fi
        read -r -p "Back up, then pull and apply these changes? [y/N] " reply || reply=""
        case "$reply" in
            [yY]*) ;;
            *) echo "Aborted."; exit 0 ;;
        esac
        ;;
esac
local_head="$UPDATE_LIB_LOCAL_HEAD"

# ---------- 2. back up first, always ----------

step "Taking a full backup before making any changes"

backup_password="${UPDATE_BACKUP_PASSWORD:-}"
if [ -z "$backup_password" ]; then
    if ! is_tty; then
        die "Set UPDATE_BACKUP_PASSWORD or run this interactively so you can enter a backup password."
    fi
    while true; do
        read -r -s -p "Backup password (protects the backup file, min 8 characters): " backup_password
        echo
        [ "${#backup_password}" -ge 8 ] || { echo "Too short, try again."; continue; }
        read -r -s -p "Confirm backup password: " confirm_password
        echo
        [ "$backup_password" = "$confirm_password" ] && break
        echo "Passwords didn't match, try again."
    done
fi

host_backup_path=$(update_lib_run_backup "$backup_password" "$BACKUP_DIR") || die "Backup failed -- aborting before touching anything. See the error above."
echo "Backup verified: $host_backup_path ($(du -h "$host_backup_path" | cut -f1))"

# ---------- 3. pull, rebuild, restart ----------

step "Pulling latest code, rebuilding, and restarting (migrations run automatically on backend startup)"
update_lib_pull_build_restart "$current_branch" || die "Update failed partway through. Your pre-update backup is at: $host_backup_path"

step "Waiting for the app to become healthy"
if ! update_lib_wait_healthy "$APP_URL" 60; then
    echo "Timed out waiting for $APP_URL/api/health to respond." >&2
    echo "Check the logs with: docker compose logs backend" >&2
    echo "Your pre-update backup is still at: $host_backup_path" >&2
    exit 1
fi
echo " ready"

new_version=$(update_lib_current_version)

step "Update complete"
echo "Version: $current_version -> $new_version"
echo "Backup:  $host_backup_path"
echo
echo "If anything looks wrong, restore that backup from Settings -> Backup in the app"
echo "(this replaces all current data with what's in the backup), or roll back the code"
echo "with: git checkout ${local_head} && docker compose build && docker compose up -d"
