# plan_manage（scan_planner）· 来源与补丁

- 上游：SCAN/ego-planner 系 `plan_manage`，ROS 包名 `scan_planner`；package 版本 0.0.0，许可字段随原件（TODO）。
- 本仓导入：`39ebbd85`（五包原样拷入）。
- 本仓补丁：无上游源码改动；`launch/lio_relay.launch` 为外参单源测试的允许项（文件本体未改）。
- 迁移：R4-07I-3 自 `ws/src/30_3rd/plan_manage` 同字节迁入；本文件为唯一新增件。
- 内迁：2026-12-17 T-20261217-05 自仓外 `third_party/navigation/vendored/30_3rd/plan_manage` 同字节迁入 `navigation/algorithms/planning/local/3d/scan_planner/plan_manage`；49 件基线保持全等，本文件新增记录不改基线。

- 政策更新：2026-12-23 主理人取消上游源码冻结；此后上游源码可直接修改，改动按 `note/09_跨工具协作契约.md` 第 2 节第 4 条在对应 `PROVENANCE.md` 登记「提交 SHA + 文件 + 原因」；49 件基线只作历史快照，不再判必须全等。
- 项目整合（2026-12-23，提交 b15ef458）：原 `scan` 壳包的 `launch/`、`scripts/`、`verify/`、`README.md` 并入 `scan_planner/plan_manage`，删除独立 `scan` ROS 包；launch 与验证统一改用 `$(find scan_planner)` / `pkg="scan_planner"`，安装规则并入本包 CMakeLists。
- 运行修复（2026-12-23，提交 39cf0a0a）：`scripts/scan_local_bridge.py` 按实时观测几何摘要复用 live evaluation/route live 检查并纳入动态/B样条缓存键，避免 1Hz 心跳重算（实测单次回调 0.5–1.1s）阻塞 ROS 回调导致 cloud 源戳滞后>1s 锁死 `E_TRAV_INPUT_STALE`；输入时效/视图/能力门控不变。
