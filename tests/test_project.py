#!/usr/bin/env python3
"""Offline checks for the public checker + config. No network."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    config = json.loads((ROOT / "config" / "apps.json").read_text(encoding="utf-8"))
    assert len(config["apps"]) == 9
    assert [a["id"] for a in config["apps"] if a["enabled"]] == ["youtube"]
    assert config["source_order"] == ["cache", "apkpure", "apkmirror", "uptodown", "apkcube"]
    # Public repo must never reference signing secrets.
    checker_text = (ROOT / "scripts" / "check_updates.py").read_text(encoding="utf-8")
    assert "SIGNING_" not in checker_text

    checker = load_module("check_updates", ROOT / "scripts" / "check_updates.py")
    assert checker.is_stable_version("1.15.0")
    assert not checker.is_stable_version("1.16.0-rc.1")
    index = {"releases": [
        {"version": "1.15.0", "prerelease": False, "created_at": "2026-12-01"},
        {"version": "1.16.0", "prerelease": True, "created_at": "2026-12-20"},
    ]}
    assert checker.latest_stable_release(index)["version"] == "1.15.0"
    release = {"patches": [{"compatibility": [
        {"package": "com.google.android.youtube", "versions": ["20.26.46", "21.37.42"]}]}]}
    assert checker.supported_stock_version(release, "com.google.android.youtube") == "21.37.42"
    assert checker.release_tag("youtube", "21.37.42", "1.15.0") == "youtube-21.37.42-1.15.0"
    print("All public project checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
