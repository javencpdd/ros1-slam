# R3-06 阶段收口登记（G1–G10 终态，2026-12-06）

> 基线：`e20aee48`（R3-06H 收口后 HEAD）。依据：`note/计划书v9.1/施工计划.md` R3-06 行、
> `note/进度/00_专题/00_v9.1_R3-06_归属盘点_2026-12-05/README.md` G1–G10、各切片提交与证据目录。
> 性质：阶段完整性登记，不移动源码、不改判据；G6 按施工计划「登记暂留项的依赖、退出条件与责任包」落册。

## 1. G1–G10 终态

| 编号 | 内容 | 终态 | 提交 | 证据 |
|---|---|---|---|---|
| G1 | lite3_scan 适配族 → `planning/local/spatial/scan` | 已迁入 | `df5751fb`（R3-06B） | `00_v9.1_R3-06B_SCAN适配迁入_2026-12-05` |
| G2 | lite3_safety/lite3_supervisor 适配层并入 safety_core | 已并入 | `c1c06f84`（R3-06C） | `00_v9.1_R3-06C_safety适配层并入_2026-12-05` |
| G3 | cmd3d_mux/kinematic3d 拆分迁入 | 已迁入 | `5ed5692b`（R3-06D） | `00_v9.1_R3-06D_cmd3d_kinematic_迁入_2026-12-05` |
| G4 | v8_algorithm 残余（标定判据/地形守卫/空壳） | 已处置退役 | `f4ede530`＋`78dbf289`（R3-06I） | `00_v9.1_R3-06I_v8算法包退役_2026-12-06` |
| G5 | v8_msgs → `interfaces`（正式名 nav_msgs_ext） | 已迁入 | `24616cb8`（R3-06E） | `00_v9.1_R3-06E_v8_msgs并入interfaces_2026-12-05` |
| G6 | lite3_perception（w3 高程节点） | 已按 v9.1 目标归位 perception（能力仍搁置） | `84ed6cb6`（R3-06-G6） | `00_v9.1_R3-06G6_w3高程节点归位_2026-12-06` |
| G7 | NDT 监测按正式名 ndt_odom_monitor 迁入定位域 | 已迁入 | `bc789598`（R3-06G） | `00_v9.1_R3-06G_NDT监测更名_2026-12-05` |
| G8 | pipeline_tracking → `navigation/platform/lite3_task_tools` | 已迁入并退役 50_task | `65eb9087`（R3-06H） | `00_v9.1_R3-06H_任务工具迁移_2026-12-06` |
| G9 | verification 迁入目标树 | 已迁入 | `66f14e40`＋`2b11ab2f`（R3-06J） | `00_v9.1_R3-06J_verification目录迁入_2026-12-06` |
| G10 | 2D 导航栈（lite3_navigation/flat2d/planar 等） | 人类已裁定移出 v9.1（2026-12-05，R3-06F 登记） | `8f575c06` 及三轮修复 `384933df` | `00_v9.1_R3-06F_2D导航退役_2026-12-05` |

R3-01～R3-05 的阶段切片（全局规划 `9734d461`、局部规划/跟踪 `f2e81f49`、几何/高程/地图
`f4a9ae63`/`5185790e`/`fa0517a6`、R3-04A `dad4aa6a`、公共通行评估离线 `199b8b00`）均已按
各专题证据收口；R3-05 在线防火墙仍按计划行 E 延后，须 OPN-03/原权限裁决后另片实施。

## 2. G6 暂留登记（w3 高程节点）

- **现状**：`ws/src/30_perception/lite3_perception` 4 个受管文件（`CMakeLists.txt`、
  `package.xml`、`README.md`、`scripts/w3_elevation_node.py`），**不在** lite3/x86_sim
  构建闭包（`plan` 的 packages 均无 `lite3_perception`），无 launch/manifest 消费者。
- **在册拘束**：
  1. R278 部署架构师落点裁定（留底 `note/进度/v7/S1/SCAN集成/证据/log/raw/r278_3d_release/21_xiaozhang_landing.txt`）
     指定落点＝`ws/src/30_perception/lite3_perception/scripts/w3_elevation_node.py`，明言"不新建包、不入
     ws/src/40_navigation"，并经主理人批准；S1 件仍属"搁置面、不投入"，#46/B6 未销。
  2. 设计合同件 `subprojects/simulation/ws/src/lite3_gazebo_sim/verify/v_w3_terrain_design_contract.sh`
     的 W5 硬编码上述落点路径并断言"落点件在位且全盘唯一"，W8-3 断言落点裁定留底点名该节点；
     移动或删除会使 W5 判"违落点裁定/放行未开工"。
  3. `lite3_bringup/config/elevation_costmap.yaml` 约定该节点以 `~elevation/...` 私有命名空间读取
     （S1/S2 同批契约）。
  4. `scripts/verify/pyst_face.txt` 面清单含该 `.py`（面派生式限 `ws/src`）。
- **冲突**：v9.1 目标归属（`navigation/algorithms/perception`）与 R278 落点裁定及合同件 W5/W8 的
  "落点唯一/落点留底"判据直接冲突；迁入、退役或改合同件均属设计域表述，需设计/主理人裁定。
- **依赖**：设计域裁定（三选一）——(a) v9.1 目标归属正式取代 R278 落点，迁入
  `navigation/algorithms/perception` 并同步 `elevation_costmap.yaml` 私有命名空间、合同件 W5/W8
  路径与 PYST 面；(b) 按死代码退役并同步删除合同件相关断言与 PYST 面；(c) 明确继续搁置并保持
  ws/src 原位（G6 转为长期暂留）。
- **退出条件**：上述裁定签发后，按裁定完成迁移/退役/保留登记，并复跑 SYN/PYST、合同件适用断言
  （或在裁定中明确豁免）与安装/运行面核验。
- **责任包**：R3-06 残余，裁定后另立新卡（预计 R3-06K）。
- **对下游影响**：不阻塞 R4-01～R4-05（不在构建闭包、无 launch/manifest 消费者、不参与六系统
  安装/运行）。
- **2026-12-06 处置（R3-06-G6，`84ed6cb6`，独立 L1 PASS）**：按 v9.1 签发目标将 4 件迁入
  `navigation/algorithms/perception/lite3_perception`；v9.1 归位取代 R278 落点（留底保留、仍点名节点），
  合同 W5 落点断言与全盘唯一搜索随目标树同步，pyst_face 70→69；节点能力仍搁置（#46/B6 不变、
  不投入、不在构建闭包），不触发代际重建。本行由"暂留"转"已归位"。

## 3. 对下游的依赖满足说明

- R4-01 Gazebo 前置 R3-06：本轮已将其余可迁切片全部收口，G10 由人类 2026-12-05 裁定移出，
  G6 按施工计划以"暂留项＋依赖/退出条件/责任包"登记且不进入任何构建/运行闭包。按用户
  2026-12-05 指令「局部联调或待裁事项只阻塞受影响的工作，其余具备条件的组件继续推进」，
  R4-01 可在 G6 裁定悬置期间推进；G6 不构成 R4-01 的替代保护缺口。
- 若设计域裁定选择 (a)/(b)，只需回补本行登记与合同/PYST 面，不影响 R4 已完成的系统边界。

## 4. 证据链

- 各切片回归、代际、探针与 L1 证据见上表专题目录；R3-06H 终版索引 22 条（`L1_独立复核报告_65eb9087.md` 入库）。
- 本件只登记状态，不重算各切片读数；数字口径以各专题 README/L1 报告为准。