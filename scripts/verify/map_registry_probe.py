#!/usr/bin/env python3
"""Probe installed map registry consumption for the active M2 app (read-only)."""
import hashlib
import json
import os
from pathlib import Path

import nav_maps
from nav_maps import registry as map_registry
import nav_platform
from nav_platform.assembly import app_config

repo = Path(os.environ.get("NAV_ASSET_ROOT") or os.getcwd())
app = Path(os.environ.get(
    "MAP_APP",
    repo / "navigation/platform/nav_platform/framework/fixtures/apps/m2_far_est_r401c.yaml"))
resolved = app_config.load_app(app, root=repo)
entry = resolved["map_entry"]
map_path = Path(resolved["map_path"])
actual = hashlib.sha256(map_path.read_bytes()).hexdigest()
result = {
    "nav_platform": str(Path(nav_platform.__file__).resolve()),
    "nav_maps": str(Path(nav_maps.__file__).resolve()),
    "app": str(app),
    "map_entry": entry,
    "map_path": str(map_path),
    "registry_sha256": entry["sha256"],
    "actual_sha256": actual,
    "sha_match": actual == entry["sha256"],
    "task": str(resolved["task_path"]),
    "task_map": (resolved["task"].get("map") or {}),
    "registry": str(repo / "data/maps/registry.json"),
}
registry = map_registry.load_registry(root=repo)
checks, failures = [], []
for item in registry["maps"]:
    try:
        map_registry.load_map(item, root=repo)
        checks.append({"map_id": item["map_id"], "version": item["version"], "status": "OK"})
    except Exception as error:
        failures.append({"map_id": item["map_id"], "version": item["version"],
                         "path": item["path"], "error": repr(error)})
result["registry_entries"] = len(registry["maps"])
result["registry_ok"] = len(checks)
result["registry_failures"] = failures
print(json.dumps(result, indent=2, ensure_ascii=False))