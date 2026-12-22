#!/usr/bin/env python3
"""安装前缀身份校验（唯一实现）：容器入口与运行环境加载都调它，避免两套判据。

用法: verify_install.py <install_prefix>；通过 exit 0，失败打印原因并 exit 2。
"""
import hashlib
import json
from pathlib import Path
import sys

prefix = Path(sys.argv[1])

def read(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"invalid installation metadata or output: {path}")
    return path.read_bytes()

try:
    profile = prefix.parent
    if not (profile / "identity.json").is_file():
        profile = prefix.parent / ".profiles" / "x86_sim"
    identity_data = read(profile / "identity.json")
    identity = json.loads(identity_data)
    ready = json.loads(read(profile / "install.ready.json"))
    if (prefix.name != "install" or str(prefix) != ready["install_prefix"]
            or str(prefix) != identity["paths"]["install"]
            or identity["target"] != "x86_sim" or identity["ros_distro"] != "noetic"):
        raise ValueError("expected an x86_sim Navigation installation")
    for data, field in ((identity_data, "identity_sha256"),
                        (read(prefix / "setup.bash"), "setup_sha256")):
        if hashlib.sha256(data).hexdigest() != ready[field]:
            raise ValueError(f"installation digest mismatch: {field}")
    if "python_inventory_sha256" in ready:
        inventory = read(prefix / "python_packages.sha256")
        if hashlib.sha256(inventory).hexdigest() != ready["python_inventory_sha256"]:
            raise ValueError("public Python inventory digest mismatch")
except (OSError, ValueError, KeyError, TypeError) as exc:
    print(f"[verify_install] {exc}", file=sys.stderr)
    raise SystemExit(2)
raise SystemExit(0)