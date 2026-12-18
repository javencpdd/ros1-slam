# T-20261218-11 · Console 多角色算法组合与 BT 接入

> 最新更新时间：2026-12-18；负责人：qoder；边界：仅 Console/scan 壳/文档与 host 测试；真机/ARM **NOT_RUN**；只 commit 不 push；不改上游 `scan_planner`、冻结阈值/判据与旧证据。

## 1. 实现

- **场景目录角色化**：`subprojects/console/console/scenarios.json` 为 `two_floor` / `p4_hdl` / `far_scan` 增加 `roles`
  （`mapping`/`localization`/`global`/`local`）白名单与默认项：
  - `two_floor`：mapping=prebuilt_map（固定）、localization=carrier（固定）、global=support|pct、local=local_native（固定）；
  - `p4_hdl`：mapping=prebuilt_map（固定）、localization=hdl（固定）、global=support|far、local=local_native（固定）；
  - `far_scan`：mapping=super_lio（默认）|faster_lio、localization=mcl_3dl（固定）、global=far_scan（固定）、
    local=scan_planner（固定，navi_mode=3）。
- **API 校验/构建**：`scenarios.py` `load_catalog` 校验 role 键集/选项/默认唯一/`global` 与 `algorithms` 一致；
  `validate_request` 接受可选 `roles`（省略时兼容旧请求：global=algorithm、其它取默认；非法键/选项/global 冲突拒绝）；
  `build_dispatch` 在计划/状态中带 `roles`，`far_scan` 把 mapping 角色经 `FAR_SCAN_ESTIMATOR` 透传；`agent.py` 场景状态新增 `roles`。
- **UI**：`console.html` 场景卡片把算法拆为 建图/定位/全局规划/局部规划 四个角色选择（复用 `scenario-algorithm` 作全局规划，
  新增 `scenario-role-mapping/localization/local`），`console.js` 按场景填充角色并随下发 body 发送 `roles`（global 同步 algorithm）；
  README 同步角色语义/兼容/透传开关。
- **scan 壳**：`navigation/algorithms/planning/local/spatial/scan/verify/v_scan_far.sh` 读取 `FAR_SCAN_ESTIMATOR`（默认 `super_lio`），
  仅允许 `super_lio|faster_lio`，非法值 FATAL rc=2；将 `estimator:=` 透传给 `roslaunch scan_far_sim.launch`；README 登记。

## 2. 测试与证据

- `test_scenarios_api.py`：目录 roles 断言、far_scan mapping faster_lio 构建 `FAR_SCAN_ESTIMATOR=faster_lio`、默认
  `FAR_SCAN_ESTIMATOR=super_lio`、agent state `roles`、非法 role/unknown role/global 冲突/roles 非对象均 400；与 UI 静态断言合计
  `11 tests OK`；Console 宿主 11 模块 **61 tests OK**、node **ALL PASS**、`node --check console.js` rc=0。
- `v_scan_far.sh`：`bash -n` rc=0；非法安装前缀仍 FATAL rc=2；非法 `FAR_SCAN_ESTIMATOR=bogus` FATAL rc=2（`t11_bad_est.txt`）。
- 边界：只描述/校验/透传角色，不改各场景固定角色链的实际算法；`two_floor` 仍仅 `plan|execute` 原运行脚本、`p4_hdl` 仍外部链、
  `far_scan` faster_lio 为显式对比选项（本轮未重跑仿真）；真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。
- 证据：`t11_targeted.txt`、`t11_console_all.txt`、`t11_node.txt`、`t11_bashn.txt`、`t11_bad_prefix.txt`、`t11_bad_est.txt`、`docs_gates.txt`、L1 报告（后置归档）。
