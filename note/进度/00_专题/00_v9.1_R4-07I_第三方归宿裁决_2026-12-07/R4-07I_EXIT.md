# R4-07I 出口登记（2026-12-07）

> 最新更新时间：2026-12-07

- 任务：`T-20261207-67`；依据 `裁决记录.md` §4 I-5 出口与主理人“主仓旧 ws/src 实物清空、活动依赖清零”口径。
- 前置：I-1～I-5 全部收口（T-62～T-66，L1 均 PASS；I-5 首轮 FAIL 后经 `fe3a09b2` 修复、增量复审 PASS）。
- 结论：**R4-07 出口三项判据成立**——29 项债 O 已签认、无重复源码、旧入口退出。

## 1. 判据一：债 O 29 项已处理

- 主理人逐项签认（2026-12-07）：`R4-07_DEBT_O_SIGNOFF.md`，29/29 均标注“已处理（含替代方式）”或“不做+具体理由”。
- C 类 8 项变更仍挂单项授权（C-01～C-08），C-09/C-10 为“不做+保护边界”；卡形式关闭入 R5-02。
- 台账权威仍是 `note/08_技术债台账.md`，本件不复制台账。

## 2. 判据二：无重复源码

### 2.1 26 包逐包去向（原 `ws/src` 清单 → 现行唯一位置）

| # | 原包（旧路径缩写） | 现位置 | 处置片 |
| --- | --- | --- | --- |
| 1 | `lite3_drivers` | `navigation/robots/drivers/lite3_drivers` | I-1 |
| 2 | `livox_ros_driver2` | `navigation/vendored/00_drivers/livox_ros_driver2` | I-1 |
| 3 | `lslidar_driver` | `navigation/vendored/00_drivers/lslidar_driver` | I-1 |
| 4 | `lslidar_msgs` | `navigation/vendored/00_drivers/lslidar_msgs` | I-1 |
| 5 | `message_transformer` | `navigation/vendored/00_drivers/message_transformer` | I-1 |
| 6 | `faster_lio` | `navigation/vendored/10_slam/faster_lio` | I-2 |
| 7 | `livox_ros_driver`（faster_lio/thirdparty） | `navigation/vendored/10_slam/faster_lio/thirdparty/livox_ros_driver` | I-2 |
| 8 | `pcd2grid` | `navigation/algorithms/mapping/pcd2grid`（离线工具，功能销账未授权） | I-2/I-4 |
| 9 | `fast_gicp` | `navigation/vendored/20_localization/fast_gicp` | I-2 |
| 10 | `Sophus`（包名 `sophus`） | `navigation/vendored/20_localization/fast_gicp/thirdparty/Sophus` | I-2 |
| 11 | `hdl_global_localization` | `navigation/vendored/20_localization/hdl_global_localization` | I-2 |
| 12 | `hdl_localization` | `navigation/vendored/20_localization/hdl_localization` | I-2 |
| 13 | `ndt_omp` | `navigation/vendored/20_localization/ndt_omp` | I-2 |
| 14 | `bspline_opt` | `navigation/vendored/30_3rd/bspline_opt` | I-3 |
| 15 | `elevation_mapping` | `navigation/vendored/30_3rd/elevation_mapping` | I-3 |
| 16 | `message_logger` | `navigation/vendored/30_3rd/message_logger` | I-3 |
| 17 | `path_searching` | `navigation/vendored/30_3rd/path_searching` | I-3 |
| 18 | `plan_env` | `navigation/vendored/30_3rd/plan_env` | I-3 |
| 19 | `plan_manage`（包名 `scan_planner`） | `navigation/vendored/30_3rd/plan_manage` | I-3 |
| 20 | `traj_utils` | `navigation/vendored/30_3rd/traj_utils` | I-3 |
| 21 | `deeprobotics_local_height_map` | **退役删除**（63 件；坑100，删前预期报错与删后转绿见 I-4 证据） | I-4 |
| 22 | `kindr` | `navigation/vendored/30_perception/libraries/kindr` | I-4 |
| 23 | `kindr_msgs` | `navigation/vendored/30_perception/libraries/kindr_ros/kindr_msgs` | I-4 |
| 24 | `kindr_ros` | `navigation/vendored/30_perception/libraries/kindr_ros/kindr_ros` | I-4 |
| 25 | `kindr_rviz_plugins` | `navigation/vendored/30_perception/libraries/kindr_ros/kindr_rviz_plugins` | I-4 |
| 26 | `multi_dof_joint_trajectory_rviz_plugins` | `navigation/vendored/30_perception/libraries/kindr_ros/multi_dof_joint_trajectory_rviz_plugins` | I-4 |

数据件（同字节迁移，非源码）：

- 6 个 `scan_mode` CSV（合计 **152,841,025 B**）→ `data/third_party_profiles/`；
  `mid360-real-centr.csv` sha256 `aa486c66…553`（另 5 份见 `sha256sum` 读数）。
- `map.pcd`（32,752,512 B）→ `data/maps/hdl_localization_map.pcd`，sha256 `a54b84b5…e91`。

### 2.2 唯一性核对（可复算）

```
find navigation -name package.xml -o -name package_ROS1.xml   # 46 份清单 / 45 个包名
# 唯一重名：livox_ros_driver2 的 package.xml 与 package_ROS1.xml 是同一包的切换件，
# 且 package.xml 被包内 .gitignore 忽略、干净检出只用 package_ROS1.xml（manifest_overrides）
```

26 个原包名在当前 `navigation/` 树中逐名可定位（`Sophus` 包名实为 `sophus`、
`plan_manage` 目录包名实为 `scan_planner`），除已裁定退役的 `deeprobotics_local_height_map`
外无缺失；`find navigation -name package.xml` 无重名输出。原 `ws/src` 本身未被 Git 跟踪
（清空提交只删引用），因此不存在“旧树副本”参与重复计数。

## 3. 判据三：旧入口退出

| 检查 | 读数 | 证据 |
| --- | --- | --- |
| `ws/src` 实物 | ABSENT | `evidence_i5/ws_clear_audit.txt` |
| `find ws -name package.xml` | 0 | 同上 |
| 干净检出（`git archive`） | `CLEAN_WS_SRC_ABSENT` | 同上 |
| Dockerfile / compose | 无 `ws/src` 挂载；sim-viz 残留已于 `fe3a09b2` 删除 | `L1_REPORT_I5_fix.md` |
| launch XML 扫描 | 93 份 / 0 失败（RC=0） | 同上 |
| 构建与启动入口 | 源码根统一 `navigation/` + 仿真分仓；`ws/src` 不再参与构建/启动/安装 | `tooling/build/README.md`、`docker/README.md` |
| 运行根推导 | `repo_root()` 以 note+(ws/src 或 navigation) 标记，`ws/src` 缺失时走 `navigation` | `e30b031c` |

**字面残留的分类**（非活动依赖，不构成本判据例外）：

- `scripts/verify/v_harness_generation_table.sh`：按历史 commit 解析旧/新两套路径，属代际表
  读 git 对象，不读工作树 `ws/src`。
- `scripts/verify/v3_isolation.sh`、`v_deferred_clause_scan.sh`：自带临时 `ws/src` 夹具，
  在 `/tmp` 内构造，非主仓路径。
- `navigation/platform/nav_platform/framework/smokes/m2_no_motion_smoke.py`：字面
  `/opt/ros1-slam/ws/src` 仅在 `is_dir()` 分支内生效；该 smoke 不在 R5 矩阵与门禁链，
  目录缺失时分支不触发。
- `subprojects/simulation/ws/src/*`：独立仿真工作区，裁决明确保留。
- **已收尾（T-68，2026-12-07）**：`catalog.py` 仓库定位改为
  “note +（ws/src 或 navigation）”，从 `/tmp` 与仓根均定位到仓根；`v_tf_extrinsic_gate.py`
  包根扫描优先 `navigation/`、按 manifest `<name>` 建键（45 包，`scan_planner` 可解析）；
  `m2_no_motion_smoke.py` 源根优先 `/opt/ros1-slam/navigation`。容器 localization 7/7 PASS；
  三文件仅余兼容回退字面。

## 4. 复验与真实运行证据

- 干净检出双目标重建：`x86_sim` 代际 `b2344331…`/`af7c9ed2…`、`lite3` 代际
  `2f3932ad…`/`800a72e0…`，`BUILD_SH_RC=0`，symlink 残留 0。
- 无源码探针：`map_service/elevation/support_map/v8_grid` 从目标代际 dist-packages 导入，
  `mid360-real-centr.csv` 哈希 `aa486c66…553` 命中数据面。
- R5 受影响项：12 计划 **58 PASS / 2 FAIL(known_red) / 1 NOT_RUN**，与迁移前基线一致；
  C4 cancel 13/13（ACK 0.055 s、200 采样 / 0 非零、new_task 0.3702 m）。
- 独立 L1：I-5 首轮 FAIL（sim-viz 挂载残留）→ `fe3a09b2` 修复 → 增量复审 PASS
  （`L1_REPORT_I5.md`、`L1_REPORT_I5_fix.md`）。
- 文档门禁：`dev.py docs --check` 仅既有 `04 段数 548≠537`；`lint` 断链 **36**（均既有，
  `note/架构/项目架构与目录.md` 的 33 条旧 `ws/src` 链接已按现行路径改写，本件与新证据 0 断链）。

## 5. 未闭合与后继（不阻塞本出口）

- C 类外置/压缩/LFS（C-01～C-08）逐项授权；`pcd2grid` 功能销账未授权。
- R5-01 安装态全量矩阵与最终门禁（dev.py、gate_chain、p4_judge）未执行；
  R5-02 技术债终审、R5-03 交付按主线推进。
- 长存义务：正式到达 0.15 m 与停稳、SCAN 四工况缺口、FAR 跨层、Safety 最终授权、
  OPN-03 在线 CAP、OPN-06 远程观察、Lab 实跑。

## 结论

R4-07I 增量迁移完成：第三方与保留自研包各归其位、数据件归数据面、主仓 `ws/src`
物理清空且活动引用清零；29 项债 O 签认、26 包无重复源码、旧入口退出三项出口判据成立。