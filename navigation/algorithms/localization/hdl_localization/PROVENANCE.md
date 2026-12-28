# hdl_localization · 来源与补丁

- 上游：HDL Localization（koide3）ROS1 工程；package 版本 0.0.0，许可 BSD。
- 本仓导入提交：`f09a2ccd`。
- 本仓补丁：
  - `b08d5995`：输入护栏与回调互斥（未完全消除崩溃，见提交说明）。
  - `28a75e26`：空指针解引用段错误最小修复，取得定位误差。
  - R4-07I-2：`launch/hdl_localization.launch` 增 `globalmap_pcd` 参数（默认经包内指针解析），便于显式指向数据面地图。
- 数据：`data/map.pcd` 为相对符号链接，实物 `data/maps/hdl_localization_map.pcd`（R4-07I-2 迁出）。
- 既有缺口（登记，不改）：本包上游无 `install()` 规则，nodelet/launch/data 不进入安装态；当前运行签名沿用源码/devel 路径。
- 迁移：R4-07I-2 自 `ws/src/20_localization/hdl_localization` 迁入。
- 2026-12-26：随活动第三方源码去特殊分类迁入 `navigation/algorithms/localization/hdl_localization`；源码字节未改。

- 2026-12-28 · T-20261228-04 · 提交 `7640a44e` 在 `components/` 登记离线回放接口，`CMakeLists.txt` 随包安装，保留上游求解与控制行为。
- 2026-12-28 · T-20261228-04 · 提交 `e22033f2` 在 `components/component.json` 标明里程计位姿输出，`components/manifest_hdl_nodelet_group.json` 声明已有的先验点云输入，便于装配前核验定位接口。
