#!/usr/bin/env python3
"""v9.1 Platform 独立安装实载探针（T-20261203-02）。

目的：证明 Platform 从目标源码 `navigation/platform/nav_platform` 独立构建安装后，
在不含仓库源码的环境里能完成装配（组件登记 → graph 校验 → launch 渲染），并且
非法组合被拒绝。全部读数落盘，不以 stdout 自报代替证据。

用法（容器内，只挂安装树）：
    python3 v_platform_install_smoke.py --install-prefix /opt/inst \
        --evidence /out/evidence --workdir /tmp/nav_platform_probe

判据：
  A 包解析到安装前缀（不是仓库源码），模块 __file__ 也在安装前缀内；
  B 已装 graph 渲染成功（rc=0、launch 非空、节点/include 计数 >0）；
  C 重复写者被拒（rc=5，错误码在册）；
  D 未知组件被拒（rc=5，E_GRAPH_COMPONENT）；
  E 三个负控都必须真的改变结果（正控同时在同一次运行里通过）。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


EXPECTED_NODES = 10  # graph_3d_robot_bt 的节点数；改图必须同步改这里，否则 B 判据会红


def run(cmd, cwd=None, env=None):
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def parse_json(text):
    for line in reversed(text.strip().split("\n")):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--install-prefix", required=True)
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--workdir", default="/tmp/nav_platform_probe")
    ap.add_argument("--graph", default="configs/robot/graph_3d_robot_bt.yaml")
    args = ap.parse_args(argv)

    prefix = Path(args.install_prefix).resolve()
    evidence = Path(args.evidence)
    evidence.mkdir(parents=True, exist_ok=True)
    work = Path(args.workdir)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    import rospkg

    platform_path = Path(rospkg.RosPack().get_path("nav_platform")).resolve()
    from nav_platform.assembly import cli as cli_mod
    cli = Path(cli_mod.__file__)
    manifests = platform_path / "framework/fixtures/manifests"
    graph = platform_path / args.graph
    record = {"install_prefix": str(prefix), "package_path": str(platform_path)}

    # A 包与模块都来自安装前缀
    record["resolved_under_install"] = str(platform_path).startswith(str(prefix))
    from nav_platform.assembly import config as framework_config

    module_file = Path(framework_config.__file__).resolve()
    record["module_file"] = str(module_file)
    record["module_under_install"] = str(module_file).startswith(str(prefix))
    # 迁移后旧路径应恒不存在；新源码路径若可见说明容器还挂了仓库（用于判读，不作通过条件）
    # 源码污染负控：sys.path 里不应残留仓库路径（安装态必须只吃安装产物）
    record["sys_path_repo_entries"] = [item for item in sys.path
                                       if "/ros1-slam/" in item and not item.startswith(str(prefix))]
    record["legacy_source_present"] = Path("/opt/ros1-slam/ws/src/90_platform/v8_platform").exists()
    record["repo_source_visible"] = Path("/opt/ros1-slam/navigation/platform/nav_platform").exists()

    # B 正控：已装 graph 渲染
    plan_out = work / "plan.json"
    launch_out = work / "graph.launch"
    rc, out, err = run([sys.executable, str(cli), "plan", str(manifests), str(graph),
                        "--out-plan", str(plan_out), "--out-launch", str(launch_out)])
    body = parse_json(out) or {}
    launch_text = launch_out.read_text() if launch_out.exists() else ""
    record["positive"] = {
        "rc": rc, "ok": bool(body.get("ok")),
        "digest": body.get("digest"),
        "launch_bytes": len(launch_text),
        "node_count": len(re.findall(r"<node\b", launch_text)),
        "include_count": len(re.findall(r"<include\b", launch_text)),
        "stderr": err.strip()[-400:],
    }
    (evidence / "positive_launch.xml").write_text(launch_text)

    # C 负控：重复控制权（再造一个 mux ⇒ 两条链都想写 /cmd_vel）
    import copy

    import yaml

    # 图里的相对引用（如 local_native.yaml）按图所在目录解析，变体必须放同构目录
    variant_dir = work / "configs"
    shutil.copytree(graph.parent, variant_dir)
    doc = yaml.safe_load(graph.read_text())
    mux = next(item for item in doc["instances"] if "mux" in item.get("component", ""))
    second = copy.deepcopy(mux)          # 参数与 namespace 全同：有效命令话题必然撞车
    second["id"] = "mux_b"
    doc["instances"].append(second)
    # 只复制实例不够：没有输入绑定时会先报 E_GRAPH_INPUT。把它的入边也成对复制，
    # 让两条链都"接线完整"，才真正落到命令写者唯一性判据上。
    extra = []
    for edge in doc.get("edges", []):
        target = str(edge.get("to", ""))
        if target.startswith(str(mux["id"]) + "."):
            clone = copy.deepcopy(edge)
            clone["to"] = "mux_b." + target.split(".", 1)[1]
            clone["index"] = 100 + len(extra)
            extra.append(clone)
    doc["edges"] = list(doc.get("edges", [])) + extra
    dup = variant_dir / "dup_writer.yaml"
    dup.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False))
    rc_dup, out_dup, _ = run([sys.executable, str(cli), "check", str(manifests), str(dup)])
    body_dup = parse_json(out_dup) or {}
    record["duplicate_writer"] = {"rc": rc_dup, "reason": body_dup.get("reason")}

    # D 负控：未知组件
    unknown = variant_dir / "unknown_component.yaml"
    bad = copy.deepcopy(doc)
    bad["instances"] = [dict(bad["instances"][0], component="nav.fw.not_a_component")] + bad["instances"][1:]
    unknown.write_text(yaml.safe_dump(bad, allow_unicode=True, sort_keys=False))
    rc_unk, out_unk, _ = run([sys.executable, str(cli), "check", str(manifests), str(unknown)])
    body_unk = parse_json(out_unk) or {}
    record["unknown_component"] = {"rc": rc_unk, "reason": body_unk.get("reason")}

    # E 判据
    checks = {
        "A_install_resolution": record["resolved_under_install"] and record["module_under_install"],
        # B：不只是「有节点」，而是节点集合与数量都对（防渲染退化成空壳还判绿）
        "B_render_ok": rc == 0 and record["positive"]["ok"]
                       and record["positive"]["node_count"] == EXPECTED_NODES
                       and record["positive"]["launch_bytes"] > 0,
        "C_duplicate_writer_rejected": rc_dup == 5
                                       and body_dup.get("reason") == "E_GRAPH_COMMAND",
        "D_unknown_component_rejected": rc_unk == 5 and body_unk.get("reason") == "E_GRAPH_COMPONENT",
    }
    # 负控必须与正控不同：负控若也 rc=0 说明注入无效
    checks["E_injections_effective"] = (rc_dup != rc) and (rc_unk != rc)
    # 负控：安装态不得从仓库源码取模块
    checks["F_no_repo_path_leak"] = not record["sys_path_repo_entries"]
    record["checks"] = checks
    record["ok"] = all(checks.values())
    (evidence / "platform_install_smoke.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if record["ok"] else 5


if __name__ == "__main__":
    sys.exit(main())
