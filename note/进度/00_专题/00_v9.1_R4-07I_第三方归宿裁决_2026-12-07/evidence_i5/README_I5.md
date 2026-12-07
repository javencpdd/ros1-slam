# R4-07I-5 ws/src 物理清空与干净重建复验 · 证据（2026-12-07）

- 任务卡：`T-20261207-66`；清空提交 `40afbdd2`（后继修复提交见 git log）。
- 依据：`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/裁决记录.md` §5.2（I-5）、主理人“主仓旧 ws/src 实物清空、活动依赖清零”口径。

## 1. 物理清空（`ws_clear_audit.txt`）

- `ws/src/` 目录与 Catkin 顶层 `CMakeLists.txt` 符号链接已删除；`find ws -name package.xml` = **0**；
  `ws` 下无任何源码/构建清单（仅 `README.md` 与空 `build/ devel/ install/` 过渡目录）。
- 干净检出（`git archive 40afbdd2`）**CLEAN_WS_SRC_ABSENT**——不依赖任何本地未跟踪件。
- `docker/Dockerfile` 删除 `COPY ws/src`；`docker/docker-compose.yml` 删除 `../ws/src` 挂载（缺失 bind 源会被 docker 建出 root 空目录）。
  L1 复核发现首版漏删 `sim-viz`（viz profile）自写 volumes 的同一挂载，已补删该行并同步 `docker/README.md` 挂载清单；
  复核 `grep -n "ws/src" docker/docker-compose.yml` 仅余 4 行历史注释，活动挂载 0 命中。
- 活跃引用同步：`tooling/build/README.md`（源码仅来自 navigation/仿真分仓）、`scripts/verify/test_launch_xml.sh`
  （扫描面 ws/src→navigation，93 份 launch、0 失败）、`note/开发避坑指南/04_算法与路径映射.md`
  （§1 入口、§2 SCAN/HDL/建图/感知、§3 驱动/第三方与数据面；安全行与 §9 命令一并订正）、
  `R4-07_CLOSURE_MATRIX.md` 顶部加“历史口径已被 I-5 取代”提示。
- 代码层根因修复：`nav_platform.assembly.paths.repo_root()` 的仓库标记由“ws/src 必须存在”改为
  “note 存在且（ws/src 或 navigation 存在）且 scripts/build+tooling/build 存在”；
  `test_execution.py` 的根断言同步。修复前 `navigation.app` 在容器内因标记失效回退失败
  （`ModuleNotFoundError: gazebo3d_mapping`），修复后 **navigation 5/5 PASS**。

## 2. 干净检出重建（`clean_build_audit.txt`、`abi_builder.txt`）

- 干净树：`git archive 40afbdd2` → `/home/jack/work/i5clean`（无 ws/src、无 ignored 文件），
  容器内以 `/opt/clean` 挂载、三参代际构建（workspaces-root / abi=x86_64 / environment-sha256 固定）。
- `x86_sim`：`b23443317119e3553bec8a119b77b4fc010cd3a0ba3f26366cab0d456ac2605b`，
  identity_sha256 `af7c9ed2…`，**RC=0**，install 内 **symlinks=0**，`verify_install` **RC=0**。
- `lite3`：`2f3932ad49d0485bf065fd8271f9cf470194d7fe739fe6e5353c3d786ee2e344`，
  identity_sha256 `800a72e0…`，**RC=0**，install 内 **symlinks=0**；
  `docker/verify_install.py` 按其设计只接受 x86_sim 安装（rc=2 “expected an x86_sim Navigation installation”），
  lite3 以构建 rc=0 + 无源码探针为证据，未伪称通过 x86 专用校验。
- 无源码探针（仅挂 install）：
  - x86（`x86_nosource_probe.out`）：rospack 8 包（lite3_drivers、livox_ros_driver2、message_transformer、
    hdl_localization、faster_lio、scan_planner、kindr、kindr_ros）全落安装 `share/`；
    `scan_mode/mid360-real-centr.csv` 哈希 `aa486c66…` 与数据面一致；`nav_platform`、`map_service`
    均从 `<install>/lib/python3/dist-packages` 导入。
  - lite3（`lite3_nosource_probe.out`）：关键闭包包落安装 share、`nav_platform` 落 dist-packages；
    `kindr` 不在 lite3 闭包（非其依赖），属预期，不计失败。

## 3. ABI 与环境（`abi_builder.txt`）

| 项 | 值 |
| --- | --- |
| 构建目标 | `x86_sim`、`lite3`（两者均在容器内以 x86_64 构建） |
| 构建/运行环境 | Ubuntu 20.04.6（glibc 2.31）、Python 3.8.10、gcc 9.4.0、dpkg amd64 |
| 实际运行 ABI | `x86_64`（本机验证）；lite3 为同一 x86_64 ABI 产物，未上真机 |
| 边界 | 安装树为自包含（0 符号链接）；数据面扫描表经构建物化进入 `share/scan_mode` |

## 4. R5 受影响项复跑（`r5_12plans_after_clear.log`、`r5_12plans_summary.json`）

容器 `V8_VERIFY_CONTAINER=1` 全 12 计划：
- 套件合计 **58 PASS / 2 FAIL / 1 NOT_RUN = 61**，与迁移前基线 58/61 完全一致；
- 两项 FAIL 仍为登记红 `local.execution_known_red`、`local.pose_mux`（R5-02 待裁的红漂移）；
  `map_views.views` 仍为既有声明 NOT_RUN（INVALID）。
- 计划判决：10 PASS / local_planning FAIL / map_views INVALID。
- 修复对照：清空后首跑 `navigation` 因 `repo_root` 标记失效而 FAIL（navigation.app rc=1），
  根因修复后复跑 **5/5 PASS**；其余计划两轮一致。

## 5. R4-01C C4 取消工况复跑（`c4/`）

- 产品：干净代际 `b2344331…/install`；运行器 `scripts/verify/m2_loop_runner.sh --case cancel`。
- **result.json：ok=true，13/13 判据全过**。读数：ACK 时延 **0.055 s ≤2 s**；ACK 同帧速度归零（≤1 s）；
  停稳 5 s；`[ACK, ACK+10 s]` `/cmd_vel` **200 采样 / 0 非零**；窗内重放 mission=2、新时间戳、位移 0；
  窗满后新任务 `new_task_motion=0.3702 m > 0.15`；`outside_active=0`（非零命令仅在 Safety ACTIVE）。
- 说明：本轮为**迁移后干净代际**复验；原 R4-01C 首次失败与重试记录保持不动。

## 6. 结论与仍然保留的边界

- 本片出口成立：主仓旧 `ws/src` 实物清空；活动构建/启动/安装/测试对它的依赖为零；
  干净检出重建 x86_sim/lite3 RC=0；R5 受影响项回到 58/61 原口径；C4 取消工况 13/13。
- 未因本片改变的长存义务：0.15 m 正式到达与停稳、SCAN 停稳与四工况缺口（I-3 已登记）、
  FAR 跨层、Safety 最终授权、OPN-03 在线 CAP、OPN-06 远程观察、Lab 实跑、R5-02/R5-03。
- 生成代际 identity 与检出路径相关（同一提交在不同绝对根下 identity 不同），
  本片以“提交 40afbdd2 + build_key + identity_sha256 + 干净树来源”共同作为运行身份。

## 7. 文件

```text
ws_clear_audit.txt / abi_builder.txt / clean_build_audit.txt
x86_nosource_probe.out / lite3_nosource_probe.out
verify_install_x86.out / verify_install_lite3.out
r5_12plans_after_clear.log / r5_12plans_summary.json
c4/result.json + runner/map/gz/goal/arrival/case_events
```