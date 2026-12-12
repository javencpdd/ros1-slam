# two_floor 运行级 E_EXEC_BACKEND 复现与取证（T-20261212-03，2026-12-12）

> 最新更新时间：2026-12-12。诊断卡：只取证、不改生产代码/判据/阈值/容器配置；不复活
> `T-20261208-25`；不宣称运行级通过。本目录所有读数均为实测原件，推断项单独标注。

## 0. 结论摘要

- **已复现**：容器 `ros1-slam-sim` 内 `two_floor_nav.py --case upstairs --execute` 抛
  `E_EXEC_BACKEND: unknown simulation world launch`，完整 traceback 落盘（`attempt1_upstairs.stderr.txt`）。
- **抛错点**：`navigation/platform/nav_platform/framework/nodes/app_runner_prepare.py:60`
  （`resolve_sim_launch` 的 world_launch allowlist 成员检查），调用点 `:154`。
- **根因（实测）**：容器环境 `NAV_INSTALL_PREFIX=c2e0fac6…/install` 使
  `app_config._path` 把 app 的 `simulation_declaration`（`subprojects/simulation/ws/src/v8_simulation/…`）
  重定向到**该代际安装 share 里的旧副本**（2026-11-14，allowlist 只有 `sim_ws/...` 一条）；
  而 `world_launch` 的包前缀 `…lite3_gazebo_sim` 不在 `INSTALLED_PACKAGES` 表里、按仓根解析到
  `subprojects/simulation/ws/…`，allowlist 未命中 → 拒绝。
- **单变量对照**：同一用例在 ①容器默认环境（前缀=c2e0fac6）→ FAIL；②前缀置空 → rc0；
  ③前缀=最新代际 00c10355（其安装声明已含两条 allowlist）→ rc0；④设
  `V8_SIM_ROOT=/opt/ros1-slam/subprojects/simulation` → rc0；⑤宿主离线 → rc0。
- **容器状态**：无 ROS/Gazebo 残留进程、11657/11658 空闲、无端口占用 → **不满足重建触发条件，
  本轮不重建**（且重建不会改变该 env/安装声明差异）。

## 1. 复现命令与原始输出

```
（容器内）cd /opt/ros1-slam
python3 scripts/sim/two_floor_nav.py --case upstairs --execute \
  --out <evidence>/attempt1_upstairs.json --port 11657 --timeout-s 60 \
  --window-id R1127-upstairs
rc=1（attempt1_upstairs.rc）；stdout 为空；stderr 全文见 attempt1_upstairs.stderr.txt
```

traceback（原件，节选主干）：

```
File "scripts/sim/two_floor_nav.py", line 201, in main
  result = execute_case(...)
File "scripts/sim/two_floor_nav.py", line 127, in execute_case
  plan = plan_case(case, orchestrator)
File "scripts/sim/two_floor_nav.py", line 87, in plan_case
  prepared = app_runner.prepare_execution(app_path, with_gazebo=True)
File ".../framework/nodes/app_runner_prepare.py", line 208, in prepare_execution
  return _prepare_app(app_path, real, with_gazebo, root, executable=True)
File ".../framework/nodes/app_runner_prepare.py", line 154, in _prepare_app
  sim_launch = (resolve_sim_launch(raw, root) ...)
File ".../framework/nodes/app_runner_prepare.py", line 60, in resolve_sim_launch
  raise config.FrameworkError('E_EXEC_BACKEND', 'unknown simulation world launch')
nav_platform.assembly.config.FrameworkError: E_EXEC_BACKEND: unknown simulation world launch
```

**关键事实**：失败发生在 `execute_case` 的 **plan 阶段**（`plan_case`→`prepare_execution`），
发生在 preflight、roscore、Gazebo、app_runner 子进程之前——不是运行中崩溃，也不是节点注册问题。

## 2. 抛错分支定位（实测）

`app_runner_prepare.resolve_sim_launch()`（源码路径
`navigation/platform/nav_platform/framework/nodes/app_runner_prepare.py:33-66`）：

1. `carrier.simulation_declaration` 必填（`:41-43`）；
2. `app_config._path(declared, root)` 解析声明文件（`:44`）；
3. 读声明、查 `backends[backend]`（`:47-50`）；
4. `candidate = app_config._path(world_launch, root).resolve()`；`allowed = [ _path(item) ... ]`；
   `candidate not in allowed` → `raise FrameworkError('E_EXEC_BACKEND', 'unknown simulation world launch')`
   （`:54-60`）。

实测解析读数（`exact_order_probe.txt`；按 `two_floor_nav.py` 真实导入顺序，源码版 nav_platform）：

```
app_config.ROOT /opt/ros1-slam
decl_path  .../c2e0fac6…/install/share/v8_simulation/config/sim_backends.yaml
allowlist  ['sim_ws/src/lite3_gazebo_sim/launch/app_world.launch']        ← 旧副本只有一条
candidate  /opt/ros1-slam/subprojects/simulation/ws/src/lite3_gazebo_sim/launch/app_world.launch
allowed    .../sim_ws/... -> /opt/ros1-slam/sim_ws/...  equal False
RAISE      FrameworkError('E_EXEC_BACKEND: unknown simulation world launch')
```

`app_config._path` 规则（源码 `nav_platform/assembly/app_config.py:32-49`）：
路径前缀命中 `INSTALLED_PACKAGES` 且已设 `NAV_INSTALL_PREFIX` 时 → 改读
`<prefix>/share/<package>/…`。`v8_simulation` 在表内，故**声明被重定向到安装副本**；
`lite3_gazebo_sim` 不在表内，故 **world_launch 仍按仓根解析**——两类路径落到不同副本，allowlist 失配。

声明三份对照（sha256，`file_shas.txt`）：

| 副本 | sha256 | allowlist |
| --- | --- | --- |
| 仓内 `subprojects/simulation/ws/src/v8_simulation/config/sim_backends.yaml` | `6db16349…` | `sim_ws/…` ＋ `subprojects/simulation/ws/…`（两条） |
| 安装 c2e0fac6（容器默认前缀） | `65e2b6b0…` | 仅 `sim_ws/…`（**旧**，2026-11-14） |
| 安装 00c10355（最新代际） | `6db16349…` | 两条（与仓内同 sha） |

## 3. 单变量对照（同一 upstairs 用例；#1 为 --execute 的 plan 阶段，其余为离线 plan）

| # | 环境 | 结果 | 原件 |
| --- | --- | --- | --- |
| 1 | 容器默认（`NAV_INSTALL_PREFIX=c2e0fac6…`，`V8_SIM_ROOT` 未设）；`--execute` 在 plan 阶段失败 | **FAIL** `E_EXEC_BACKEND`（rc=1） | `attempt1_upstairs.stderr.txt` / `attempt1_upstairs.rc` |
| 2 | 容器，`env -u NAV_INSTALL_PREFIX` | **rc=0**，offline plan ok | `flip_unset_prefix.txt` |
| 3 | 容器，`NAV_INSTALL_PREFIX=00c10355…/install` | **rc=0** | `flip_newgen_prefix.txt` |
| 4 | 容器，`V8_SIM_ROOT=/opt/ros1-slam/subprojects/simulation`（前缀仍 c2e0） | **rc=0** | `flip_simroot.txt` |
| 5 | 宿主（无 `NAV_INSTALL_PREFIX`） | **rc=0** | `host_offline.txt` |

- 变化点均只改环境变量，不碰容器与文件 → 失败与容器可写层/残留无关，属**配置/视图一致性**问题。
- 备查：`resolve_probe_container.txt` 是首次探针（先 import 了安装版 nav_platform，锁 sys.modules）；
  **权威读数以 `exact_order_probe.txt`（真实导入顺序、源码版 nav_platform）为准**。

## 4. 环境/挂载事实（`mount_facts.txt`、`module_resolution.txt`）

- 容器内两份视图指向同一宿主目录：`/opt/ros1-slam/sim_ws` 与
  `/opt/ros1-slam/subprojects/simulation/ws`；`app_world.launch` 两路径同 sha `58ae042a…`。
- `NAV_INSTALL_PREFIX`（容器默认）= `…/c2e0fac6…/install`；`ROS_MASTER_URI=11313`、
  `GAZEBO_MASTER_URI=11345`；无 ROS/Gazebo 进程，端口 11657/11658 空闲（`container_state.txt`）。
- 容器 python 3.8.10；`nav_platform` 在“真实导入顺序”下解析为**源码视图**
  `/opt/ros1-slam/navigation/platform/nav_platform/src/nav_platform/__init__.py`；
  `app_runner_prepare.py` 为源码版（`bc82a113…`）。版本差异不改变结论（源码版同样复现）。

## 5. 代际与指纹（`fingerprints.txt`、`file_shas.txt`）

- 镜像：`ros1-slam:noetic-sim` id `sha256:1337dfc0…`（created 2026-12-04）；容器 `85540654…`
  （started 2026-12-11T06:53:10Z）。
- 六个命名卷在列（`docker_ros1_ros_home` / `docker_ros1_logs` / `docker_ros1_x86_sim_{build,devel,install,profiles}`），
  未删卷、未改 compose。
- 关键文件 sha：app `e32d259b…`、graph `26d9b791…`、open.world `3a38a50d…`、blocked.world
  `93a17b96…`、入口 `a1bdbac2…`、preflight `11c706e8…`、`app_config.py` `7213075e…`、
  `app_runner_prepare.py` `bc82a113…`。

## 6. 是否重建：**否**

- 触发条件逐条实查：无僵尸 ROS 节点/残留进程、无 master 端口占用/话题混乱、失败与容器可写层
  无关（env 单变量即反转结果）→ 不满足任一触发条件。
- 即使重建，容器默认 `NAV_INSTALL_PREFIX` 与安装声明差异不会改变，预期仍会复现；按交接件
  「有证据才做、只做一次」的要求，本轮**不重建**。

## 7. 方向建议（只给证据，不选型）

- **A（改平台路径解析）**：`app_config._path` 对 `simulation_declaration` 做安装重定向、对
  `world_launch` 不做，造成同一次校验读两份副本。证据：§2 解析读数与两份声明 sha 差异；
  修复面在 `nav_platform/assembly/app_config.py` 的解析策略一致性。
- **B（运行级显式视图）**：运行级用**显式且自洽**的视图/代际跑。证据：00c10355 前缀 rc0
  （其安装声明与仓内同 sha）、置空前缀 rc0；c2e0fac6 是 2026-12-04 旧镜像基代际，晚于它
  的路径迁移未进入该安装 share。
- **C（收敛布局）**：`sim_ws/` 与 `subprojects/simulation/ws/` 双别名迫使 allowlist 维护两份
  前缀（声明里正是两条）。证据：两路径同文件同 sha；收敛到单一 canonical 前缀可消除该类失配。
- **D（验收面分工）**：离线验收在宿主跑（已 rc0），容器内运行级验收需配显式 env 合同
  （如代际前缀或 `V8_SIM_ROOT`），并把该合同写入运行级入口文档/探针。证据：§3 五行对照。

## 7a. 复核记录与勘误（2026-12-12）

- 独立 L1：**PASS**（审 597de421；N1–N4 非阻断）。本轮订正：
  N1 补 `volume_usage.txt`（docker system df -v 对卷大小的可见性如实记录）；
  N2 补 `commands.txt`（复现/对照/探针的精确命令）；
  N3 §3 标题与 #1 行标注收紧（#1 是 --execute 的 plan 阶段，非离线 plan）；
  N4 卡面工作笔记的时间为约值，实际取证窗口约 2026-12-12 17:55–18:04 CST（见各文件 mtime）。
- 证据清单追加：`volume_usage.txt`、`commands.txt`。

## 8. 边界与 NOT_RUN

- 未改任何生产代码/判据/阈值/compose/世界文件；未删卷；未 push；`T-20261208-25` 未复活。
- **preflight、roscore/Gazebo、app_runner 子进程与实际运行未被执行**（失败在 plan 阶段之前更早），
  因此**没有**运行级 PASS/FAIL 结论；本卡只回答"E_EXEC_BACKEND 从哪抛、为什么抛"。
- 失败轮原件全部保留；本轮无第二次重跑（不需要重建）。

## 9. 文件清单

```
attempt1_upstairs.stderr.txt / .stdout.txt / .rc      复现原件（含完整 traceback）
attempt1_ts.txt                                       复现时间戳
exact_order_probe.txt                                 真实导入顺序下的解析读数（权威）
resolve_probe_container.txt                           首次探针（安装版锁定说明，备查）
flip_unset_prefix.txt / flip_newgen_prefix.txt /
flip_simroot.txt / host_offline.txt                   单变量对照
container_image.txt / container_state.txt             容器镜像/进程/端口
fingerprints.txt                                      镜像/六卷/挂载
module_resolution.txt                                 python 与模块解析
mount_facts.txt                                       双视图/launch 同 sha
file_shas.txt                                         关键文件 sha 与三份声明
volume_usage.txt                                      卷使用情况（L1 N1 补）
commands.txt                                          精确命令原件（L1 N2 补）
L1_独立复核报告.md                                     独立 L1 PASS（597de421；N1–N4）
```