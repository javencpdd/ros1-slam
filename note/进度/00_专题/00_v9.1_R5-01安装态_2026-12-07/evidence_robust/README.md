# T-65 高残差 Huber 加权（默认关闭）单机制 A/B · 证据

- 卡：`T-20261209-11`；基线提交 `52047902`；代次 1（qoder）。
- 目的：按 T-64 几何桶“高残差桶主负”结论，验证对 IEKF H/g 行按 |r| Huber 加权能否可重复降低转后首秒负航向，且整段不恶化。
- 边界：纯仿真；GT 仅评估；未改 launch/world/判据/阈值/生产语义；诊断代际；只 commit 不 push；S3 挂账、M2 未启动。

## 1. 源码改动（默认关）

- `debug/robust_residual_en=false`、`debug/robust_residual_delta=0.05`（根级参数）。
- 有效对应残差 |r|≤δ 权重 1；|r|>δ 时 H 行与测量按 `sqrt(δ/|r|)` 缩放（等效权重 δ/|r|）；仅当 en=true 生效。
- `gp` JSON 增 `robust`/`robust_delta`/`rw_n`（rw_n=本帧 |r|>δ 的加权点数）。
- 源码 sha256（与 note/04 第九例外一致）：
  - `navigation/vendored/10_slam/faster_lio/include/laser_mapping.h` `1ba6f6cf…`
  - `navigation/vendored/10_slam/faster_lio/src/laser_mapping.cc` `070d4472…`
- 诊断代际：build_key `190597a5d2c9bef688a170490d96a1625b147a21da47413516c0e3689a454daa`、identity `1d8c3e3a9101981f36e255bb3273d205cf93a8089f9085fe19e1731b49a502cf`、`libfaster_lio.so` `0871af3d…`；构建 rc=0（`build_t65.log/rc`）。`strings` 实载两参数。

## 2. 运行与单变量核验

- 同代际/场景（m1_world）/起点（0,0）/限幅（lin=ang=1.0）；turn180 wz=+0.6；A/B 交替六跑（A1,B1,A2,B2,A3,B3），间隔端口退净。
- /tmp launch 复制件仅注入诊断探针与根级 robust 参数；A/B 唯一变量为 `debug/robust_residual_en`。
- 实载核验：`robust_param.txt` A=false / B=true，delta=0.05；探针 `gp.robust` A=0（`rw_n` 0）/ B=1（B1 全程 rw_n=17159，首秒 670–743/跑）——加权确实生效，A 臂零加权。
- 六跑 smoke `rc=1`：A③/A④ 基线 FAIL + 退净/进程面僵尸 FAIL（端口零新增，不影响判据）；`lio_loop` 见下表。
- 过程失败不归档：首轮路径错（SIM_PKG 旧路径）、次轮双实例并发（TaskStop 残留 wrapper 与本轮互踩），均无有效数据，处置见卡内笔记。

## 3. 结果（`summary.json`）

| 跑 | robust | 首秒 under° | Σgn° | effect | 残差均值 | rw_n(首秒) | lio_loop m | fly % | A③漂移 m | A④ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | 0 | 2.866 | −1.800 | 392.3 | 0.0487 | 0 | 114.77 | 10.95 | 0.580 | FAIL |
| B1 | 1 | 2.113 | −1.700 | 414.8 | 0.0345 | 670 | 25.97 | 2.76 | 0.758 | FAIL |
| A2 | 0 | 2.719 | −1.353 | 401.5 | 0.0454 | 0 | 216.39 | 16.67 | 0.687 | FAIL |
| B2 | 1 | 2.376 | −2.013 | 410.2 | 0.0396 | 743 | 35.18 | 10.35 | 0.657 | FAIL |
| A3 | 0 | 2.379 | −1.374 | 397.9 | 0.0550 | 0 | 98.56 | 12.72 | 0.600 | FAIL |
| B3 | 1 | 1.900 | −1.176 | 419.7 | 0.0372 | 668 | 13.83 | 0.00 | 0.803 | PASS |

统计（A vs B 均值）：under **2.655 → 2.130**（−19.8%）；**B 区间 1.900–2.376 整体低于 A 区间 2.379–2.866（B max < A min）**；残差 **0.0497 → 0.0371**（−25.3%）；Σgn −1.509 → −1.630；effect 397.2 → 414.9；lio_loop **143.24 → 24.99**；fly 13.45% → 4.37%；A③ 漂移 **2/3 对变差（+0.178/+0.203）、1 对反降 0.030，均值 0.622→0.739（+0.117 m）**（逐对 0.580/0.687/0.600 → 0.758/0.657/0.803）；A④ A 3/3 FAIL，B 1/3 PASS（B3 0.0%）。

首异常（onset 后首个 post 持续异常）：A +0.098/+0.161/+0.327 s（post_err −0.61/−0.76/−1.35°），B +0.191/+0.146/+0.204 s（−0.83/−0.62/−0.84°）——无系统性推迟。

## 4. 判定

- **可重复性成立**：Huber 使首秒负航向三跑一致性下降，且整段低于对照区间；加权点数与残差同步变化，机制链路可信。
- **但不是出口修复**：A③ 漂移 2/3 对变差（+0.178/+0.203）、1 对反降 0.030，均值 0.622→0.739（+0.117 m）；A④ 仍 2/3 FAIL（B2 10.35%），首秒 under 仍约 2.1°（未达与 GT 一致）。“整段不恶化”不满足 ⇒ **不晋级，保持默认关**。
- 机制含义：高残差对应（T-64 的 res>0.1 桶）贡献约 20% 的负航向，是真实但非主导的分量；剩余主项仍指向高入射角/近距对应与地图几何（T-64 inc>0.8、range<2 桶），下一步候选为入射角/法向门控或几何源修正——属第三方算法行为变更，提交证据后由主理人裁定。
- S3 直行 0.180 m 继续挂账；M2 四工况未启动（Stage A 未过）。

## 5. 工件

- 工装：`scripts/verify/lio_t65_robust_{diag,run,ab}.sh`、`lio_t65_robust_summary.py`；分析沿用 `lio_t54_update_analysis.py`。
- 证据：本目录 `build_t65.*`、`identity.json`、`install.ready.json`、`libfaster_lio.sha256`、`generation_identity.txt`；`{A1,B1,A2,B2,A3,B3}/`（console、probe、jsonl、analysis、cloud、roslogs、robust_param、run.rc）；`summary.json`；`code_ref.txt`、L1 报告。
- 再现：`GEN=<build_key> bash scripts/verify/lio_t65_robust_ab.sh`（容器内 `/opt/ros1-slam`），再逐跑 `lio_t54_update_analysis.py --run <run> --out <run>/analysis`，最后 `lio_t65_robust_summary.py --base <证据根> --out summary.json`。