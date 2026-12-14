# D · vendored 处置待裁（L2 呈报，本卡不裁决）

> 2026-12-14，T-20261214-04 C 取证之后。**本卡未删除、未迁移任何 vendored 包，未改 R4-07I 裁决。**
> 证据：`vendored_evidence/vendored_evidence.md`（21 包四列表）、`vendored_evidence/controls/`（三组反控）。

## 1. 取证结论摘要（三面交叉）

- **闭包 root（显式选用）**：`livox_ros_driver2`、`message_transformer`、`faster_lio`、
  `hdl_localization`、`hdl_global_localization`（lite3＋x86_sim）；`elevation_mapping`（仅 x86_sim root）。
- **闭包 dep（依赖带入）**：`fast_gicp`、`ndt_omp`、`bspline_opt`、`path_searching`、`plan_env`、
  `traj_utils`、`scan_planner`（目录 `plan_manage`，包名≠目录名）、`message_logger`（x86）、
  `kindr`、`kindr_ros`（x86）；其中 `ndt_omp`、`scan_planner` 另有包外直接引用。
- **仅登记（不在任何 target 闭包、无包外代码引用）**：`lslidar_driver`、`lslidar_msgs`、
  `kindr_msgs`、`kindr_rviz_plugins`、`multi_dof_joint_trajectory_rviz_plugins`。
- **包数自洽**：`package.xml` 23 份，排除包内 `thirdparty/` 捆绑（`faster_lio/thirdparty/livox_ros_driver`、
  `fast_gicp/thirdparty/Sophus`）⇒ 21 个 vendored catkin 包，与 vendored 各分层 README 表（4+1+4+7+5）一致。

## 2. 三组反控读数（临时移出 → plan → m2 smoke → 恢复）

| 组 | 移出包 | 闭包差异 | smoke | 恢复 | 判读 |
|---|---|---|---|---|---|
| 1 | `lslidar_driver`、`lslidar_msgs` | lite3 32→32、x86 45→45，**无差异** | PASS 10/0 | sha 复原＝备份 `041ecff7…` | 本取证面内未见影响；**不等于可删**（文档/底账 29/30 处、真机雷达口径需现场确认） |
| 2 | `elevation_mapping` | lite3 32→32；x86 45→**41**，连带 `kindr`/`kindr_ros`/`message_logger` 落出 | PASS 10/0 | 同上 | **实证在构建面被选用（x86_sim root）**，不得退役；运行面 `pkg=`/`$(find)` 0 命中，属"可选接入能力" |
| 3 | `kindr_rviz_plugins` | lite3 32→32、x86 45→45，**无差异** | **FAIL（A④ 飞点 0.2579）**；复跑仍 **FAIL（0.2591）** | 同上 | **失败与移出变量无因果**：运行时用预建安装代际、不读 profiles；该包非闭包、`pkg=`/`$(find)`/import 均 0；两次红均为 `/cloud_registered` 飞点（drift 0.485/0.492 正常），属 m2/LIO A④ 环境态，**不能据此判"在用"，也不能据此判可删**。选择选项 B 前须先把基线 smoke 复跑到绿并重做该组 |

- 反控方法论披露：`profiles.json` 只影响 **plan/build**，不影响已安装代际的运行；因此 smoke 在本反控里是
  "运行面敏感度/环境态"检查，**闭包差异才是判据**。
- **新发现（单列）**：连续多次跑 m2 stageA 后，第 3 组两次出现 A④≈25.8/25.9% 飞点（此前同代际
  T-20261214-05 基线 0.0004、第 1/2 组 10/0 PASS）。属运行态双稳态/环境问题，需另卡复现，不在本卡裁。

## 3. 待裁三选项（主理人勾选；本卡推荐 A）

| 选项 | 内容 | 证据依据 | workbuddy/qoder 推荐 |
|---|---|---|---|
| **A 维持现状** | 全部留 `navigation/vendored/`，README 标清"在用/依赖带入/仅登记" | 本表 §1；R4-07I 同字节＋PROVENANCE 审计链完整 | **推荐**：零收益风险比为 0，保住审计链 |
| B 只退役"反控无影响"的包 | 候选仅登记面：`lslidar_driver`/`lslidar_msgs`（真机驱动口径先问现场）、`kindr_msgs`、`kindr_rviz_plugins`、`multi_dof_joint_trajectory_rviz_plugins` | 组 1/3 反控：闭包无差异；组 3 smoke 红不可归因（需基线先绿） | 可讨论，不先斩后奏；退役前逐包再跑"基线绿→移出→smoke→恢复" |
| C 把所有在用算法迁出 vendored | 迁 `faster_lio`/`hdl_*`/`elevation_mapping` 等，重写 PROVENANCE/04/构建闭包/全部引用 | 闭包 root 5 包＋dep 10 包；迁移不改编译产物体积与运行性能 | **不推荐**：只砸 R4-07I 审计链；若主理人要，另开卡 |

## 4. 三种误判例句（后来人防重蹈）

1. **话题名 ≠ 包在用**：`framework/terrain_observer.py:5` 与 `framework/nodes/stair_gait_guard_node.py:125`
   的 `elevation_mapping` 是话题 `/elevation_mapping/elevation_map`；`pkg="elevation_mapping"` 与
   `$(find elevation_mapping)` 全仓 **0** 命中，历史生产者文件已退役在 `archive/2026-11-22_lite3_costmap_layers/`。
2. **冲突检测 ≠ 消费者**：`scripts/verify/premap_check.sh:21` 把 `lslidar_driver` 列进"不许运行的雷达驱动进程"
   （UDP 端口独占检查）；把它当消费者会误判"在用"。
3. **零 grep ≠ 死件**：`flat2d_stack_*`（台账 0 引用却互引 186）、`deeprobotics_local_height_map`（零源码被引 19 处）、
   `stair_gait_guard_node`（launch 0 命中但作 graph 节点）是仓内前科 ⇒ 必须闭包＋代码引用＋文档登记三面交叉，
   并以反控（移出→plan/运行→恢复零漂移）验证。

## 5. 恢复零漂移证据

- 三组均：控制前备份 `sha256=041ecff7…`；恢复后实测 `sha256=041ecff7…`（与备份逐字节相同）；
  `git diff -- tooling/build/profiles.json` 的内容为**本卡 A 项登记**（`basic`/`super_lio` 新增），
  反控移出项（lslidar*/elevation/kindr_rviz）零残留。原始读数见 `vendored_evidence/controls/control_*.txt`。

## 6. 边界

- 本卡：未删/未迁任何 vendored 包；未改 R4-07I 裁决与 `note/04` 历史段（只追加新段）。
- 待主理人裁决后再另卡施工；选项 B 若采纳，退役动作须带"基线绿→移出→红/绿→恢复"四段读数。
