# R2-02 二次定向整改证据包（2026-12-01）

> 运行源码 HEAD：`6f0015d665461902612d85396b50ef4b6b4ac365`
> `head.txt`、`run_head.txt` 均绑定该 HEAD；`reviewed_commits.txt` 列 `52914736..6f0015d6` 三个提交。
> 被审报告：`note/进度/00_专题/00_v9.1_R2-02_L1复核_codex_2026-12-01_二次复审.md`。

## 文件

| 文件 | 内容 | 读数 |
|---|---|---|
| `targeted_api_repro.txt` | 宿主 3.13，`PYTHONPATH=ws/src/navigation/safety:ws/src/navigation/interfaces python3 ws/src/navigation/safety/tools/targeted_api_repro.py` | RC=0 |
| `container_targeted_api_repro.txt` | 容器 3.8，从 `ws/src/navigation/safety` 以 `PYTHONPATH=.:../interfaces python3 tools/targeted_api_repro.py` 运行 | RC=0 |
| `host_safety_tests.txt` / `container_safety_tests.txt` | safety 单测 | 184/184 OK |
| `host_interfaces_tests.txt` / `container_interfaces_tests.txt` | interfaces 单测 | 30/30 OK |
| `container_safety_full.json` | 容器 `dev.py verify safety` | verdict PASS，13/13 |
| `container_safety_chain.txt` | 七场景逐场景独立 roscore | 六 PASS + stop_expired 预期 FAIL |
| `probe_*.json` / `node_*.log` / `roscore_*.log` | 场景原始输出 | 与汇总一致 |

复现脚本本体在源码树 `ws/src/navigation/safety/tools/targeted_api_repro.py`，本目录只留命令与输出，不复制代码副本。

## 关键命令

~~~bash
PYTHONPATH=ws/src/navigation/safety:ws/src/navigation/interfaces \
  python3 ws/src/navigation/safety/tools/targeted_api_repro.py
~~~

~~~bash
docker exec -u 1000 -w /opt/ros1-slam ros1-slam-sim-viz bash -lc \
  'for s in hold health track stop oversize stop_expired permit_schema; do bash /opt/ros1-slam/ws/src/navigation/safety/tools/run_safety_chain_scenarios.sh "$s" 11327 /opt/ros1-slam /opt/ros1-slam/note/进度/00_专题/00_v9.1_R2-02_证据_2026-12-01_二次整改 || true; done'
~~~

## 过程事实

容器首次直接运行 API 复现时，`PYTHONPATH=..:../interfaces` 从 `tools/` 启动会指向 `navigation` 而非 `safety` 包根，报 `ModuleNotFoundError: safety_core`。该输出先写入 `container_targeted_api_repro.txt`，随后按正确路径 `PYTHONPATH=.:../interfaces` 重采并覆盖为 RC=0；此处记录路径错误事实，避免被误读为实现回归。

场景脚本第四参数为日志目录，默认仍指向上一轮证据包；本轮显式指向本目录，未覆盖旧 HEAD 证据。

## 口径

宿主 3.13 作策略旁证；容器 3.8 的 safety 13/13 与真实 ROS 场景为计划级读数。`stop_expired` 的 FAIL 是预期负控。真机、CAP 在线、冻结判据和设备入口均未触碰。
