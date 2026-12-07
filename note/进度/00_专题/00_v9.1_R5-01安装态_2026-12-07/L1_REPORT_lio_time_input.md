# L1 终审 · R5-01 / T-20261208-26 · sim_adapter 逐点 time 透传（订正后）

- 被审提交：`ae1950dfa1351baa0115815078aa2a614d5d845b`（代码，基线 `2babe13a`）；订正 `20bd188df1b64f7a7f8a7274c1bcb1f1cbe37b50`（父 `8a4d3320`，当前 HEAD）；中间 `26be9cfb`/`fe984c49`/`a462fa80`/`8a4d3320`。
- 方式：独立只读复核（git 原件、证据逐件复算、`ros1-slam-sim` 容器内安装件 `--selfcheck` 复跑）；未改生产件、未跑仿真、工作树仅本报告未跟踪。

## 逐项

1. **变更面 PASS**。`git show --name-status ae1950df` 仍为 1 件代码 `navigation/robots/drivers/lite3_drivers/scripts/sim_adapter.py` + `.../evidence_lio_time_input/` 证据；`git show 20bd188d` 恰 3 件证据文档（READING 6+/5−、B0_READINGS 1+/1−、velodyne READING 1+/1−）。澄清：`git diff ae1950df 20bd188d` 全范围含中间 `26be9cfb`/`fe984c49`/`a462fa80`/`8a4d3320`（T-27/T-29 文档、证据与诊断脚本 `scripts/verify/lio_velodyne_diag.sh`），并非“仅 3 文档”；但 `git diff ae1950df 20bd188d -- sim_adapter.py evidence_lio_time_input/run1` 为空，T-26 代码与原始数据零改动。
2. **订正 PASS**。
   - 时间窗：`evidence_lio_time_input/READING.md:3` 06:23–06:25 CST ↔ `run1/meta.json` phase_log wall 1796682268.96 = 2026-12-08 06:24:28 +0800；`run1/cloud_time.jsonl` mtime 06:25:34 +0800；`raw_logs/exitbase.txt`/`exitclean.A.txt` @22:23:41/22:25:42 UTC = 06:23/06:25 CST。
   - 逐帧跨度：`READING.md:36` median 0.0656 / min 0.0487 / max 0.0873 s ↔ `run1/cloud_time.jsonl` 294 帧复算逐值一致；`:35` 全场 min 0.005840/max 0.094495 s 保留且复算一致；`:34` 0/294 帧全零、相位 out99/turn52/back88/post55 与 meta 一致。
   - world 口径：`READING.md:43-44` 删“m1_world 起前=退后”，改“未留前后 sha，不作未变声明”；`find` 确认证据目录只有 pcd.sha256.*、无 world 件。`:42` pcd 未变保留 ↔ `pcd.sha256.before/.after` 同为 `047c7257…`、`run1_console.out:41` “[PASS] 样张 lite3.pcd sha256 未变”。
   - `evidence_lio_turn/B0_READINGS.md:61`、`evidence_lio_velodyne/READING.md:22` 同口径修正；两路 run 目录亦仅 pcd sha、无 world sha。
3. **代码与证据复确认 PASS**。
   - 契约：`sim_adapter.py:52-54` DTYPE_IN `time` `<f4`@20；`:187` `offset_time*1e-9`；`:124` repack 复制 time；custommsg 以 `np.zeros` 基底写入，sensor_cloud 无逐点时间保持 0（padding 依赖见观察 3）。`livox_points_plugin.cpp:615` 5000 ns/点。
   - selfcheck：容器内安装件复跑 rc=0，`点云布局=True time透传=True zcut剔除=True → PASS`（|acc|0.0000、|w|0.000000）。
   - 代际/身份/安装件：`install_identity.txt` generation `6e2319fc…`、identity `45f517a7…`（= generation `identity.json` sha256，复算一致）、install sha `8dd08f0a…` = 源码 sha256（复算一致）；`build_generation.rc=0`；environment sha `3ea6015f…` 与 `identity.json:319` 一致；四 rospack 包均落该代际（`run1_console.out:4-8`）。
   - 实跑：`run1.rc=1`；`raw_logs/stageA.txt`、`run1_console.out:33,39` A④ 0.1220 FAIL、`lio_loop=114.714`、`gt_loop=0.482`、IMU 200/点云 10 Hz；无 LIO 改善声明（`READING.md:40-41`、矩阵“仍几十米级发散”）。
   - 消费侧未动：`pointcloud_preprocess.cc:219` 仍 `added_pt.curvature=0.0f`；该文件末次提交 `3df45407`，ae1950df 未触。
4. **矩阵/评估同步 PASS**。`LIO_CAUSE.md:117-127`、`R5-01_RESULT_MATRIX.md:111,130-132`、`R5-01_EXIT_ASSESSMENT.md:28,52` 的 T-26/T-27/T-29 读数与证据一致。Velodyne 诊断独立复核：`cloud_time.jsonl` 295/295 非零、min 0.005840/max 0.094475；`run1_console.out:37-38,43` A④ 0.1213、`lio_loop=54.064`、`gt_loop=0.490`；`temp_diff.txt` 仅改 /tmp 副本，生产 launch/smoke/yaml/vendored 未改（`git status` 干净）。
5. **工具基线 PASS**。`dev.py docs --check` 仅存量“04 段数 548≠537”（rc=9）；`lint_notes.py` rc=5、断链 36 为既有基线、空件 0；三文档未入断链/空件/戳失真，孤儿状态为证据目录既有形态（引用仅反引号文本），非本轮新增；`READING.md ×3` 同名组为信息项、不参与退出码。

## 非阻断观察

1. `evidence_lio_velodyne/READING.md:21` “yaml `:33` 明写…绝不可修正为 2”：语句实体在 `faster_lio_outdoor.yaml:38`（`lidar_type` 注释块 `:33-39`，CONSUMER_EVAL 引 `:33-39`）；建议改 `:38`/`:33-39`。语义成立，仅行号精度问题。
2. 三证据目录 `sha256sums.txt` 仍记订正前文档 sha（READING 07b6e9ee/B0 cfb145d5/velodyne c7071d93 vs 现值 4677af72/6e7d09f0/122ca8a4）；`sha256sum -c` 将对文档条目报失配，原始数据条目全对。属“只改文档、不动原始证据”的取舍，建议清单侧加注或按流程刷新。
3. sensor_cloud 分支不再由 adapter 显式清零，依赖上游 pcl::PointXYZI offset20-23 padding=0；本轮 custommsg 与 selfcheck 未覆盖该分支（沿用上轮观察）。
4. selfcheck 断言为首/末/非零计数，未逐点顺序比对、未覆盖 ns→s 换算；`READING.md:27` “非零保序、零输入仍为 0”表述略强（沿用上轮观察）。
5. 范围口径：`git diff ae1950df 20bd188d` 含中间提交与诊断脚本（见 1）；“仅 3 文档”仅对单提交 `20bd188d`（等价 `8a4d3320..20bd188d`）成立。

## L1 判定：PASS

- 上轮三项 FAIL 均已闭合：world 声明删除并明示无 sha、逐帧跨度与 `cloud_time.jsonl` 逐值一致、运行时间窗与 mtime/meta/exit 日志一致（UTC+8）。
- 代码契约、代际/身份/安装件 sha、294/294 非零、A④ 0.1220/`lio_loop` 114.714、C16 `curvature=0` 未动、无 LIO 改善声明均复确认；矩阵同步无 T-26 失实表述；仅余行号/表述/清单类非阻断观察。