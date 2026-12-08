# L1 独立复核报告：T-20261208-49 矩阵登记 T-47/T-48 转向 IMU 实测（docs-only）

> 复核单元：`qoder-l1-t49`；会话：`l1-t49-20261208`；复核者：`qoder`（独立 L1，只读复核，非施工者）。
> 被审提交：`01c1b099eeb23a920e864e46983ccab330d09234`（2026-12-08 18:06:05 +0800，main HEAD）。
> 基线父：`6cb89b7a71bec955616f63afbc959d7c79eb9157`（复核区间 `6cb89b7a..01c1b099`）。
> 任务卡：`.ai/tasks/T-20261208-49.md`（docs-only：仅同步矩阵 §6 Stage A 行指针与 §9 新增）。
> 上游证据：`evidence_lio_stagea_imu/README.md`（T-48，L1 三轮 PASS 于 `77e1464f…`）、
> `evidence_lio_stagea_imu/GYRO_FRAME_ADDENDUM.md`、`LIO_CAUSE.md` §12–§14、`evidence_lio_simreal/`（T-47）。
> 复核日期：2026-12-08 CST。
> 临时目录：`/tmp/l1_t49/`（`show_full.diff` 为完整提交 diff；其余只读引仓内证据，未复跑仿真）。
> 唯一写入（仓内）：本报告 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/L1_REPORT_matrix_sync_t47_t48.md`。
> 其余全部只读；未 `git add/commit/push`，未触碰未暂存 `evidence_scan_obs/run8_diag/scan.log`。

## 0. 总评

**PASS。** 改动面、数据一致性（抽查 10 项逐项对齐且原始件自产复核）、口径与边界、门禁旁证、
提交边界五项全部通过；未改 57/2/2、未改判据、无因果断言。仅列 2 条非阻碍观察（§5）。

## 1. 改动面（PASS）

- `git show --name-status 01c1b099`：唯一改动
  `M note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md`，无其它仓内文件。
- `git diff 6cb89b7a..01c1b099 --stat`：`1 file changed, 14 insertions(+), 1 deletion(-)`——
  两处 hunk：①§6 Stage A 行尾部追加 T-48 指针（1 行改）；②文末新增 §9 共 13 行（表头 2＋表 5＋空行＋结尾 2 条 bullet），
  文件行数 158→171，章节编号 `## 9.` 唯一、无重复、无格式异常。
- 文件 blob 三元对齐：工作树 = 提交 `e75a40011a2ee8621a0b2035a39156bd7a410301`，基线父
  `dca271d5611e3cfbdd0ac182f803487366ca33d2`，与 diff 头 `dca271d5..e75a4001` 一致；工作树与提交间 `git diff 01c1b099 -- <matrix>` 为空。
- 提交父实测 `6cb89b7a71bec955616f63afbc959d7c79eb9157`，与卡片基线一致。

## 2. 数据一致性（PASS，抽查 10 项逐项对齐）

§9 数字与上游证据文档核对，并尽量回溯原始 JSON/console 自产复核：

| # | §9 矩阵表述 | 上游证据原文 | 自产原始件复核（本会话读数） |
|---|---|---|---|
| 1 | T-47 旧口径 −3.280%/−3.264%；新口径 +0.114%/+0.144%；内部窗 +0.152%/+0.201% | GYRO_FRAME §2 表；LIO_CAUSE §13 同值 | `gyro_frame_readings.json`：run1 `old residual_pct=-3.28`、`new=0.114`、`interior new=0.152`；run2 `old=-3.264`、`new=0.144`、`interior new=0.201`——逐项一致 |
| 2 | T-48 三跑 A④ **0.1535/0.1334/0.1377 FAIL**（fly 13–15%） | README §2；LIO_CAUSE §14 | `run{1,2,3}_console.out`：`fly_ratio=0.1535/0.1334/0.1377`，`[FAIL] A④: 飞点 … ≥1%` 三跑在位 |
| 3 | 首 bundle **G/\|mean_acc\|=0.9998/0.9996** | README §3.2 表（run2/run3） | `imu_readings.json` `init_bundle`：run2 `g_over_norm=0.999796`（n=569，mean=[−2.54,−0.0006,9.4775]）、run3 `0.999617`（n=520）；run1 无 init_bundle（探针晚启，与 README §2 一致） |
| 4 | 干净段与 GT 比力模型逐相位残差均值 ≤0.09 m/s² | README §3.3 表（run2 逐相位均值最大 \|0.089\|＝turn x） | `force_model.residual_excl_spikes.norm_mean`：run2 **0.0853**、run3 **0.0851** 均 ≤0.09（见 §5-O1） |
| 5 | 相位切换后 **3–79 ms 单帧 ~100 m/s²（10g）脉冲，Δv≈0.50 m/s（三跑全复现）** | README §4.1 全表；LIO_CAUSE §14 | `spikes.list` `phase_offset_s`：run1 0.044/0.003/0.005/0.003、run2 0.079/0.008/0.006/0.006、run3 0.030/0.004/0.004/0.006 ⇒ 3–79 ms 区间成立；`dv_imu_norm` run1 0.419–0.558、run2/run3 0.501–0.502；三跑各 4 次相位切换脉冲（run2/run3 另有生成落地 186 m/s²，矩阵未误计） |
| 6 | 偶发 100 Hz 振荡仅 run1（acc ±11 m/s²、ω_y ±0.087） | README §4.2；LIO_CAUSE §14（±11.25、±0.087） | README §3.4 相位统计相证：run1 back/post 14.93/14.81 而 run2/run3 9.85/9.88；run1 专属结论与 L1 已审上游一致 |
| 7 | 时序：转向脉冲 +3/+8/+4 ms → 局部 0.15 m +0.03～0.09 s → cov_ba/grav 首持续 **+0.83～0.87 s** | README §5 表 | `turn_local_015.after_turn_s`：run1 0.025/run2 0.088/run3 0.061 ⇒ 0.03–0.09 s；`first_internal_anomaly.cov_ba1`：26.36/26.552/26.351 vs turn_start 25.533/25.683/25.5 ⇒ +0.827/+0.869/+0.851 s ⇒ 0.83–0.87 s（run1 由 `ordering` 自产核出 +3 ms） |
| 8 | 活动发布端=Gazebo IMU 插件（`sim_adapter --no-imu`、无第二发布者） | README §2/§3.1；LIO_CAUSE §14 | 一致（`/livox/imu` 200 Hz、`gaussianNoise=0.01`、frame `rslidar`；`m2_gazebo.launch:46` `--no-imu`） |
| 9 | 提交号 `61645576`/`7925206`/`77e1464` | 绑定分别对应 T-47 订正、T-48 实测、L1 三轮 | `git log` 三元在位：`61645576f67c9dfdf7f2c5807fc4750a3c01edad`（引入 GYRO_FRAME_ADDENDUM.md+读数+脚本）、`79252062031f6bd12047f048738b81468c6e67c4`（引入 evidence_lio_stagea_imu/README.md 与 run1–3 原件）、`77e1464f2d2e61877ada7018ae45b202b312d72d`（L1 三轮报告头「被审提交 40 位」即此值，总评 **PASS**，「L1 三轮 PASS」属实） |
| 10 | 决策：加速度限幅斜坡 a_max≈1.0 m/s²、臂 B 三跑对照臂 A（run1–3 已备）、未执行、未动 LIO 参数/外参开关/判据、待主理人批准 | README §7；LIO_CAUSE §14 末条 | 逐项一致（`ω_max=1.0 rad/s²`、每臂 ≥3 跑、风险与新基线口径均在上下游原文；本提交未执行任何臂） |

另核 §9 首行「URDF+数据+正反控三证」：GYRO_FRAME §1 三证齐全（URDF `base_to_rslidar=rpy(0,+15°,0)`；
`conj(q_gt)⊗q_imu` 15.00°/14.98°；selftest 正反控 30.000°）；「T-47 候选①撤销」与 GYRO_FRAME §3、
LIO_CAUSE §12/§13 一致。

## 3. 口径与边界（PASS）

- **§6 Stage A 行**：diff 仅在退出句之后追加「；T-48 三跑补测（A④ 0.1535/0.1334/0.1377）定位相位速度阶跃脉冲
  与 G 契约成立，单变量臂 B（速度加速度限幅）待批——见 §9」。原状态
  「FAIL（安装接线 PASS；结论降级为“转向触发、机制未定”）」与原退出条件
  「退出：LIO 内部/时序语义需主理人新授权后另卡，修后 A④<1% **且** LIO 轨迹与 GT 一致可重复」逐字未动，
  未翻转本行判定、未新增 PASS。
- **§9 结尾**：两条 bullet 覆盖四项要求——①「本表不改变 §1 的 57/2/2=61」（§1 合计表 57/2/2=61 实证在位）；
  ②「Stage A 正式关闭条件不变：**A④<1% + LIO/GT 回环一致且连续三轮可重复 + M2 四工况复验通过**」
  （与 README §9 逐字一致）；③「**R5-01 仍未达正式出口**」；④「Stage A 下一项＝臂 B（待批），
  DUT 外参/估计开关属步③另授权」（与 README §6 候选④「须另行授权（步③）」一致）。
- **无因果断言**：脉冲行结论为「载体瞬时改速**候选**；**未见可重复传感器数据错误**」；时序行为读数级排序
  （「输入脉冲最早；协方差异常不早于输入」），未写因果；§6 追加句「定位…脉冲」与上游 LIO_CAUSE §14 标题
  「输入侧定位」同口径，属读数级认定。
- 三态纪律：T-47 记「投影伪差，候选①撤销」、T-48 A④ 记 FAIL，均未混入 PASS；「G 契约成立」限定于
  初始化归一项（与矩阵既有「陀螺契约成立」用法同例），未外溢为出口结论。

## 4. 门禁旁证（PASS）

- `timeout 300 python3 scripts/ops/lint_notes.py` → **断链: 39**（与基线同；本次 §9 无 Markdown 链接、无新增断链）。
- `timeout 300 python3 scripts/ops/compile_notes.py --check` → `[fail] 04 段数 548 ≠ 期望 537`
  （既有红，读数与期望一致，未因本提交变化）。

## 5. 非阻碍观察（留给后继文档微调，不改变 PASS）

- **O1**：「干净段与 GT 比力模型逐相位残差均值 ≤0.09」在上游 README §3.3/LIO_CAUSE §14 明确限定
  run2（逐相位表只列 run2），矩阵压缩时省略了「run2」。自产复核 run3 的 `residual_excl_spikes.norm_mean=0.0851`
  亦 ≤0.09，故压缩后语句仍成立、不构成错读；可选收紧为「run2 干净段」或补「run2/run3」。
- **O2**：机读件 `ordering.turn_spike_offset_ms` 对 run2/run3 为 0.0（相位边界帧即脉冲帧的字段口径），
  而 README §5/矩阵的 +8/+4 ms 取自 `spikes.phase_offset_s`（0.008/0.004）。上游 README §5 脚注已声明
  机读 `ordering.first_015m_*` 为锚点口径、局部口径见 `turn_local_015`；本提交引用值与 `phase_offset_s`
  一致，属上游机读件既有口径分野，非本提交引入；建议后继在机读件统一 spike 偏移字段口径。

## 6. 提交边界（PASS）

- `origin/main` = `5b84bc33dd57ec78aa87e98c37bdc0a012b0da71`（`git ls-remote origin main` 同值，未推进）；
  `git rev-list --count origin/main..HEAD` = **27**；`git branch -r --contains 01c1b099` 为空 ⇒ **未 push**。
- 未暂存 `M evidence_scan_obs/run8_diag/scan.log`（工作树第二列 `M`，未入 index）不在被审提交内；
  本复核全程未触碰。
- 被审提交仅矩阵一件：无脚本、无配置、无阈值、无 launch/判件改动（`git show --name-only` 复核）。

## 7. 命令摘要（全部只读；超时 300 s）

```
git show --name-status 01c1b099 / git show 01c1b099 > /tmp/l1_t49/show_full.diff
git diff 6cb89b7a..01c1b099 --stat / git rev-parse 01c1b099^
git hash-object <matrix> / git rev-parse 01c1b099:<matrix> / git rev-parse 6cb89b7a:<matrix>
git rev-parse 61645576 79252062 77e1464f 6cb89b7a / git log -1 --format='%H %ci %s' 01c1b099
git log --oneline -- evidence_lio_stagea_imu/ / <README+LIO_CAUSE>
git show --stat --oneline 61645576 79252062
git status --porcelain / git rev-parse origin/main / git ls-remote origin main / git rev-list --count origin/main..HEAD / git branch -r --contains 01c1b099
python3 inline（自产读数）：
  evidence_lio_stagea_imu/gyro_frame_readings.json（新旧/内部口径 6 值）
  run{1,2,3}/imu_readings.json（init_bundle g_over_norm、spikes 相位偏移与 dv、turn_local_015、ordering、force_model）
  run{1,2,3}/analysis/state_analysis.json（首内部异常字段在位）
grep：run{1,2,3}_console.out（fly_ratio 与 [FAIL] A④）、L1_独立复核报告.md 头部「被审提交 77e1464f…」与总评 PASS
timeout 300 python3 scripts/ops/lint_notes.py            # 断链: 39
timeout 300 python3 scripts/ops/compile_notes.py --check # [fail] 04 段数 548 ≠ 期望 537
```

—— 复核结束。总评 **PASS**：被审提交 `01c1b099eeb23a920e864e46983ccab330d09234` 为纯矩阵 doc 同步，
§9 抽查 10 项与上游证据及原始件逐项一致，出口口径与三态纪律保持，门禁读数与提交边界均符合卡片预期。