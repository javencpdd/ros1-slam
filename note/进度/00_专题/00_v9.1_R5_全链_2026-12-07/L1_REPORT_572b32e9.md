# L1 REPORT · R5-01M · 572b32e9

- 被审提交：`572b32e978c94cd16f5d0dbf3fdef7cb8cf99fff`（feat(R5-01M): V8_VERIFY_CONTAINER 容器场景；node_contract 路径；localization 容器 full 7/7，任务 T-20261207-60）
- 结论：**PASS**
- 审验方式：独立 session、只读复核 + 双环境实跑（2026-12-07，宿主直跑 / 容器 `ros1-slam:noetic-sim-builder` 只读挂载）

## 1. Diff 复核（PASS）

- `catalog.py`：新增 `container_quick`/`container_full` 场景（environment='container'）；quick 过滤在 `V8_VERIFY_CONTAINER=1` 时纳入 container 套件，host 分支语义（environment=='host' and 无 not_run_reason and 非 known_red）等价保留。
- `runner.py`：container 套件仅在开关=1 时可执行；host/not_run_reason 逻辑不变 → 默认关闭即旧行为。
- `spec.py`：开关下场景 id 记 `container_full`/`container_quick`，显式 only 仍记 `explicit`。
- `catalog.py` node_contract pythonpath 补 5 路径（algorithms/localization、platform/src、interfaces、common/trajectory_validation、common/geometry）。
- `note/进度/.../evidence_container/`：README + `localization_container_full.out` + `.parsed` 同提交落盘。

## 2. 默认不变性（PASS，关键）

宿主无开关：`PYTHONPATH=navigation/verification python3 -B -m verification verify localization`
→ verdict **INVALID**，counts **PASS 6 + NOT_RUN 1**（NOT_RUN=localization.node_contract），scenario_id=`host_full`，environment=`host`。与变更前一致。

## 3. 容器模式（PASS）

`docker run --rm -v repo:/opt/ros1-slam:ro -w /opt/ros1-slam -e PYTHONPATH=.../verification -e V8_VERIFY_CONTAINER=1 ros1-slam:noetic-sim-builder bash -c 'python3 -B -m verification verify localization'`
→ rc=0，verdict **PASS 7/7**，NOT_RUN 0；run_spec `scenario_id=container_full`、`environment=container`，spec_id=`localization:container_full:72021454e875`。

## 4. 诚实性（PASS）

README 明示边界：仍在源码树执行（非 dist-packages 安装态）；正式 R5 的安装态判定未主张，仅称“继续按其判据”。

## 附注（非阻断）

- catalog 内联 `__import__('os')` 风格异于 runner 顶层 import，功能无碍。
- 容器 quick 下带 not_run_reason 的 container 套件会被纳入执行，符合“容器内实际可跑”意图，记录备查。