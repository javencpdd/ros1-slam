# L1 复核 · R5-01 LIO pose 轨迹与时戳量化（方案 4） · 8758d44a

- 被审提交：`8758d44a0fd9ad5479e1f7863f9ba1f67825d7ce`
  （test(R5-01): LIO pose 轨迹与时戳量化（方案4），父 `5c4261f4`）。
- 任务卡：`.ai/tasks/T-20261208-08.md`；数据源 `evidence_flypoint_raw/run1`
  （295 云帧，代际 `ee805c11…`）。
- 审验方式：独立 L1 子代理、只读复核；逐件读原件，并以提交版
  `scripts/verify/pose_divergence.py`（blob `c74c2d94…`）在 `/tmp` 对
  `run1/poses.jsonl` 重放，`pose_summary.json`/`pose_alignment.csv`/
  `pose_trajectory.svg` 与提交件**逐字节一致**；另以独立脚本从 `poses.jsonl`
  按相对轨迹口径复算阈值、方向与误差形态；时戳域按 `time_domain.json` 复算；
  2026-12-08；主代理未参与判断。
- 结论：**PASS（10/10，无阻断）**

## 清单与证据

1. **变更面与作用域 PASS**：`git show --name-status 8758d44a` 共 11 件、+8543/−3——
   代码仅新增 `scripts/verify/pose_divergence.py`（205 行），文档仅
   `R5-01_RESULT_MATRIX.md`（+2/−2）与 `evidence_flypoint_raw/README_RAW.md`
   （+9/−1），其余 8 件全在 `evidence_pose/`；无 `navigation/`、`subprojects/`、
   `ws/` 生产件、LIO 参数、外参、CSV 或既有判据改动；`.ai/` 生成件未动，
   复核时工作树干净。提交面全在任务卡白名单内，`note/` 未入可执行代码副本。
2. **数据源与代际 PASS**：`run1/poses.jsonl` 1771 行 = GT 1476 + LIO 295；
   `frames.jsonl` 295 行；`meta.json` frames=295、install prefix 为
   `…/ee805c11…/install`；`run1_console.out` 第 4 行 `MODE=install` 同代际；
   `raw_run1/mappingA.log:1289` 参数 `/common/time_sync_en: True`、
   `/common/lid_topic: /rslidar_points`、`/common/imu_topic: /livox/imu`；
   `raw_run1/stageA.txt` 与 console 一致：`fly_ratio=0.0768`、`rtf_motion=0.453`、
   `lio_loop=40.363`、`samples=240`。
3. **pose 对齐读数 PASS**：`pose_summary.json` 与独立复算一致 —— 对齐样本
   **294**、窗 **14.977–44.280 s**（GT 50 Hz、LIO 10 Hz）；首达阈值：
   0.15 m @ **15.977 s**（out；dx −0.0408、dy +0.0291、dz +0.1614，|e|=0.169）、
   0.5 m @ **18.374 s**、1.0 m @ **22.374 s**（均 out）、
   5.0 m @ **33.473 s**（back；dx +4.1431、dy +1.1599、dz +2.6803，|e|=5.069）。
   `pose_alignment.csv` 295 行（表头+294 样本），逐行 stamp 与复算一致，
   `err_m` 最大差 5.0e−5（CSV 四位小数舍入）。
4. **误差形态 PASS**：末端与最大误差 **173.9253 m**（最小 0.0）；首超后
   **262 步增、21 步减**，非单调；最大单步跳变 **3.3792 m** @ 44.28 s（post，
   170.5461→173.9253）；15.977 s 方向以 dz 为主（dz/|e|=0.955），5 m 档转为
   x/y 主导（方位 15.64°），与 `POSE_TIMESTAMP.md` 表述一致。
5. **脚本重放一致 PASS**：`python3 scripts/verify/pose_divergence.py --run
   …/evidence_flypoint_raw/run1 --out /tmp/pose_replay` 成功，summary/CSV/SVG
   与提交件 `diff` 为空；脚本只输出量化结果，无 PASS/FAIL 判定逻辑；重放写
   `/tmp`，未污染仓库。
6. **时戳域 PASS**：`time_domain.json` 复算 —— `/clock` n=953、中位间隔
   **0.001 s**、stamp 2.356–3.308 s；`/livox/imu` n=5、**0.005 s**；
   `/rslidar_points` n=5、中位 **0.1005 s**；wall 1796672928.27–1796672930.49
   （≈1.7967e9）对 stamp 2–3 s，三者均仿真域、无 wall 时间戳泄漏。
   IMU−clock 中位 **−0.001 s**、max_abs **0.001 s**（5 对全 −0.001）；
   scan−clock 中位 **−0.146 s**、max_abs **0.169 s**（5 对 −0.118…−0.169），
   与文档读数一致。
7. **time_sync_en 门与量化边界 PASS**：`mappingA.log` 实跑参数
   `time_sync_en: True`（源码配置 `navigation/robots/lite3_bringup/config/
   faster_lio_sim_c16.yaml:15` 同为 true）；门实现为
   `navigation/vendored/10_slam/faster_lio/src/laser_mapping.cc:403`
   `time_sync_en_ && !timediff_set_flg_ && abs(last_timestamp_lidar_ −
   last_timestamp_imu_) > 1`；`mappingA.log` 无 `Self sync` 行（grep 0），
   0.146 s <1 s ⇒ 未触发，与文档“不触发自同步、不是域错配、只量化不据此归因”
   一致；文档未把时戳滞后写成发散原因。
8. **B 判读撤回 PASS**：`README_RAW.md` §5 明确“§2 的 `B_registration_only`
   **撤回**：raw 的 `|z|>10` 是在传感器系计数，恒为 0 由坐标系姿态决定，不能
   证明输入无野值；输入野值问题仍未证，若续查须先把 raw 经 TF 变换到 map 系
   再判”。`R5-01_RESULT_MATRIX.md` Stage A 行同步写“raw 传感器系 B 判读已撤回”，
   矩阵全文 grep 无残留 `B_registration`/“B 配准后野值”结论。
9. **矩阵与文档口径 PASS**：矩阵仅 4 行变化（证据根增列 `evidence_pose/`；
   Stage A 行补 pose/时戳读数），状态仍 `FAIL（安装接线 PASS）`，退出条件未变，
   §6 保留“R5-01 未达正式出口”；未新增 PASS、无修复声称、未改判据。
   `POSE_TIMESTAMP.md` 明写“只做量化，不写 PASS/FAIL；未改 LIO 参数、生产代码、
   阈值或外参”，其表内数值与 `pose_summary.json` 逐项一致。
10. **SVG/CSV 落盘可读 PASS**：`pose_alignment.csv` 13 列 295 行可解析；
    `pose_trajectory.svg` 为合法 XML（2 条 polyline、2 个 circle、4 条 text），
    含 GT/LIO 相对轨迹与首超点标注（“first exceed at 15.977s (out)”），
    与 CSV 同源。

## 非阻断

- `time_domain_stdout.txt` 比 `time_domain.json` 多末尾一个 `/clock` 样本
  （stamp 3.312）；两者统计字段相同。该差异与脚本“先写 json、后 print”间隙
  回调线程再追加样本的竞态一致，判为竞态痕迹而非手改读数；建议后续一次性
  序列化以消除歧义。
- `pose_trajectory.svg` 的边界框只按 GT 范围计算（脚本 `pts[:, :2]`），
  LIO 发散后仅 145/294 点落在画布内；首超点与起始段可读，全程轨迹以 CSV 为准。
  建议后续把 LIO 范围并入 scale。
- `README_RAW.md` §2 正文仍保留原 B 结论，撤回仅见追加的 §5；单独引用 §2 仍会
  读到旧口径，建议在 §2 结论行加指向 §5 的就地标注。前批
  `L1_REPORT_flypoint_raw.md` 仍以 `B_registration_only` 为该批 PASS 依据，
  历史报告不回改，后续引用应以 §5 为准。
- `README_RAW.md` §5 的“恒为 0 由坐标系姿态决定”是几何断言，但 raw 点集未归档
  （`raw_fly/` 为空、`fly/*.npy` 为配准后点），无法用归档数据复算该机理；
  撤回结论所依赖的“传感器系计数不等价于 map 系野值”成立，建议措辞收敛为
  坐标域不等价，避免“恒为 0”被误读为已证。
- `POSE_TIMESTAMP.md` 称“0.15 m 读数的 95% 是 z”，实为 dz 占误差矢量模的
  95.5%（按能量为 91.2%）；措辞可再精确。
- `POSE_TIMESTAMP.md` 未记录确切命令行（仅脚本与数据源），重放已证可复现；
  建议补一行命令以便复核。
- 方案 4 交接件中的 `/Odometry` 单写者断言（Publishers 恰 1）不在本提交；
  本任务卡目标未要求，留后续卡处理。

**L1 判定：PASS。**