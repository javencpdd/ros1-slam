# T-57（`T-20261209-01`）单参数 A/B `esti_plane_threshold` 0.10 vs 0.05 · L1 独立复核报告

- 复核人：Qoder 独立 session（未参与 T-57 施工；本报告为唯一新增/修改文件）
- 时间：2026-12-09
- 被审提交：`45244abe`（证据与工装；后续 `fd13070b` 仅补 code_ref）。完整哈希 `45244abeae43f33bd364862cb0f9eff6cc8bc61f`
- 复核对象：`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_turnwindow/t57_ab/`（README、`ab_summary.json`、A1–B3 六跑）、`R5-01_RESULT_MATRIX.md` §17、工装 `scripts/verify/lio_t57_plane_diag.sh`、`lio_t57_ab_summary.py`、`lio_t54_update_analysis.py`
- 方法：只读命令 + 独立 Python 复算（`/tmp/t57_recheck.py`，直接读 raw `gt/imu/cmd/update_probe.jsonl`，按分析器口径重算 onset 与首秒窗，不引用 `analysis/*.json` 的结果值，仅用于对账）。未改动代码、README、矩阵或其他证据，未 commit。

## 结论：FAIL

A/B 核心读数、单变量控制与“0.05 不是修复→转选项 2”的判定均成立，但 README 与矩阵存在两处数字/事实错误，且 `ab_summary.json` 的 A 组 A④ 布尔值系工装判定 bug，导致验收第 2、4 条不成立：

1. **`lio_loop` A 组逐跑值写错**：README §0 与矩阵 §17 写 `A 13.8/29.8/13.8 m`，实际为 `17.6/29.8/13.8 m`（A1=17.595；均值 20.4 正确）。
2. **“A④ 两组均 FAIL”与实测不符**：A1 控制台为 `[PASS] A④: 飞点 0.0000 <1%`（`SUMMARY marks pass=10 fail=1`），A2/A3 与 B1–B3 为 FAIL。`ab_summary.json` 将 A1 记为 `a4_fail=true`，根因是 `lio_t57_ab_summary.py:38` 以整段 console 同时含 “A④” 与 “FAIL” 判失败，被 A③/M2 的 FAIL 行污染。

## 一、验收项核对表（卡片 4 条）

| # | 验收标准 | 结论 | 证据 |
|---|---|---|---|
| 1 | 六跑 A/B 交替（A1 B1 A2 B2 A3 B3），每跑从启动日志核实实载 `esti_plane_threshold`；生产默认值不变 | **PASS** | `params.txt` 六跑依次 `global=0.1/0.05/0.1/0.05/0.1/0.05`、`private=<unset>`；`wall` 严格递增 1796747745→1796747889→1796748035→1796748185→1796748335→1796748480；六份 console 的日志目录 16:35:19/16:37:44/16:40:09/16:42:37/16:45:09/16:47:33 严格交替递增；六跑均 `MODE=install prefix=…/4f785aab…/install`；生产 `faster_lio_outdoor.yaml:10` 仍为 0.1，`45244abe` 无 launch/yaml/vendored 改动 |
| 2 | 逐跑首秒 Σgn_step/Σd_yaw、effect、残差、lio_loop/lio_gt_delta、A④；A 组均值/极差，B 对比；检查是否仅匹配数减少 | **FAIL** | 首秒四项与 effect/残差/回环数字全部复算一致（见第二节）；但 **逐跑 A④ 未入表**（§2 表无 A④ 列），且 §0 “A④ 两组均 FAIL”与 A1 实为 PASS 不符；`ab_summary.json` A1 `a4_fail=true` 错误 |
| 3 | 按结果判定：B 可重复改善且整段改善→按 Stage A 判据复验；否则转选项 2 | **PASS** | B 更负（Σd_yaw 均值 −3.36 vs −2.23，B 三跑全部越出 A 区间）、匹配更少（effect −59.8）、整段更差（lio_loop 均值 20.4→80.5）；README §0/§4 与矩阵 §17 均转“选项 2：平面筛选/`valid_corr` 淘汰观测”，未误写为改善 |
| 4 | 证据矩阵 §17 + 独立 L1 PASS；S3 挂账、M2 未启动 | **FAIL** | 矩阵 §17 存在（含上述第 1、2 处错误）；S3 挂账、M2 未启动在 README §5/矩阵 §17 均有声明且未见 M2 证据；但独立 L1 本次为 FAIL，本项不成立 |

## 二、独立复算（六跑）

复算口径：GT yaw（四元数→unwrap→`np.gradient`，阈值 0.05 rad/s，自 `turn_cmd−2 s` 起）得 onset；probe `pre_q/post_q` 经 `Ry(15°)` 对齐后 unwrap 求 `d_yaw`；首秒窗 `[onset, onset+1.0]`。onset 与 `update_analysis.json` 的 `gt_onset_005` 逐跑一致（26.659/25.872/27.524/27.384/27.624/25.955）。

| 跑 | 实载 thr | 首秒 n | Σd_yaw(°) | Σgn_step(°) | mean effect | mean res_abs | lio_loop(m) | lio_gt_delta(m) | fly_ratio | A④（实读） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A1 | 0.10 | 10 | −1.420 | −0.813 | 414.5 | 0.0419 | 17.595 | 16.728 | 0.0000 | **PASS**（`[PASS] A④: 飞点 0.0000 <1%`） |
| B1 | 0.05 | 10 | −3.208 | −1.587 | 323.2 | 0.0500 | 150.826 | 150.304 | 0.1385 | FAIL |
| A2 | 0.10 | 8 | −2.773 | −1.451 | 384.9 | 0.0542 | 29.833 | 29.259 | 0.0201 | FAIL |
| B2 | 0.05 | 10 | −3.796 | −1.494 | 360.9 | 0.0490 | 67.204 | 66.591 | 0.3911 | FAIL |
| A3 | 0.10 | 10 | −2.505 | −0.851 | 387.7 | 0.0508 | 13.761 | 12.936 | 0.0462 | FAIL |
| B3 | 0.05 | 10 | −3.073 | −2.379 | 323.7 | 0.0497 | 23.343 | 22.626 | 0.1291 | FAIL |

对账结果：以上与六份 `analysis/update_analysis.json` 的 `onset_plus1` 及 `ab_summary.json` 的数值**逐项一致**（A3 的 −2.505 为 3 位舍入，高精度复算 −2.504893）；唯一差异是 A1 `a4_fail` 应为 false。A③ 六跑均 FAIL（drift 0.521–0.867 >0.5，见各 console 第 41 行）。

分组统计（独立复算 = `ab_summary.stats`）：

| 指标 | A 均值 | A 极差(min–max) | B 均值 | B 极差(min–max) | 备注 |
|---|---:|---|---:|---|---|
| Σd_yaw(°) | −2.2327 | 1.353（−2.773…−1.420） | −3.359 | −3.796…−3.073 | B 三跑全部比 A 最负者更负 |
| Σgn_step(°) | −1.0383 | −1.451…−0.813 | −1.820 | −2.379…−1.494 | 同向恶化 |
| mean effect | 395.7 | 384.9–414.5 | 335.93 | 323.2–360.9 | 差 −59.77（≈−59.8） |
| mean res_abs | 0.0490 | 0.0419–0.0542 | 0.0496 | 0.0490–0.0500 | 几乎不变 |
| lio_loop(m) | 20.3963 | 13.761–29.833 | 80.4577 | 23.343–150.826 | 均值 3.94×；**B3 落在 A 区间内** |
| lio_gt_delta(m) | 19.641 | 12.936–29.259 | 79.8403 | 22.626–150.304 | 同向 |
| fly_ratio | 0.0221 | 0–0.0462 | 0.2196 | 0.1291–0.3911 | B 全部越出 A 区间 |
| rtf | 0.446 | 0.444–0.448 | 0.433 | 0.416–0.445 | B 略低 |

README/矩阵数字逐项核对：A Σd 均值 −2.23、极差 1.35 ✓；B 均值 −3.36、三跑全部越出 A 区间 ✓；Σgn −1.04/−1.82 ✓；effect 395.7/335.9、−59.8 ✓；残差 0.049→0.0496 ✓；lio_loop 均值 20.4/80.5、约 4× ✓，但 **A 逐跑“13.8/29.8/13.8” ✗（应为 17.6/29.8/13.8）**；lio_gt_delta 同向 ✓；飞点 0–4.6%/12.9–39.1% ✓；RTF 0.446→0.433 ✓；**“A④ 两组均 FAIL” ✗（A1=PASS）**；§3 相对幅度（Σd −51%、Σgn −75%、loop +294%，按两位均值口径）✓；`first_abnormal_dt` README 未引用，不构成错误。

## 三、工装与单变量控制核查

- `lio_t57_plane_diag.sh`：仅把 `m2_gazebo/m2_mapping/m2_smoke` 复制到 `/tmp` 后注入（限幅、`debug/state_dump_en`、`debug/update_probe_en`、`esti_plane_threshold`），生产源文件不动；console 记录的源 sha `857075f8…` 与仓库 `subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_mapping.launch` 实际 sha256 一致。✓
- 阈值覆盖路径成立：节点 `app/run_mapping_online.cc:23` 使用**全局** `ros::NodeHandle nh;`，`laser_mapping.cc:72` `nh.param<float>("esti_plane_threshold",…)` 读 `/esti_plane_threshold`；`/tmp` 副本在 `rosparam load` 之后注入根级 `<param>`，后者覆盖 yaml 的 0.1。✓
- 实载核验：`PLANE_OUT` 由后台循环 `rosparam get /esti_plane_threshold` 与 `/faster_lio_online/esti_plane_threshold` 写入；六跑分别记录 0.1/0.05 且 private 未设。属“启动期实时参数回读”，非节点内部回读，但对本节点（全局句柄、启动时一次性读取）等价；脚本对期望值无 assert，属可改进项（非阻塞）。✓
- 代际复用：六份 console 均 `MODE=install prefix=…/4f785aab597a2a5e…/install`。✓
- 交替顺序：见第一节证据（`params wall` 与日志目录时间双证）。✓
- 仓库清洁：`git show 45244abe --stat` 共 143 文件 = t57_ab 证据 140 + 矩阵 + 2 个 `scripts/verify` 脚本；无 `ws/`、launch、yaml、vendored 改动。✓
- note/04：仅第五例外（update probe 扩字段、默认关），本卡未新增例外；现工作树 vendored `.cc` sha256 `81ee2566…`（=第五例外改后）、`.h` `9d39b938…`（未变），与 `note/04` 登记一致。✓
- `run8_diag/scan.log`：工作树确有一处未提交修改，但 mtime 为 2026-12-08 12:07:07（早于六跑 16:35–16:49），非本卡所致，README §5 表述成立。✓

## 四、判定逻辑核对（对应复核要求 C）

- B 是**恶化**而非改善：Σd_yaw 三跑全部更负、effect 三跑全部更低、lio_loop 均值 3.94×；README/矩阵未将其误写为改善。✓
- 批准规则触发条件“B 可重复改善且整段改善”不成立，转选项 2（平面筛选/`valid_corr` 淘汰观测）与 README §4、矩阵 §17“下一步”一致。✓
- 本卡为**单参数 A/B**：只说明在该参数轴上收紧 0.05 变差，不能外推为“平面阈值机制无关”，也不能单独证否“平面拟合混入噪声点”假说；README §3 用“更像…型”措辞，方向性推断有单轴证据支撑，但机制归因应保持假说口径（见残余风险）。✓（附注）

## 五、边界与已知缺陷披露核对（对应复核要求 D/F）

| 项 | 结论 | 证据/说明 |
|---|---|---|
| 生产默认值/launch/yaml/vendored 未改 | ✓ | `git show --stat`；生产 yaml 0.1；vendored sha 同 note/04 |
| A④ 不作稳定门 | ✓（政策表述） | README §5、矩阵 §17；但“两组均 FAIL”事实错误（A1 PASS） |
| S3 挂账、M2 未启动 | ✓ | README §5、矩阵 §17；证据目录无 M2 产物 |
| A 组自身波动已披露 | ✓ | README §5“Σd 极差 1.35、lio_loop 13.8–29.8”；矩阵同 |
| B 全部越出 A 区间 + 两组都发散同时呈现 | ✓（有保留） | Σd_yaw/Σgn/effect/fly 确为全部越出；README §0 同时写“两组 lio_loop 均指向发散”。但 **B3 lio_loop=23.3 m 落在 A 区间（13.8–29.8）内**，均值 4× 由 B1/B2 拉动，建议明示（非阻塞） |
| A1 A④ 单跑 PASS 的披露 | ✗ | 被“两组均 FAIL”掩盖；同时 `ab_summary.json` A1 `a4_fail=true` |
| 六跑 raw jsonl 齐备 | ✓ | odom/gt/imu/update_probe/cmd 六类均在；meta counts 与实际行数一致；B3 probe 433 vs odom 432（末帧 probe 比 odom 多 1 条、odom 缺最后一帧，stamp 尾数另有浮点表示差；首秒窗在 ~26 s，不影响分析） |
| `roslogs/data_sha256.txt` | ✓ | 六跑各 3 条目，`sha256sum -c` 18/18 通过（含 A1、B2） |
| `code_ref` 绑定 | ✓ | 6 个 blob 全部与 `git rev-parse 45244abe:<path>` 一致（diag/summary/analyzer/probe/vendored_h/vendored_cc） |

## 六、FAIL 订正清单

1. `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_turnwindow/t57_ab/README.md:14`
   - 现：“`lio_loop` A **13.8/29.8/13.8 m**（均值 20.4）”
   - 改：“`lio_loop` A **17.6/29.8/13.8 m**（均值 20.4）”（依 A1/A2/A3 = 17.595/29.833/13.761；均值不变）
2. `…/t57_ab/README.md:15`
   - 现：“A④ 两组均 FAIL（A④ 不作稳定门）；…”
   - 改：“A④（飞点<1%）：A1 **PASS** 0.0000、A2 FAIL 0.0201、A3 FAIL 0.0462；B1–B3 均 FAIL 0.1385/0.3911/0.1291（A④ 不作稳定门）；…”；并在 §2 表补一列逐跑 A④（满足验收第 2 条“逐跑 A④”）
3. `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md:284`（§17“整段”行）
   - “`lio_loop` A 13.8/29.8/13.8 m” → “`lio_loop` A 17.6/29.8/13.8 m”
   - “两组 A④ 均 FAIL（不作稳定门）” → “A④ A1 PASS（0.0000）、A2/A3 FAIL（0.0201/0.0462）、B1–B3 均 FAIL（0.1385/0.3911/0.1291）（不作稳定门）”
4. `scripts/verify/lio_t57_ab_summary.py:38`
   - 现：`'a4_fail': ('A④' in con and 'FAIL' in con),`
   - 改：按行精确匹配，如 `'a4_fail': bool(re.search(r'\[FAIL\]\s*A④', con)),`；修正后重生成 `ab_summary.json`（A1 `a4_fail` 应变 false），并复核 README/矩阵引用。

非阻塞建议（不单独构成 FAIL）：

- 在 README §0/§3 注明 B3 `lio_loop` 23.3 m 仍落在 A 组区间内，均值差由 B1/B2 拉动；结论“B 明显更差”不变。
- `lio_t57_plane_diag.sh` 的实载回读可对 `PLANE_THR` 加断言（不一致即失败），把“启动日志核实”从人工核对升级为自动门。
- README §3 机制归因（“不是噪声点混入平面拟合型”）保留为单轴假说措辞，最终回答交由选项 2 的淘汰观测统计。

## 七、残余风险（订正完成后仍需注意）

- 每组仅 3 跑，A 组自身波动大（Σd 极差 1.353、lio_loop 13.761–29.833 m）；B 的差异虽全部越出 A 区间，但样本量仍小。
- 单参数 A/B 只覆盖 `esti_plane_threshold` 一个轴，不能外推为“平面阈值机制无关”，也不能替代选项 2 对 `valid_corr`/平面拟合淘汰点的观测。
- A④ 不作稳定门（且 A1 单跑 PASS 不代表 LIO 稳定：A1 `lio_loop` 仍 17.6 m、A③ FAIL）。
- 两组整段均发散：B3 与 A 组区间重叠，均值差对离群跑敏感。

## 附：复核用只读命令摘录

- `git show 45244abe --stat`、`git diff --name-only 45244abe^ 45244abe | grep -v t57_ab/`（仅矩阵+2 脚本）
- `git rev-parse 45244abe:<path>`（6 个 code_ref blob 全 OK）
- `sha256sum -c t57_ab/{A1,B1,A2,B2,A3,B3}/roslogs/data_sha256.txt`（18/18 OK）
- `sha256sum` 生产 `faster_lio_outdoor.yaml`/vendored `.cc/.h`；`grep` 生产 0.1 无 0.05 残留
- `python3 /tmp/t57_recheck.py`（独立复算六跑；见第二节）

报告文件：`/home/jack/ysc-code/ros1-slam/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_lio_turnwindow/t57_ab/L1_独立复核报告.md`