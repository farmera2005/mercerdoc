"""Current app version, and a best-effort check against GitHub for a newer
release. The check is informational only -- installing an update is always a
manual, admin-run step (see update.sh at the repo root), never triggered from
here. If this repo is private, rate-limited, or unreachable (air-gapped
deployments), the check simply reports that it couldn't tell -- that's an
expected, non-error outcome, not a failure.
"""

from pathlib import Path

import httpx

VERSION_FILE = Path(__file__).resolve().parent.parent.parent / "VERSION"
GITHUB_REPO = "farmera2005/mercerdoc"
GITHUB_API = f"https://api.github.com/repos/{GITHUB_REPO}"


def get_current_version() -> str:
    try:
        return VERSION_FILE.read_text().strip()
    except FileNotFoundError:
        return "unknown"


def _normalize(tag: str) -> str:
    return tag.lstrip("vV")


def check_latest_release() -> dict:
    """Returns a dict with keys: checked, latest, url, reason.

    checked=True means we got an answer from GitHub (latest/url populated);
    checked=False means we couldn't determine anything (reason explains why).
    This is a simple string comparison against the current version, not real
    semver ordering -- adequate for "is there something newer to look at",
    not a guarantee of monotonic version ordering.
    """
    try:
        with httpx.Client(timeout=5.0, headers={"Accept": "application/vnd.github+json"}) as client:
            resp = client.get(f"{GITHUB_API}/releases/latest")
            if resp.status_code == 200:
                data = resp.json()
                return {"checked": True, "latest": data.get("tag_name"), "url": data.get("html_url"), "reason": None}

            resp = client.get(f"{GITHUB_API}/tags")
            if resp.status_code == 200:
                tags = resp.json()
                if tags:
                    return {"checked": True, "latest": tags[0].get("name"), "url": None, "reason": None}
                return {
                    "checked": False,
                    "latest": None,
                    "url": None,
                    "reason": "This repository has no tagged releases yet.",
                }

            return {
                "checked": False,
                "latest": None,
                "url": None,
                "reason": (
                    "Could not reach GitHub for release info (the repository may be private, "
                    "or GitHub's API is rate-limiting this server)."
                ),
            }
    except httpx.HTTPError:
        return {
            "checked": False,
            "latest": None,
            "url": None,
            "reason": "Network error while checking for updates.",
        }


def update_available(current: str, latest: str | None) -> bool | None:
    if latest is None:
        return None
    return _normalize(latest) != _normalize(current)
