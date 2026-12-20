# 2026-12-20 · 清理 L2-01 与 L-04 历史切片号文字

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-08`（`T-20261220-07` 因白名单漏 `note/编译` 且未改文件而作废）。基线 HEAD `b708e049e7c41953c5fb33e28ebcad282f724324`。

## 范围与改动

- L2-01：`subprojects/simulation/ws/src/gazebo_sim/README.md:48` 的「原v8预检」改为「窗口预检」，与同段指向的 `scripts/verify/nav_window_preflight.sh` 语义一致。
- L-04：清理 `git grep -nE '\bV8-[A-Za-z0-9]|V8 support'`（排除 `note/ data/ archive/ opt/ third_party/ thirdparty/ logs/ *.log`）在基线命中的全部 120 行 / 73 文件；替换为中性描述（如 `V8-08`→`support_map`/`高程建图`、`V8-09`→`全局规划`、`V8-10`→`轨迹检查`/`跟踪面`、`V8-12`→`定标`、`V8-13`→`回归矩阵`/`双轨`、`V8-X1`→`MuJoCo`/`270 策略`/`四足`）。
- 生成源同步：`scripts/ops/compile_notes.py` 的工作包索引说明去掉 `V8-NN` 字面量，重生成 `note/编译/索引.md` 与 `note/编译/工作包/未分类.md`；匹配历史标题的 `WP_RE` 正则保留，不改统计行为。
- 夹具/描述同步：`contracts/fixtures` 的 `source` 文案改为 `M0 development budget, calibrated later`；`map.v3.json` 标题改为 `Support map v3`（两份校验确认一致）。
- 功能数据同步：`regression/calibration_data.py` 的 `tracks.evidence` 文案改为 `双轨（真值轨/估计轨）`（纯标签，未改数值/结构），并同步重算 golden digest：`37f653f039c55dfe066aadb49da3faade041c76ffa1cfa816f28c8f6f6d6d254` → `bdfac115bd44de2797c33a269eb975b0b728e000f8e4b7787ee96aa532a67c2e`。
- 提交 `58e09b4b` 含 77 个已跟踪文件（76 M + 1 A，+163/−125）：73 个 L-04 文件 + `gazebo_sim/README.md` + 2 个编译索引页 + 本 README（38 行）。

## 保留边界

- 真实机型/模型资产名与脚本文件名保留：`configs/robot/lite3_robot_v2.json`、`Lite3.urdf`/`Lite3.xml`、`lite3_policy.onnx`、`a5_v8x1_*` 文件与引用；不重命名这些文件。
- 历史面不改：`note/进度/v8`、`note/进度/v7`、`data/`、`archive/` 等旧证据与历史链接不修改；`note/编译` 仅更新两页生成文案。
- 不改逻辑、阈值、配置数值、判据规则或 ROS/构建结构；`calibration_data.py` 仅改证据标签文字并同步摘要。

## 验证读数

- 扫描清零（与基线同口径）：
  - 基线 `b708e049`：`120` 行 / `73` 文件（阳性对照）；
  - 当前工作区：`0` 行 / `0` 文件。
- L2-01：`git grep -n '原v8预检\|原 v8 预检' -- subprojects/simulation/ws/src/gazebo_sim/README.md` 零命中。
- 语法：51 个修改 `.py` 内存 `compile()` 通过（`PY_SYNTAX_OK 51`）；17 个修改 `.json` 解析通过（`JSON_OK 17`）。
- 定向 unittest（全部 rc=0）：
  - 算法/地图/运动：`test_support_map` 12、`test_elevation` 5、`test_support_planner` 12、`test_ros_node` 6、`test_map_service` 11、`test_step_criteria` 6；
  - nav_platform：`test_contracts` 10、`test_registry` 21、`test_delivery` 5、`test_orchestrator` 15、`test_scenarios` 7、`test_composer` 22、`test_declarations` 4、`test_io_match` 6、`test_calibration` 63、`test_regression` 9、`test_a5_v8x1_bridge` 8、`test_enforcement` 14、`test_tracking` 7、`test_trajectory_checker` 11。
  - `calibration.assert_digest()` 返回更新后的 `bdfac115…c2e`。
- 门禁：`python3 -B scripts/ops/compile_notes.py --check` → `[check] 一致`（rc=0，43 页）；`python3 -B scripts/dev/dev.py docs --check` → `[check] 一致`（rc=0）；`git diff --check` rc=0。
- `python3 -B scripts/dev/dev.py lint` rc=5：断链 1 为既有 `note/进度/00_专题/00_v9.1_ACTIVE_LEGACY_TOKEN_CLEANUP_2026-12-20/L1_独立复核报告_round2.md` 的相对链接（HEAD 已存在）；孤儿/戳失真为既有提示，本卡未新增断链。

## 边界

- 只 commit 不 push；未进真机、未跑 ARM（真机/ARM NOT_RUN）；未启动 Gazebo/容器运行。
- 旧失败证据与 `note/data/archive` 历史不改；`/home/ysc` 只读未写。
- `note/` 仅新增本文档，无代码/脚本副本。

## 独立 L1 复核与低项处置

- 首轮独立 L1（`L1_独立复核报告.md`，被审提交 `58e09b4b8131f65855038b97f8ae4fb30d6208b7`）：结论 PASS，blocker 0 / medium 0 / low 1 / info 6。
- 低项 L-01（`GAIT_PARAM_CONTRACT.md:118` 的 Runbook §8 引号引文与原文不再逐字一致）：已改为不加引号的同义禁令表述，语义不变。
- info 处置：I-02（本 README 计数）已订正为 77 文件；I-06（`scenarios.py` SC04 note 孤立 `（B2）`）已去除。
- 保留说明：I-01（golden DIGEST 轮换未在 `note/04`/`note/07` 登记）因两文件在白名单外且本次仅改标签文字、数值/结构未变，留待另卡；I-03（`mujoco_replay_gif.py --label` 默认文案变动）为 L-04 清理产物，无测试/文档依赖旧默认；I-04（编译索引逐字搬运历史标题中的 `V8-X1`）按生成器零幻觉边界保留；I-05（白名单外 `docker/README.md:142` 同类旧措辞）按作用域保留。
