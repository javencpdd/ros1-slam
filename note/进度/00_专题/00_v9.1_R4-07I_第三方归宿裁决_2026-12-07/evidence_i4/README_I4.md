# R4-07I-4 kindr 族迁移与 deeprobotics 反例退役 · 证据（2026-12-07）

- 任务卡：`T-20261207-65`；迁移/退役提交：见本卡实现提交（紧随本证据）。
- 依据：`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/裁决记录.md` §5.1 #3、§5.3（删除闸必须同批）。

## 1. kindr 族迁移（同字节）

- `ws/src/30_perception/libraries/{kindr,kindr_ros}` → `navigation/vendored/30_perception/libraries/`（保留原布局；
  `kindr_ros/` 内含 `kindr_msgs`、`kindr_ros`、`kindr_rviz_plugins`、`multi_dof_joint_trajectory_rviz_plugins`）。
- `kindr_blob_compare.txt`：pre=196、post=196，**same=196、changed=0、missing=0**，无额外件。
- 两端 plan rc=0；x86_sim 闭包内 `kindr`、`kindr_ros` 路径落新根（`plan_x86.json`）。

## 2. deeprobotics 反例退役（同批，不拆）

严格按裁决 §5.3 顺序，两读数均留档：
1. **先补坑手册**：`note/02_问题与坑.md` 新增坑100（反向静态边反例来源、退役决定、正形顺序）。
2. **收白名单**：`test_extrinsics_repo.py` 移除 `deeprobotics_local_height_map/.../height_map_mini.launch`，
   保留 lio_relay 允许项并注释“口径＝无任何反向边”。
   **删除前预期报错**（`edge_test_before_delete.out`）：`FAIL: test_no_hardcoded_body_to_base_edge`，
   扫出 `height_map_mini.launch` 的 base_link→body 反向边 → 证明测试仍有分辨力。
3. **再删实体**：`git rm` 63 件（`deeprobotics_delete_stat.txt`：63 files changed，3309 deletions）。
   `profiles.json` 的 `local_packages` 移除 `deeprobotics_local_height_map`。
4. **复跑转绿**（`edge_test_after_delete.out`）：`Ran 7 tests ... OK`。

## 3. 反向边静态防线同步（判据载体，口径变化如实登记）

`v_tf_edge_conflict.sh` 随迁移同步扫描面与口径，**未放宽**：
- 扫描面：`ws/src` → `navigation`；关节面扩为 `navigation` + `subprojects/simulation/ws/src`。
- C3：由“必须扫到已知反向边并核 enable_urdf”改为**断言反向边零命中**（反例已退役，坑100）。
- C5：由“树内 49 件计数”改为“基线 49 件全等 + 未入基线登记一致”（树已含 elevation/message_logger，旧计数条件本已失真）。
- 结果（`tf_edge_gate.out`）：**PASS=7 FAIL=0**（C1 阳性对照仍辨认 lio_relay 的 body→base_link；
  C6a 阳性对照认出 `base_to_torso`）。
- 注：本件不在 `v3_isolation.sh` 门禁串内（原设计即如此），本次改动按“判据载体变化”随卡登记。

## 4. 构建与安装

- 新代际 `0c7b9aca2636ce83f133faaaf22590e878a19e024de8e427126a32d494bf2f0e`
  （identity_sha256 `f9de47c3…`），`BUILD_RC=0`（`build.log`）。
- 安装审计（`install_audit.txt`）：`symlinks=0`；`share/kindr`、`share/kindr_ros` 在位；
  `share` 内 `deeprobotics` 命中 0；`scan_planner_node` 可执行。
- 门禁：FD-H `PASS=8 FAIL=0 ABSENT=1`（N6 49/49 + 登记一致）；外参单源测试 7/7 OK。

## 5. 路径映射同步（`note/开发避坑指南/04_算法与路径映射.md`）

按迁移结果更新：
- §1 传统 mode launch 入口 → `navigation/robots/lite3_bringup/launch/`；
- §2 SCAN 上游 → `navigation/vendored/30_3rd/`；定位（HDL）→ vendored/20_localization + 地图数据面；
  建图算法本体 → vendored/10_slam/faster_lio；感知/语义 → kindr vendored、deeprobotics 退役；
- §3 驱动/桥 → navigation/robots/drivers + vendored/00_drivers；第三方算法 → vendored 三组 + 数据面
  （`data/third_party_profiles/`、`data/maps/hdl_localization_map.pcd`）。

## 6. pcd2grid

`navigation/algorithms/mapping/pcd2grid` 保持 I-2 归属；零源码 launch/config 包，离线转换入口
`launch/pcd2grid.launch` 仍在（未销账，见裁决 5.4）。

## 7. 文件

```text
kindr_pre_blobs.tsv / kindr_post_blobs.tsv / kindr_blob_compare.txt
deeprobotics_delete_stat.txt
edge_test_before_delete.out / edge_test_after_delete.out
tf_edge_gate.out
plan_lite3.json / plan_x86.json
build.log / install_audit.txt
```