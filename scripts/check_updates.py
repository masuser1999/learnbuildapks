#!/usr/bin/env python3
"""learnbuildapks checker (public repo).

Runs every 30 minutes. For each ENABLED app in config/apps.json it reads the
latest STABLE patch-bundle metadata and the exact stock version that bundle
supports, then decides whether a build is needed:

- If PRIVATE_REPO_TOKEN is set, it checks the private repo's releases: if a
  release for app + stock version + bundle version already exists, skip;
  otherwise dispatch the private build workflow for that app.
- Without the token it only records what it saw in state/last-built.json and
  reports changes; it cannot dispatch anything.

It never downloads stock APKs, never patches, and holds no signing secrets.
Standard library only.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "apps.json"
STATE_PATH = ROOT / "state" / "last-built.json"
USER_AGENT = "learnbuildapks-checker/1.0 (+https://github.com/masuser1999/learnbuildapks)"
UNSTABLE_MARKERS = ("beta", "alpha", "dev", "rc", "pre", "snapshot", "nightly")


def log(message):
    print(message, flush=True)


def http_get_json(url, token=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def is_stable_version(version):
    lowered = str(version).lower()
    return not any(marker in lowered for marker in UNSTABLE_MARKERS)


def version_key(version):
    """Natural-sort key: numeric chunks compare numerically, text lexically."""
    parts = re.split(r"(\d+)", str(version))
    return tuple((0, int(part)) if part.isdigit() else (1, part) for part in parts if part != "")


def latest_stable_release(index):
    """Pick the newest stable release from a Reseam patches.json index."""
    releases = index.get("releases") or []
    stable = [
        release
        for release in releases
        if not release.get("prerelease") and is_stable_version(release.get("version", ""))
    ]
    if not stable:
        return None
    return max(stable, key=lambda r: (str(r.get("created_at", "")), version_key(r.get("version", ""))))


def supported_stock_version(release, package):
    """Exact stock version the bundle declares for a package, or None.

    The patches.json catalog lists patches with compatibility info. We collect
    every declared version for the exact package and take the maximum, which
    is the newest stock version the bundle supports. None means the bundle
    pins no version for this package (e.g. madkarma Google Photos).
    """
    versions = set()
    catalog = release.get("patches") or release.get("catalog") or []
    if isinstance(catalog, dict):
        catalog = list(catalog.values())
    for patch in catalog:
        if not isinstance(patch, dict):
            continue
        compatibility = patch.get("compatibility") or patch.get("compatible_packages") or []
        if isinstance(compatibility, dict):
            compatibility = [{"package": name, "versions": value} for name, value in compatibility.items()]
        for entry in compatibility:
            if not isinstance(entry, dict):
                continue
            if entry.get("package") != package and entry.get("name") != package:
                continue
            for version in entry.get("versions") or []:
                if version:
                    versions.add(str(version))
    if not versions:
        return None
    return max(versions, key=version_key)


def reseam_bundle_info(provider, app):
    index = http_get_json(provider["index_url"])
    release = latest_stable_release(index)
    if release is None:
        raise RuntimeError(f"no stable release in index {provider['index_url']}")
    return {
        "bundle_version": str(release.get("version")),
        "stock_version": supported_stock_version(release, app["package"]),
    }


def github_bundle_info(provider, app):
    """Morphe/jasonwu: bundle version from GitHub releases.

    The supported stock version is only known after running the Morphe CLI
    against the .mpp bundle, which happens in the private build. The checker
    therefore compares bundle versions only for this provider.
    """
    releases = http_get_json(f"https://api.github.com/repos/{provider['github_repo']}/releases?per_page=30")
    stable = [
        release
        for release in releases
        if not release.get("draft") and not release.get("prerelease") and is_stable_version(release.get("tag_name", ""))
    ]
    if not stable:
        raise RuntimeError(f"no stable release for {provider['github_repo']}")
    latest = max(stable, key=lambda r: str(r.get("published_at", "")))
    return {"bundle_version": str(latest.get("tag_name")).lstrip("v"), "stock_version": None}


def release_tag(app_id, stock_version, bundle_version):
    def clean(value):
        return re.sub(r"[^A-Za-z0-9._-]+", "-", str(value))

    return f"{app_id}-{clean(stock_version or 'unknown')}-{clean(bundle_version)}"


def private_release_exists(private_repo, app_id, bundle_version, token):
    """True if a private release for this app + bundle version has an APK.

    Release tags are <app>-<stock version>-<bundle version>. The stock
    version is pinned by the bundle, so a new stock version only appears
    with a new bundle version; matching on the bundle suffix is enough.
    """
    suffix = "-" + re.sub(r"[^A-Za-z0-9._-]+", "-", str(bundle_version))
    url = f"https://api.github.com/repos/{private_repo}/releases?per_page=100"
    for release in http_get_json(url, token=token):
        tag = release.get("tag_name", "")
        if tag.startswith(f"{app_id}-") and tag.endswith(suffix):
            if any(asset.get("name", "").endswith(".apk") for asset in release.get("assets", [])):
                return True
    return False


def dispatch_private_build(private_repo, app_id, token):
    url = f"https://api.github.com/repos/{private_repo}/actions/workflows/build.yml/dispatches"
    body = json.dumps({"ref": "main", "inputs": {"app": app_id, "force_rebuild": "false"}}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status not in (200, 201, 204):
            raise RuntimeError(f"dispatch returned HTTP {response.status}")


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def main():
    config = load_json(CONFIG_PATH, None)
    if config is None:
        log(f"[!] Cannot read {CONFIG_PATH}")
        return 1
    state = load_json(STATE_PATH, {"apps": {}})
    token = os.environ.get("PRIVATE_REPO_TOKEN", "").strip()
    private_repo = config["project"]["private_repo"]
    failures = 0

    for app in config["apps"]:
        if not app.get("enabled"):
            log(f"[=] {app['name']}: disabled, skipping")
            continue
        provider = config["providers"][app["provider"]]
        try:
            if provider["kind"] == "reseam":
                info = reseam_bundle_info(provider, app)
            else:
                info = github_bundle_info(provider, app)
        except Exception as error:  # noqa: BLE001 - report and continue with other apps
            failures += 1
            log(f"[!] {app['name']}: could not read bundle metadata: {error}")
            continue

        log(
            f"[+] {app['name']}: bundle {provider['bundle_name']} {info['bundle_version']} "
            "(pinned stock version is resolved by the private build)"
        )
        previous = state["apps"].get(app["id"], {})
        changed = (
            previous.get("bundle_version") != info["bundle_version"]
            or previous.get("stock_version") != info["stock_version"]
        )
        state["apps"][app["id"]] = info

        if not token:
            log(
                f"[=] {app['name']}: {'changed since last check' if changed else 'no change'}; "
                "PRIVATE_REPO_TOKEN not set, so no build was dispatched"
            )
            continue

        try:
            if private_release_exists(private_repo, app["id"], info["bundle_version"], token):
                log(f"[=] {app['name']}: release for bundle {info['bundle_version']} already exists, skipping")
            else:
                dispatch_private_build(private_repo, app["id"], token)
                log(f"[+] {app['name']}: dispatched private build for bundle {info['bundle_version']}")
        except Exception as error:  # noqa: BLE001
            failures += 1
            log(f"[!] {app['name']}: dispatch check failed: {error}")

    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
