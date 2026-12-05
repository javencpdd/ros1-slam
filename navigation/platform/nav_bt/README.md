# nav_bt · ROS1 behavior-tree orchestration

Updated 2026-11-21. BT owns mission order, cancellation and bounded recovery.
`bt_navigation.launch` replaces the MBF server path with a guarded ROS1
`move_base` action backend using the existing GlobalPlanner, TEB and costmap
plugins. No planning algorithm is reimplemented. The existing topic-based V8/SCAN
trees remain separate backends; planar integration does not certify 3D or hardware.

## Package name and portability (2026-11-23)

`lite3` in this package name denotes the **deployment domain** and a historical
package name. It does **not** mean the BT orchestration algorithm must depend on
Lite3 hardware.

- The manifest component ID `v8.fw.bt_console` is the more general logical identity.
- Current code still carries Lite3-specific default bindings (see `stop_topic`),
  so cross-robot reuse requires checking the actual launch/config and dependencies.
- Re-evaluate a generic package (plus a compatibility migration) only when a
  second robot model is supported.
- Keep the `stop_topic` default as it is: that topic has a real subscriber on the
  stop path, so neutralising the name would publish a stop command nobody hears.

## Native navigation execution

Use a TOP-level 3D entry (for example `lite3_bringup/mode_sim_bt.launch`) in an
approved isolated simulation window; it includes the backend, BT adapter and
safety mux. RViz goals via `/move_base_simple/goal` enter BT, not the backend.
The real navigation entry retains disabled motion/BT defaults and the required
real profile; do not launch it on hardware without its work order.

- Input remains `/v8/bt/goal` or `/v8/bt/goal_mission`; results are scoped by BT sequence.
- The internal JSON goal has `seq, session, frame, x, y, z, qx, qy, qz, qw`.
  Numbers may be decimal strings; ROS `Header.seq` is not an application ID.
- Internal JSON cancel has `seq, goal_seq, session, scope, reason`; `seq` is the
  cancellation request ID. Empty reason is valid. Cancel fences a delayed goal.
- Result wire: `<goal_seq>:ok` or `<goal_seq>:fail:<reason>`. Failure and reason
  travel atomically; a late diagnostic cannot change the recovery decision.
- `StopExecutor` confirms downstream termination before dwell or recovery.
  Missing/failed acknowledgment blocks further goals, rather than claiming success.
- Candidate velocity passes the action/lease/wall-age gate before the existing
  safety mux. Lease loss, LOST, cancellation timeout or changed BT session latch
  the adapter. Restart the complete backend/BT/adapter launch together; no component
  is independently respawned. Caller IDs are ownership checks, not authentication.
- Backend automatic recovery is disabled. BT applies bounded retry/replan/abort;
  no blind spin/back-up is enabled. TEB's MBF interface-package dependency remains,
  but `mbf_costmap_nav` is not a running server in this path.

`check_bt.sh` runs protocol and wiring tests. `test_bt_navigation_runtime.py`
verifies the real action/result/cancel/mux chain under a registered simulation
window; static tests alone are not execution evidence.

The following topic-tree notes describe the separate `bt_console.launch` path.

## Dependency

BehaviorTree.CPP 3.8.8 is built for GCC 9 (BT.CPP 4.x needs a newer libstdc++
for floating-point `from_chars`). The build looks for `/opt/btcpp_v3` first (the
in-image prefix installed by the `btcpp` stage in `docker/Dockerfile`), and falls
back to the host-mounted `/opt/ros1-slam/opt/btcpp_v3` used by the sim-viz
container.  The robot image therefore no longer depends on a host mount.

Use the reproducible bootstrap (host, needs the sim-viz container running):

```bash
bash scripts/ops/bootstrap_bt_demo.sh --check
bash scripts/ops/bootstrap_bt_demo.sh --build   # BT.CPP + nav_bt
bash scripts/ops/bootstrap_bt_demo.sh --groot2  # optional host Groot2 AppImage
```

The script pins the BT.CPP source SHA256 and Groot2 1.9.0 AppImage SHA256 and
fails closed on a mismatch. Manual build (inside `ros1-slam-sim-viz`):

```bash
cd /tmp
curl -L --fail -o btcpp_v3.tar.gz \
  https://gh-proxy.com/https://github.com/BehaviorTree/BehaviorTree.CPP/archive/refs/tags/3.8.8.tar.gz
tar xzf btcpp_v3.tar.gz
cd BehaviorTree.CPP-3.8.8
cmake -S . -B build \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/opt/ros1-slam/opt/btcpp_v3 \
  -DBUILD_EXAMPLES=OFF -DBUILD_UNIT_TESTS=OFF -DBUILD_TOOLS=OFF \
  -DBUILD_MANUAL_SELECTOR=OFF
cmake --build build -j4
cmake --install build
```

Build this package:

```bash
# Inside the simulation container: preserve the target-owned source view/cache.
JOBS=8 bash /opt/ros1-slam/docker/build.sh
```

## Run

The default tree is `trees/navigate_with_planner.xml` (Nav2-style orchestration);
the legacy single-goal tree can be selected with `tree_file:=...`:

```bash
roslaunch nav_bt bt_console.launch
# legacy: roslaunch nav_bt bt_console.launch \
#   tree_file:=/opt/ros1-slam/navigation/platform/nav_bt/trees/navigate_single_goal.xml
```

Topics:

- input goal: `/v8/bt/goal` (`geometry_msgs/PoseStamped`, FIFO queue)
- planner input: `/v8/global/goal` (BT `RequestPath` publishes; `lite3_global_planning/topic_node.py` subscribes)
- planner status: `/global_path/status` (`std_msgs/String`, JSON `ok`/`points`/`reason`)
- planner geometry: `/global_path` (`nav_msgs/Path`, latched; the polyline
  length sizes the arrival budget — see below)
- BT request: `/v8/bt/goal_request` (BT `FollowPath` publishes, via the goal gate)
- final goal: `/v8/3d/global/goal` (only `goal_gate` writes it; stale/missing lease drops requests)
- lease heartbeat: `/v8/bt/lease` (`std_msgs/Bool`, 2 Hz while BT is alive)
- arrival feedback: `/v8/local/pose` (pose mode) or an optional executor ack
- stop: zero Twist on `/lite3/teleop/app_cmd_vel` (through the safety mux)
- status: `/v8/bt/status` (JSON: nodes, event, queue_depth, current_seq, path_state)

## Configuration profiles

`launch/bt_console.launch` takes `profile:=demo` (default) and loads
`config/bt_console_<profile>.yaml`.  A profile carries **wiring only** (topics,
queue size, optional executor ack topic).  Tree ports — arrival distance,
arrival/path timeout, dwell — stay in the XML, and every physical value needs a
signed work order (`note/10:4`, `note/11`).

`config/bt_console_real.yaml.template` is a skeleton and is **not** loadable:
`profile:=real` fails closed unless you copy it to `bt_console_real.yaml` after
confirming the wiring.  `scripts/console/test_bt_config.py` enforces that
profile keys + launch `<param>` names cover exactly the keys the node reads, and
that the real profile contains no numeric physical value.

## Goal publisher allow-list (demo only)

`goal_gate.py` forwards a `/v8/bt/goal_request` only when BOTH hold:

1. the publisher's ROS1 `callerid` is in `~allowed_callers` (default
   `/bt_console`, declared in `bt_console.launch`), and
2. the BT lease is fresh (`~require_lease`, 1 s timeout).

`~require_acl` defaults to true.  A missing/empty callerid is refused, and an
explicitly empty `~allowed_callers` refuses everything: it is fail closed,
not a wildcard.  The decision lives in `goal_gate_policy.py` (pure stdlib, no
ROS import) so it can be tested on a host without a sourced environment;
`test_goal_gate_policy.py` also asserts the wiring, i.e. that `on_request`
calls the policy before publishing.  `scripts/console/check_console.sh` runs
those tests as a standing check.

BOUNDARY — read before treating this as security:

- ROS1 `callerid` comes from the connection header and is trivially spoofable.
  This is demo-plane writer ownership (which node may ask for a goal), NOT
  authentication.  It does not contradict the decision that the console agent
  keeps trusting the LAN: that is the network side, this is the ROS topic side.
- The lease topic `/v8/bt/lease` is NOT publisher-checked in this slice.
- Formal / EVT / real-robot paths are unchanged; they stay on the work order.

## Nav2-style orchestration

The tree decides WHEN to request a global path, WHEN to dispatch a goal to the
downstream executor, WHEN to dwell and WHEN to recover.  It never computes a
path and never writes a command velocity other than the zero stop.  This is the
BT's orchestration role, not a replacement for MBF / the V8 3D planner.

| tree node | Nav2 analogue | what it actually does here |
|---|---|---|
| `WaitForGoal` | goal intake | dequeues the next FIFO goal |
| `RequestPath` | `ComputePathToPose` | publishes the goal on `/v8/global/goal`, invalidates the previous path status |
| `WaitForPath` | path result | waits on `/global_path/status`; transient reasons are not failures, terminal refusal / timeout fails the goal |
| `FollowPath` | `FollowPath` | dispatches the goal through the goal gate; local trajectory and velocity stay downstream |
| `WaitArrival` | goal feedback | pose mode, or an optional executor ack |
| `Dwell` | `Wait` | deliberate pause between goals (default 1 s) |
| `RecoveryStop` | recovery branch | zero command, invalidate the stale path, advance to the next goal |

Goals arriving on `/v8/bt/goal` are queued FIFO instead of overwriting a single
slot: a fast multi-goal submission used to collapse into the last goal only.
`~queue_max` defaults to 16; a full queue **refuses** the new goal and drops
nothing.  After a Sequence completes, the next tick returns to `WaitForGoal`.
The status JSON reports `queue_depth`, `goal_seq`, `current_seq`, `outcome`,
`outcome_seq`, `path_state`, `path_points` and `planner_mode`.

`outcome` is the **persisted** terminal result of the current goal
(`reached` / `failed` / empty), cleared only when the next goal is dequeued;
`outcome_seq` is its `current_seq`.  It exists because `event` is overwritten
by `dwell` / `stop` inside a single tick, so a 2 Hz subscriber never observed
`reached` and the console mission never advanced.  This was caught by a live
browser + rosbridge + BT run (see `note/进度/v8/M5/26-11-10/BT回执活体实测.md`).
The console prefers `outcome` and falls back to `event` for older builds.

Path status protocol: `lite3_global_planning/topic_node.py` publishes JSON built with
`json.dumps`, e.g. `{"ok": true, "points": 12}` or
`{"ok": false, "reason": "E_PLAN_RUNNING"}`.  Only `ok=true` with `points>0`
releases `FollowPath`.  `E_PLAN_RUNNING` / `E_PLAN_NOT_READY` /
`E_PLAN_CANCELLED_REQUESTED` are transient; other failures end the goal.
Malformed status is ignored rather than guessed.

There are three arrival modes:

| mode | when | who decides the goal is done |
|---|---|---|
| `pose` (default) | `~planner_result_topic` and `~arrival_topic` empty | BT compares `/v8/local/pose` with the goal (0.25 m, budget from path length, floor 60 s) |
| `signal` | `~arrival_topic` set | an external owner publishes `std_msgs/Bool` (SCAN: `/lite3/scan/arrived`); reset when a new goal is dequeued |
| `ack` | `~planner_result_topic` set | downstream executor publishes the result |

`~arrival_topic` and `~planner_result_topic` are mutually exclusive (the node
refuses to start with both).  In signal mode the goal can only be completed by
a true signal or the budget timeout; the signal itself never fails a goal.

The pose-mode budget is `max(tree timeout, path_length / ~arrival_speed_floor_mps)`,
frozen at `WaitArrival::onStart` from the latest `/global_path` polyline.  The
tree value stays the floor, so short goals behave exactly as before; the ramp
(10.0 m polyline incl. step verticals, 141 s wall at RTF 0.45 on 2026-11-12)
gets ~502 s at the default floor 0.02 m/s instead of failing at 60 s while
0.157 m from the goal.  The budget is frozen per arrival on purpose: the
planner replans from the moving start, so a per-tick recompute would shrink
the budget below the elapsed time mid-leg.  An empty `Path`
(`lite3_global_planning/topic_node.py` refusal/cancel marker) does not lend its length to
the next arrival.  Set `~arrival_speed_floor_mps:=0` to disable scaling and
keep the pure tree timeout.

Ack wire format is `std_msgs/String` with `<goal_seq>:ok` or `<goal_seq>:fail`.
Only an `ok` ack matching `current_seq` advances the queue; a `fail` ack ends
that goal immediately, and stale / future / malformed acks are ignored.  The
timeout still applies so a silent executor cannot hang the tree forever.

To hand arrival ownership to an executor:

```bash
roslaunch nav_bt bt_console.launch \
  planner_result_topic:=/v8/planner/goal_result
```

BOUNDARY — integration of the **hand-off contract**, not of the planner:

- Global path computation stays in `lite3_global_planning/topic_node.py`; local trajectory,
  velocity and replanning cadence stay downstream.  The BT only sequences the
  calls.  Formal / EVT / real-robot paths are unchanged and stay on the work order.
- No downstream executor in this repo publishes the ack topic yet.  With the
  parameter empty (default) pose-based arrival keeps the demo from deadlocking.
- The pure queue / ack / path-status helpers live in
  `include/nav_bt/goal_queue.hpp` and are compiled and exercised by
  `test/test_goal_queue.cpp` on a plain host.
- `navigate_single_goal.xml` still loads: `SendGoal` is registered as an alias
  of `FollowPath`.  It skips the path-request / dwell / recovery stages.

Tree:

```
Fallback mission_or_recovery
  Sequence mission
    WaitForGoal
    RequestPath
    WaitForPath       timeout=30
    FollowPath
    WaitArrival       distance=0.25 timeout=60
    Dwell             seconds=1.0
    Stop
  RecoveryStop
```

## Groot2

The node starts the BehaviorTree.CPP ZMQ publisher on ports **5555/5556**.
Groot2 1.9.0 runs on the host X display and connects to the monitor port; it is
a local-only GUI. The console `本机桌面` card has the launch command and locks
it for remote clients.

Groot2 1.9.0 AppImage is cached at `~/.cache/groot2/` on this host; it is not
committed to the repository.
