# L1 独立复核报告 · R4-04B（5bcd1998）

- 任务卡：T-20261207-26　被审提交：5bcd1998　复核日期：2026-12-07　结论：**PASS**

## 1. 提交范围
`git show --stat -M 5bcd1998`：35 文件。23 个 R100 纯重命名（README＋22 py，0 内容改动）：`subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/*` → `subprojects/locomotion_lab/dynamics/*`。`lite3_gazebo_sim/CMakeLists.txt` 的 `install(DIRECTORY …)` 移除 dynamics；`scripts/ops/mujoco_replay_gif.py`、`mujoco_snapshot.py` 默认改 `V8_LAB_ROOT`＋`subprojects/locomotion_lab`；regression `a5_v8x1_replay.py --bridge` 默认更新；`GAIT_PARAM_CONTRACT.md` 与 boundary/lite3_description/lite3_gazebo_sim/ws README 引用同步。evidence_b 三件齐（compile_test.out、renames.txt、stale_refs_active.txt=0 B）。

## 2. 唯一性
旧目录不存在（`test ! -e` 通过）；活跃树 grep `lite3_gazebo_sim/dynamics`（排除 note/、archive/、.ai/、.workbuddy/、workspaces/）0 命中，与 stale_refs_active.txt 一致。

## 3. 新路径复跑
py_compile 22/22 通过；`python3 test_gait_completion.py` → Ran 3 tests OK；`test_step_criteria.py` → Ran 6 tests OK；`judge_step([(0,0,0.3),(0.5,0.5,0.3),(1.0,0.9,0.3)],0.4,0.8)` → {'reached': True, 'crossed': True, 'fell': False, 'pass': True, 'reason': 'ok', 'max_x': 0.9}，与 evidence_b/compile_test.out 逐项一致。

## 4. 边界
CMake 安装项变更不经下次 x86 代际重建不生效（本切片未含重建）；实跑矩阵仍受外部 MJCF/ONNX 资产与 MuJoCo 引擎门控，本切片未宣称实跑完成，仅边界备注。非阻断观察：lite3_gazebo_sim/README.md 新链接 `( ../../../locomotion_lab/…` 含前导空格（CommonMark 合法，渲染不受影响）。

- 被审提交（全）：`5bcd1998a96d64edf2c0f1672f943755e4b954f9`
