#!/usr/bin/env python3
"""Measure first-layer assembly on a verified installation in a private ROS domain."""

import argparse
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import xmlrpc.client
from xml.parsers.expat import ExpatError


FIXTURES = Path("navigation/platform/nav_platform/framework/fixtures/apps")
ASSEMBLY_CHECKS = (
    "assembly_ready", "map_configured", "global_path", "local_arrived",
    "carrier_at_local_goal", "markers_published",
)
SESSION_ENV = "NAV_LAYER1_PROBE_SESSION"
CLEANUP_TIMEOUT_S = 85


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_install(repo, app_arg):
    prefix_value = os.environ.get("NAV_INSTALL_PREFIX")
    if not prefix_value:
        raise ValueError("NAV_INSTALL_PREFIX is required")
    prefix = Path(prefix_value)
    verifier = repo / "docker/verify_install.py"
    subprocess.run([sys.executable, str(verifier), str(prefix)], check=True)
    if os.environ.get("CMAKE_PREFIX_PATH", "").split(os.pathsep)[0] != str(prefix):
        raise ValueError("source the selected installation before running the probe")
    package = prefix / "share/nav_platform"
    package_lookup = subprocess.run(
        ["rospack", "find", "nav_platform"], capture_output=True, text=True, check=True,
    )
    if Path(package_lookup.stdout.strip()).resolve() != package:
        raise ValueError("nav_platform resolves outside the selected installation")
    runner = package / "framework/nodes/app_runner.py"
    app_arg = Path(app_arg)
    if app_arg.parent not in (Path("."), FIXTURES):
        raise ValueError("select an installed app by fixture name")
    app = package / "framework/fixtures/apps" / app_arg.name
    for path in (runner, app):
        if path != path.resolve() or not path.is_file():
            raise ValueError("missing or noncanonical installed input: %s" % path)
    profile = prefix.parent
    identity = json.loads((profile / "identity.json").read_text())
    return runner, app, {
        "prefix": str(prefix),
        "build_key": (identity.get("generation") or {}).get("build_key", ""),
        "identity_sha256": digest(profile / "identity.json"),
        "ready_sha256": digest(profile / "install.ready.json"),
        "runner_sha256": digest(runner),
        "app_sha256": digest(app),
    }


def listening(port):
    with socket.socket() as client:
        client.settimeout(.25)
        return client.connect_ex(("127.0.0.1", port)) == 0


def has_session(process, token):
    try:
        return (SESSION_ENV + "=" + token).encode() in (process / "environ").read_bytes().split(b"\0")
    except OSError:
        return False


def session_pids(token):
    return sorted(
        int(path.name) for path in Path("/proc").iterdir()
        if path.name.isdecimal() and has_session(path, token)
    )


def master_call(port, method):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=.5)
    try:
        data = xmlrpc.client.dumps(("/layer1_probe",), methodname=method)
        conn.request("POST", "/RPC2", data, {"Content-Type": "text/xml"})
        response = conn.getresponse()
        if response.status != 200:
            return None
        reply, _ = xmlrpc.client.loads(response.read())
        code, _, value = reply[0]
        return value if code == 1 else None
    except (OSError, ValueError, http.client.HTTPException, xmlrpc.client.Error, ExpatError):
        return None
    finally:
        conn.close()


def arrival(result):
    # An observed pose in the task's position tolerance is one part of task
    # acceptance. The assembly runner does not certify yaw, stop or task state.
    goal = result.get("task_resolved", {}).get("goal") or {}
    tolerance = (goal.get("tolerance") or {}).get("position_m")
    pose, target = result.get("carrier_final"), goal.get("xyz")
    distance = math.dist(pose, target) if pose is not None and target is not None else None
    within = distance <= tolerance if distance is not None and tolerance is not None else None
    return {
        "local_arrived": result.get("checks", {}).get("local_arrived"),
        "local_goal_xy_distance_m": result.get("carrier_distance_to_local_goal_m"),
        "task_goal_distance_m": distance,
        "task_position_tolerance_m": tolerance,
        "task_position_within_tolerance": within,
        "formal_task_acceptance": "not_evaluated",
    }


def observe_run(args, directory, payload, interrupted):
    repo = Path(args.repo).resolve()
    runner, app, payload["installation"] = resolve_install(repo, args.app)
    token = directory.name
    ports = (args.port, args.port + 1)
    payload.update(runner_path=str(runner), app_path=str(app),
                   ros_master="http://127.0.0.1:%d" % ports[0],
                   gazebo_master="http://127.0.0.1:%d" % ports[1])
    if any(listening(port) for port in ports):
        raise ValueError("requested ROS/Gazebo domain is already in use")
    result_file = directory / "runner.json"
    log = directory / "runner.log"
    trace = directory / "trace.json"
    command = [
        sys.executable, str(runner), "--app", str(app), "--execute",
        "--port", str(args.port), "--timeout-s", str(args.timeout),
        "--out", str(result_file), "--trace-out", str(trace),
    ]
    env = dict(os.environ, ROS1_SLAM_ROOT=str(repo), **{SESSION_ENV: token})
    env.setdefault("NAV_ASSET_ROOT", str(repo))
    payload["command"] = command
    deadline = time.monotonic() + args.wall_timeout
    master_pid = None
    state = None
    with log.open("xb") as stream:
        proc = subprocess.Popen(command, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                start_new_session=True)
        payload["runner_pid"] = proc.pid
        try:
            while proc.poll() is None and not interrupted[0] and time.monotonic() < deadline:
                pid = master_call(args.port, "getPid")
                if isinstance(pid, int) and pid > 0 and has_session(Path("/proc") / str(pid), token):
                    master_pid = pid
                    latest = master_call(args.port, "getSystemState")
                    if latest and (state is None or sum(map(len, latest)) >= sum(map(len, state))):
                        state = latest
                time.sleep(.2)
        finally:
            if proc.poll() is None:
                payload["stop_reason"] = ("signal_%d" % interrupted[0] if interrupted[0]
                                          else "wall_timeout")
                try:
                    proc.send_signal(signal.SIGINT)
                    proc.wait(timeout=CLEANUP_TIMEOUT_S)
                except subprocess.TimeoutExpired:
                    payload["cleanup_timeout"] = True
                except ProcessLookupError:
                    proc.wait()
            payload["runner_returncode"] = proc.poll()
            payload["ros_master_pid"] = master_pid
            payload["ros_system_state"] = state
            payload["session_pids_remaining"] = session_pids(token)
            payload["listening_ports_remaining"] = [port for port in ports if listening(port)]

    if result_file.is_file():
        result = json.loads(result_file.read_text())
        payload["runner_result_sha256"] = digest(result_file)
        payload["runner"] = result
        payload["arrival"] = arrival(result)
    else:
        result = {}
    if trace.is_file():
        value = json.loads(trace.read_text())
        meta = value["metadata"]
        if meta.get("app") == str(app) and meta.get("port") == args.port:
            payload["trace"] = {"sha256": digest(trace), "events": len(value["events"]),
                                "capture_ok": value["capture_ok"]}
    payload["assembly_passed"] = (
        payload["runner_returncode"] == 0 and not payload.get("stop_reason")
        and result.get("scope") == "navigation_app_execute" and result.get("app") == str(app)
        and result.get("ok") is True and not result.get("stop_error")
        and all(result.get("checks", {}).get(check) is True for check in ASSEMBLY_CHECKS)
        and state is not None and payload.get("trace", {}).get("capture_ok") is True
        and not payload["session_pids_remaining"] and not payload["listening_ports_remaining"]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--app", default="nist_sensor_3d.yaml")
    parser.add_argument("--port", type=int, default=11537)
    parser.add_argument("--timeout", type=float, default=90., help="runner navigation budget in seconds")
    parser.add_argument("--wall-timeout", type=float, help="total probe budget before graceful interrupt")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, help="optional second copy of the evidence summary")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65534:
        parser.error("--port must leave room for the consecutive Gazebo port")
    if args.wall_timeout is None:
        args.wall_timeout = args.timeout + 165
    if not all(math.isfinite(v) and v > 0 for v in (args.timeout, args.wall_timeout)):
        parser.error("timeouts must be finite and positive")

    outputs = [args.out.absolute()]
    if args.evidence is not None and args.evidence.absolute() != outputs[0]:
        outputs.append(args.evidence.absolute())
    for path in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() or path.is_symlink():
            parser.error("evidence already exists: %s" % path)
    directory = Path(tempfile.mkdtemp(prefix="layer1-", dir=outputs[0].parent))
    payload = {"schema": "navigation_layer1_probe/v2", "scope": "first_layer_assembly",
               "session": directory.name, "artifacts": str(directory), "assembly_passed": False,
               "runner_returncode": None, "probe_sha256": digest(Path(__file__))}
    interrupted = [0]

    def stop(signum, _frame):
        interrupted[0] = signum

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        observe_run(args, directory, payload, interrupted)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        payload["probe_error"] = str(error)
    payload["probe_returncode"] = 0 if payload["assembly_passed"] else 1
    for path in outputs:
        with path.open("x", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    print(json.dumps({key: payload.get(key) for key in
                     ("session", "assembly_passed", "runner_returncode", "arrival",
                      "stop_reason", "probe_error", "artifacts")}, ensure_ascii=False))
    return payload["probe_returncode"]


if __name__ == "__main__":
    sys.exit(main())
