# R2-02 定向 L1 复审整改证据包（2026-12-01）

> 运行源码 HEAD：`9706d5c94d63b71c259adb1edb0380ea99d687ce`
> `head.txt`、`run_head.txt` 均绑定该 HEAD；`reviewed_commits.txt` 列 `4432bf8c..9706d5c9` 三个提交。
> 被审报告：`note/进度/00_专题/00_v9.1_R2-02_L1复核_codex_2026-12-01_复审.md`。

## 目录

| 文件 | 内容 | 读数 |
|---|---|---|
| `targeted_repro.py` / `targeted_repro.txt` | B1/B2/B3/B5/B6 五项残余的独立复现脚本与输出 | RC=0；逐项输出见文件 |
| `host_safety_tests.txt` | 宿主 3.13.12，`PYTHONPATH=... safety:... interfaces python3 -m unittest discover -s ws/src/navigation/safety/tests -p 'test_*.py'` | 180/180 OK |
| `host_interfaces_tests.txt` | 宿主 3.13.12，同上指向 interfaces/tests | 30/30 OK |
| `container_safety_tests.txt` | 容器 3.8.10，`cd ws/src/navigation/safety && PYTHONPATH=..:../interfaces python3 -m unittest discover -p 'test_*.py'` | 180/180 OK |
| `container_interfaces_tests.txt` | 容器 3.8.10，`cd ws/src/navigation/interfaces && PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_*.py'` | 30/30 OK |
| `container_safety_full.json` | 容器 3.8.10，`python3 scripts/dev/dev.py verify safety` | verdict PASS，13/13 |
| `container_safety_chain.txt` | 七场景，逐场景独立 roscore/节点 | hold/health/track/stop/oversize/permit_schema PASS；stop_expired FAIL（预期） |
| `probe_*.json` | 各场景探针原始 JSON | 与 `container_safety_chain.txt` 对应 |
| `node_*.log` / `roscore_*.log` | 各场景节点与 master 日志 | 用于核对状态转换和退出过程 |

## 场景脚本

`ws/src/navigation/safety/tools/run_safety_chain_scenarios.sh` 按场景启动独立 roscore 与节点，避免上一轮记录的 `rosparam /safety_core` 跨进程残留。命令形：

~~~bash
docker exec -u 1000 -w /opt/ros1-slam ros1-slam-sim-viz bash -lc \
  'for s in hold health track stop oversize stop_expired permit_schema; do bash /opt/ros1-slam/ws/src/navigation/safety/tools/run_safety_chain_scenarios.sh "$s" 11325 /opt/ros1-slam || true; done'
~~~

`hold` 用 `_enable:=false`；`health` 加 `_require_health:=[localization]`；`stop_expired` 用 `_permit_ttl_s:=0.3`；其余默认 `_enable:=true`、`_permit_ttl_s:=1.0`。启动真机、CAP 在线和设备入口均不在脚本中。

## 过程事实：停止探针假 FAIL

最终 HEAD 的第一次复采中，`stop` 输出 FAIL，但节点日志已有 `ACTIVE -> HOLD (probe)`，状态尾帧含 `stop_revoked:1`、`stop_suppressed:1`。判因是探针按停止请求发布时刻切零速窗口，把请求前已发布但晚到的非零 `/cmd_vel` 误算成停止后运动。判据改为从实际 `stop_revoked` 状态时刻开始切窗；三个独立端口连续复跑均 PASS，最终复采亦 PASS。此过程被保留，未把第一次 FAIL 从记录中抹去。

## 口径

- 宿主 3.13 只作纯策略/契约旁证；计划级判定以容器 3.8 的 safety 13/13 和真实 ROS 场景为准。
- `stop_expired` 的 FAIL 是负控成功，不计作安全链 PASS。
- 真机项、冻结判据、设备入口和 CAP 在线均未触碰。
