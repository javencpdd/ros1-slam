# T-20261208-38（卡 B）独立 L1 复核报告

- 被审提交：`a004b613077a80595679183c558723c82ef3fdf2`（2026-12-08 08:58:13 +08:00，HEAD）
- 复核方式：只读仓库＋只读容器（r5-builder）核对安装代际二进制；未改仓库、未跑仿真。
- 总评：**PASS**（未发现阻断项；仅 4 条非阻断文档/可复验性观察）。本报告不代签 done。

## 一、逐项检查表

| # | 检查项 | 结果 | 关键读数/证据 |
| --- | --- | --- | --- |
| 1 | 提交文件面 | 通过 | `git show --name-status a004b613` 仅：`laser_mapping.h`、`laser_mapping.cc`、`note/04_配置改动diff.md`、`LIO_CAUSE.md`、`evidence_lio_internal/**`（54 件 sha 清单）、`scripts/verify/lio_state_dump_analysis.py`、`lio_state_dump_diag.sh`。无 launch/yaml/阈值/判据改动；`evidence_gate_c16` 为工作区未跟踪目录，未入提交（提交内 0 命中） |
| 2 | 代码改动 | 通过 | numstat `.h` 8+/0−、`.cc` 43+/0−，合计 **51+/0−**；`debug/state_dump_en` 读参默认 `false`，成员初值 false；关闭时仅 `DumpStateDebug()` 首行 bool 早退，不打开文件；启用在 `LoadParams` 打开/截断，逐帧写 `seq/stamp/grav[3]/bg[3]/ba[3]/cov[23×23 行主序]` 并 flush；调用点在 IEKF 更新、`state_point_ = kf_.get_x()` 之后。`state_ikfom` DOF＝3+3+3+3+3+3+3+2（grav 为 S2）＝**23**，与 dump `dof=23`、cov 长度 529 一致 |
| 3 | note/04 第三例外 | 通过 | 授权卡 B/裁定 §3、默认关闭、范围（仅 .h/.cc、不改参数/阈值/launch/判据）齐全；sha 复算一致：`.h` 父 blob `249fa231…`→工作区 `008a47ba…`；`.cc` `25ef07e2…`→`f7fa5c25…`（与 note/04 逐字相同） |
| 4 | 构建证据 | 通过 | `generation.txt`＝`1c678d772ab7…`，与容器安装目录一致；`install_identity.txt` identity `edebd4c12e95…`；容器内 `libfaster_lio.so` sha256＝`175f45ca2f1e…` 与证据一致；`build.rc=0`；`build.log:3535` 有 `laser_mapping.cc.o` 编译行；二进制 `strings` 含 3 条 `[state-dump]` 字串（enabled/first frame cov=/open failed） |
| 5 | 三跑 Stage A | 通过 | console/rc/turn_contract 复算一致：run1 rc=0、SUMMARY pass=11/fail=0、A④ 0.0000、lio_loop 34.202、末端锚点15° 89.212；run2 rc=1、10/1、A④ 0.0882、24.727、127.629；run3 rc=1、10/1、A④ 0.3656、51.175、313.031。turn 起点 24.942/24.806/25.167；锚点15° 首达 0.15 m 27.166/25.552/25.985，均在 turn 后（+2.22/+0.75/+0.82 s） |
| 6 | dump 数据 | 通过 | state.jsonl 帧数 419/419/418，cov 均 529（23×23），窗口 2.562–44.456/2.547–44.443/2.641–44.641；15.977 s 邻近帧（15.952–15.965）全量 |z| 最大 2.687/1.969/2.953（<6，落在文档 1.8–3.0）；turn 阶跃排序三跑一致：cov_ba1（2526.5/3157.3/2465.7σ）>cov_ba0（1780.4/1898.9/1413.5σ）>cov_grav1/0（893.9–1021.5σ）>ba_norm/grav（82–111σ）；首批持续越界 earliest_anomaly 25.064/25.649/25.775，与文档一致 |
| 7 | 分析可复跑/launch 隔离 | 通过 | 用 run1 复跑 `lio_state_dump_analysis.py` 至 /tmp：frames/dof/dump_window/baseline/turn/earliest/first_anomaly/ranking/gt_first 全字段相等，zscores 最大差 0，state_series.csv 逐字节相同；`temp_diff.txt` 中 launch 仅新增 `debug/state_dump_en/path` 两行，生产 launch/yaml 无提交改动；smoke 仅 /tmp 副本改 SIM_PKG 与临时 launch 路径 |
| 8 | 交付边界 | 通过 | READING/LIO_CAUSE 明示 Stage A 三跑 1 PASS/2 FAIL（仍 2/3 FAIL）、run1 PASS 不归因 dump（跑间方差）、未调参、出口未变；fail 原件 console/rc/state 保留；`teardown_check.txt` 记录端口/进程清零；`git branch -r --contains a004b613` 为空、origin/main=4f123140，**未 push** |
| 9 | sha256sums 抽查 | 通过 | 抽 9/54（build.log、build.rc、generation、install_identity、READING、run1 analysis、run1/2/3 temp_diff）`sha256sum -c` 全 OK |

## 二、阻断项

无（B＝0）。

## 三、非阻断观察（建议后续文档订正，不影响本卡收口）

- **O1（口径限定词）**：`LIO_CAUSE.md` §11 “首达 0.15 m 均在 turn 后”未写“锚点15°”。turn_contract 同时存有未锚定口径 `first_exceed_015`：16.661/16.552/16.950 s（turn 前，`after_turn_start=false`）。项目自 T-20/T-33 起以锚点15°为准，READING 表格已标注；建议 LIO_CAUSE 行补“锚点15°”限定，避免误读。
- **O2（原件可复验性）**：READING §2 称“各 run console/rc/raw_logs 保留”，但提交证据与可访问容器内未见 raw_logs 路径/文件；console、rc、state.jsonl 等已保留。属表述与证据包不完全对应。
- **O3（生产文件现况）**：运行期生产 launch/yaml（`/opt/ros1-slam/sim_ws/...`）当前在主机与各容器均不可访问，无法现场复算其 sha；只能以 commit 零 launch/yaml 改动＋temp_diff（源文件 2026-12-04 mtime，仅 +2 行）间接证明未改。诊断脚本仅 cp 后改 /tmp 副本，未写生产路径。
- **O4（时序副作用）**：dump 每帧 flush 的时序扰动已在 READING §3 自述，run1 PASS 也未归因；属已披露限制，非缺陷。

## 四、结论

在“只读、可开关、不改算法/参数/阈值/launch/判据、只诊断不调参、只 commit 不 push”的授权边界内，a004b613 的代码、note/04 登记、构建代际、三跑读数、dump 结构与结论性排序均可复算且一致。建议 L1 通过；最终 done 由主理人/真人签署，本报告不代签。
## 复核绑定（归档补记，2026-12-08）

- 被审/实现提交：`a004b613`（完整 SHA 见下）
- 复核范围：laser_mapping.h/.cc 51 行新增、note/04 第三例外、代际 1c678d77、run1–3 dump/读数、分析脚本复跑、teardown
- 本补记不改变上文 PASS 结论，仅补全 SHA 供 Bridge 绑定。
a004b613077a80595679183c558723c82ef3fdf2
