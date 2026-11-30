# R2-02 证据包 · 切片 A–C（L1 #1 送审）

> 时点：2026-11-30 23:40 CST｜施工 workbuddy@wb1｜被审提交范围：`180da673`（A 文档）、`a24cc9fd`（B 契约与授权）、`742c3a4f`（C 仲裁与限幅）
> `head.txt` 记的是本轮取证时的 HEAD；被审代码以三个提交为准。

## 读数一览

| 证据文件 | 命令（摘要） | 解释器 | 读数 |
|---|---|---|---|
| `host_interfaces_tests.txt` | `ws/src/navigation/interfaces` 下 `unittest discover` | 宿主 3.13.12 | 25/25 OK（原 7 + 安全契约 18） |
| `host_safety_tests.txt` | `ws/src/navigation/safety` 下 `unittest discover` | 宿主 3.13.12 | 84/84 OK（授权 26、契约 17、限幅 15、仲裁 26）——**此为切片 A–C 时点读数；P1 复核整改后已变为 133 例，见下节** |
| `container_safety_tests.txt` | 同上，容器内 | 容器 3.8.10 | 84/84 OK |
| `container_safety_full.json` | `dev.py verify safety` | 容器 3.8.10 | verdict PASS，5/5 套件 |
| `container_integration_contracts.json` | `dev.py verify integration --only integration.interfaces,integration.contracts` | 容器 3.8.10 | verdict PASS |
| `host_safety_quick.json` | `dev.py verify safety --quick` | 宿主 3.13.12 | FAIL：`safety.framework` 因宿主缺 PyYAML 无法 import |
| `host_python.txt` / `head.txt` / `git_status.txt` | 环境与版本 | — | 见文件 |

## P1 过程复核整改后的读数（2026-11-30 23:5x）

`tests/test_*.py` 六文件合计 **133 例**：授权 36、契约 14、限幅 20、仲裁 29、看门狗 20、停止 14。宿主 3.13 全绿；容器 3.8 由切片 F 统一复跑。
本目录 `host_safety_tests.txt` 是整改前的 84 例快照，保留原样不改；整改后读数见 `host_safety_tests_after_p1.txt`。

## 切片 F 读数（最小仿真安全链 + 累计回归）

| 证据文件 | 内容 | 读数 |
|---|---|---|
| `container_safety_chain.txt` | 四场景真实 ROS（每场景独立进程）：hold / health / track / stop | 4/4 PASS；track 非零 16 样、峰值 0.2 m/s；stop 后零速且 `stop_suppressed` |
| `container_bypass_audit.txt` | 旁路审计探针（指向 roscore:11312） | verdict PASS，四个旁路入口无发布者，RC=0 |
| `container_safety_full_final.json` | 容器 `dev.py verify safety` | 13/13 PASS（原 5 + 新 8） |
| `container_integration_quick_final.json` | 容器 `verify integration --quick` | 7/7 PASS |
| `host_navigation_bt_policy.json` | 宿主 3.13 `verify navigation --only navigation.bt_policy` | PASS（88 例） |
| `host_local_quick.json` | 宿主 `verify local_planning --quick` | 4/4 PASS |
| `host_safety_tests_after_p2.txt` / `container_safety_tests_after_p2.txt` | 单元合计 | 149 例（guards 加入后 158 例，见下） |

运行口径：链探针的四个场景必须**每场景一次进程**，同一 shell 连续起停会因节点注册残留互相干扰（实测 track 会误判 FAIL）。

## 解释器口径（不得混算）
- 宿主 3.13 缺 `PyYAML`，`framework` 系套件在本机装不起来 → 宿主只用于纯策略/契约/仲裁的快速回路。
- 容器 3.8 有 rospy 与 PyYAML，是 `safety`、`integration` 方案的真实读数来源。
- 两者读数并列时，以容器为计划级判定，宿主读数只作"策略层独立于 ROS"的旁证；不把宿主 FAIL 写成 PASS，也不把它算进容器分母。

## 与冻结判据的关系

- 未改 `run_gate_chain.sh`、`gate_chain.txt`、任何阈值或判据；本批新增 schema 与包均为增量。
- `ros2qnx.cpp`、`60_safety`、`90_supervisor` 未改；`safety.framework` 的 FAIL 是环境缺包，不是实现回归。
- 真机相关（步态确认、真实停稳、硬件急停、设备侧 watchdog）均未执行，按 NOT_RUN 记录。

## 送审关注点（供 L1）

1. `navigation_interfaces` 新增 6 类 schema 是否与 `docs/contracts/safety_runtime.md` 一致；`ros_type` 用 `std_msgs/String` 的取舍是否可接受。
2. `authorization.py` 的"启动 DISARMED / 健康恢复不恢复运动 / 急停复位只回 DISARMED"是否有绕过路径。
3. `arbiter.py` 的 fail-closed 语义：越白名单拒绝而不回落、同优先级与双独占拒绝，是否与 AR04 的"双源拒绝"一致。
4. `limits.py` 的 finite-first 与 cap 过期退 blind 是否与既有 `blind_cap_mps=0.1` 语义一致。

## 正式 L1（B1–B6）整改后复采（2026-12-01）

`head.txt`、`run_head.txt`、`reviewed_commits.txt` 已更新为本次实际运行源码的 HEAD（代码提交 `64d6e31e`），
不再沿用 A–C 时点的 `742c3a4f`。

| 场景 | 结论 | 关键读数 |
|---|---|---|
| hold | PASS | 46 样本全零 |
| health | PASS | 64 样本全零，状态含 `E_SAFETY_HEALTH_UNKNOWN` |
| track | PASS | 16 非零样本，峰值 0.2 m/s |
| stop | PASS | `stop_revoked` → `stop_suppressed`，阶段经 `/v8/safety/stop_status` 结构化上报 |
| oversize（B5 负控） | PASS | 5413 B 载荷被拒，状态 `E_SAFETY_PAYLOAD_TOO_LARGE`，无运动 |
| stop_expired（负控） | FAIL（预期） | `permit_ttl_s=0.3` 使许可先过期，停止被忽略为 `stop_ignored:not_active`，不计停止成功 |

单测 171/171（宿主 3.13 与容器 3.8 双绿）；safety 13/13 PASS。
采集前清理 `rosparam /safety_core`：参数在 master 上跨进程残留，会把上一场景的 `permit_ttl_s` 带进来。
