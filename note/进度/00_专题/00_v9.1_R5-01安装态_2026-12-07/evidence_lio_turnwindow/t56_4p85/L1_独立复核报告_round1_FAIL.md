# T-20261208-56 独立 L1 复核报告

- 被审：`c24ac2ce2a8f4f2a4a45cc789d6f052d3cc34f9a`（父 `c6620317edf126ae3247d233c8c6179110121648`）；T-56 自身范围 `a065b457..c24ac2ce`（卡基线 `a065b457`）；宽口径 `0fdc3fb1..c24ac2ce` 另含 `a065b457`（T-55 verify 提交，只新增 `t55_snap/L1_独立复核报告.md`，不属 T-56）
- 锚点：README `590a7986…`、矩阵 §16 `f30a0d2d…`、note/04 第五例外 `3de3dae2…`、analyzer `c17bf7fc…`、vendored `.cc` `4d8594af…`／`.h` `e6753d40…`、update_probe `08fb1f8a…`、update_turn.csv `99dc298e…`、update_analysis.json `1349a06e…`、code_ref `13baaeb8…`；代际 build_key `4f785aab…`、identity `19150a6f…`、lib `a69c5ea8…`、setup.bash `42e35f97…`
- 约束：未重跑仿真、未重建代际、未改代码/证据/生产文件、未 git add/commit/push；临时件 `/tmp/l1_t56/`（自产复算脚本、重生成件）；本报告为本轮唯一仓内写入（新建）

## 1. 结论 — FAIL（文档层订正；数据/代际/复现层通过）

核心数值、GN 数学、代际实物与逐字节复现全部通过；但 README §0 第 16 行「预转段（25.95–26.24）：d_yaw 与 gn_step 均在 ±0.08° 内；负偏航从实际转动开始才出现」与提交自身数据不符（该窗内 d_yaw 单帧 **−0.182°**、gn_step −0.080°，且 −0.03°/−0.18° 的负修正出现在实际转动之前）。按项目 L1 纪律（数值不符判 FAIL），本轮判 **FAIL（文档层订正）**；核心判定方向不被推翻，订正后可二轮。本轮不可作为 T-20261208-56 的 L1 收口。

## 2. 核验

### 2.1 改动面与默认关 — PASS

- T-56 提交面（`a065b457..c24ac2ce`）34 件，仅：`laser_mapping.cc`（+29/−6）、`note/04`（+2）、矩阵 §16（+13）、`t56_4p85/README.md` 与 `run1/` 23 件、`evidence_update_probe/{build_t56.log,build_t56.rc,t56_generation/}`（6 件）、analyzer（+11/−1）；`c24ac2ce` 仅 `run1/roslogs/code_ref.txt`（+5）。无 `.h`、无预测/匹配/更新算法、无阈值、无 launch、无生产文件、无 `run8_diag`。
- 宽口径中的 `t55_snap/L1_独立复核报告.md` 由 `a065b457`（T-55 L1 PASS 报告）新增，非 T-56 改动；T-56 自身无越界件。
- 默认关：`laser_mapping.cc:111` 参数默认 false、`laser_mapping.h:182` 成员默认 false；`state_pre` 仅在 `update_probe_en_` 真时拷贝（348–351）；`DumpUpdateProbe` 入口早退（749–751），GN 块（778–798）只在该函数内、位于早退之后 ⇒ 默认开不出文件、不算 GN；`shipped yaml/launch` 全仓无 `update_probe_en`（仅 `lio_t54_update_diag.sh`／`lio_t55_snapshot_diag.sh` 向 `/tmp` 副本注入）。
- 工作区仅既存 `evidence_scan_obs/run8_diag/scan.log` 未暂存（mtime 2026-12-08 12:07，早于本跑 16:18 UTC／00:18 CST；不在两提交内）。

### 2.2 note/04 第五例外与代际实物 — PASS

- `.cc` 改前 sha256 `22fb6d72…`＝`git show 0fdc3fb1:…laser_mapping.cc`；改后 `81ee2566…`＝`git show c24ac2ce:…`（blob `4d8594af`）；`.h` 两侧均 `9d39b938…`（blob `e6753d40`），与 note/04 L7、README 首行一致。
- 代际实物（本机 `workspaces/navigation/x86_sim/x86_64/4f785aab…/`）：`identity.json` sha256＝`identity_sha256`＝`19150a6f…`，与 evidence 件逐字节相同；`install.ready.json` 与 evidence 件逐字节相同（sha256 `2498834c…`）；`install/setup.bash`＝`42e35f97…`（＝`generation_identity.txt` 第二列）；`install/lib/libfaster_lio.so` 与 `devel/lib/libfaster_lio.so` 同为 **`a69c5ea8…`**，与 note/04、`libfaster_lio.sha256` 一致；代际 `src/faster_lio/src/laser_mapping.cc` sha256＝`81ee2566…`、`.h`＝`9d39b938…`。
- 运行时绑定：`console.out:11-15` `MODE=install prefix=…4f785aab…/install`；`mappingA.log:2` `[update-probe] enabled`；参数 dump `update_probe_en=True`。构建 rc=0（`build_t56.rc`），build log `3165-3170` `laser_mapping.cc.o` 编译与 `libfaster_lio.so` 链接成功。

### 2.3 构建、启动与默认配置 — PASS

- `build_t56.rc`＝`rc=0`；`build_t56.log` 5547 行内 `faster_lio` 目标编译/链接完成（3165–3170）；`install.ready` 身份与代际一致；探针启动行在 `run1/roslogs/mappingA.log:2`，参数 dump（1369–1391）含 `update_probe_en=True`、`extrinsic_R=I`、`extrinsic_T=0`、`esti_plane_threshold=0.1`、`filter_size_map=0.3`、`max_iteration=3`。
- 复现值：`SMOKE_LIO lio_loop=53.115 gt_loop=0.580 lio_gt_delta=52.534`；A③ 0.580 FAIL、A④ 0.0886 FAIL、`SUMMARY marks pass=9 fail=2`（console 38/41/44/70）；probe 441 条（与 odom 441 一致）；`data_sha256.txt` 三件 `sha256sum -c` 全过。

### 2.4 GN 数学与数值（自产复算） — 数值层 PASS

方法：`/tmp/l1_t56/` 自写脚本，不引用提交中间件；由 `update_probe.jsonl` 的 `pre_q/post_q` 按 `SO3ToEuler`／`Ry(15°)` 对齐口径独立重算 `d_yaw`，由 `gn_h_yaw/gn_g_yaw` 独立重算 `gn_step_deg`；窗口与 onset（GT yaw rate>0.05 连续 2 帧＝26.331）自产。

- 公式/字段一致性：全部 441 条 `gn_step_deg ＝ −gn_g_yaw/gn_h_yaw×57.29577951308232`（最大偏差 7.9×10⁻¹⁰，JSON 10 位精度）；`gn_n＝effect` 441/441；`gn_h_yaw>0` 441/441。
- 数学：`v=(−0.258819,0,0.965926)`＝map z 在 camera_init 的表示（`Ry(15°)^T z`），`a_body=R_pre^T v`、`j=(p×R_pre^T n)·a_body`、`H=Σj²`、`g=Σr·j`、`step=−g/H`，与代码 778–798 一致；运行外参为单位（meta.json），`corr_pts_` 的 body 点与真实 Jacobian 的 `point_this` 一致，符号与 `d_yaw` 实测正相关印证。
- JSONL yaw 已为度：存字段与按 `SO3ToEuler` 原式（×57.3）重算的最大差 5.4×10⁻⁸；首帧 `pre_yaw_deg=−0.022666`（对齐口径 −0.02347），GT 同时刻 0.0。
- 窗口复算（提交值 vs 自产）：转窗 24 帧 corr **0.941／0.9411**、同号 **23/24**、Σd_yaw **−4.846／−4.8464**、Σgn_step **−2.799／−2.7992**（58%／57.76%）；首秒（onset..+1，10 帧）Σd_yaw **−2.325／−2.3252**、Σgn_step **−1.688／−1.6877**（73%／72.58%）、effect **394／394.4**、残差 **0.047／0.0467**；+1..+3（20 帧）Σd_yaw **−4.283／−4.2828**、Σgn_step **−1.464／−1.4643**（34%／34.19%）；首个 post 异常帧 **26.3417**（onset+0.0107 s、d −0.2531、gn −0.2286、effect 390、残差 0.0306），与 README §0 及三处表格逐值一致；§3 表 7 行（26.3417/26.4435/26.6492/26.8487/27.0475/27.4375/28.0356）的 d/gn/h/g/effect/res 全部命中；矩阵 §16 的 corr/同号/Σ/首秒/effect/残差/首异常逐值一致。
- 逐字节复现：以提交内 analyzer 对 `run1` 重生成 `update_analysis.json`（sha256 `2e2000fa…`）与 `update_turn.csv`（`c5c3dec2…`），与提交件逐字节一致（含 run 绝对路径）。
- **与提交表述不符的一处**：预转段（25.95–26.24）实际 `d_yaw`＝26.052 **−0.0331**、26.137 **−0.1817**、26.239 **−0.0495**；`gn_step`＝−0.0083／**−0.0798**／−0.0076（原始 JSONL d_yaw_deg 同量：−0.0320／−0.1755／−0.0478）。故 README §0 L16「d_yaw 与 gn_step 均在 ±0.08° 内；负偏航从实际转动开始才出现」不成立（d_yaw 越界 2.3 倍，且转动前已有负修正）。

### 2.5 结论边界 — PASS

- README §0/§4 把「对应几何本身带负航向、滤波跟随」表述为**匹配层机制判定**（承接 T-54「更新侧起点」）；§1 明示 GN 为「纯对应几何」解、未含鲁棒权重与先验、仅解释 58–73% 修正量，§5 再明示用于机制判定而非定量修复目标——无「GN 解释全部」的过度推断。
- 具体几何机制（法向/`esti_plane_threshold`、地图分辨率/`filter_size_map`、`valid_corr` 门控）列为**待定位候选**；参数 A/B 明示「属 LIO 调参/行为变更，按规则须先裁定」、仅 /tmp 诊断配置、本卡未实施（diff 无配置/阈值改动，运行参数为默认 0.1/0.3）。
- 复验口径清楚：Σd_yaw/Σgn_step 回落 |≤0.5°|、pre/post 贴 GT、4.85 m 三轮 A④<1%、LIO/GT 一致、2.4 m 仅诊断。

### 2.6 边界 — PASS

- 纯仿真、单跑（meta duration 119.9 s、单 run1）；A④ 仅 smoke、不作稳定门；S3 0.180 m 挂账；M2 未启动；观察只读且默认关、生产行为不变（默认 yaml/launch 无新增参数）；`run8_diag/scan.log` 未入提交。

## 3. 必须订正清单

1. **README §0 第 16 行（预转段表述）**：`预转段（25.95–26.24）：d_yaw 与 gn_step 均在 ±0.08° 内；负偏航从实际转动开始才出现。` → 应改为与数据一致的表述，例如：「预转段（25.95–26.24）gn_step 在 ±0.08° 内（−0.008/−0.080/−0.008），d_yaw 同段为 −0.033/−0.182/−0.050；转动前已有小幅负修正（最大 −0.18°，26.137），转窗内负值显著放大（−0.23..−0.55°/扫描）。」其余数值不动。

## 4. 非阻断观察（不影响数据/代际层通过，建议下一卡处理）

1. JSONL 的 yaw 仍是 camera_init 系欧拉角，未作 `Ry(15°)` 对齐：转窗后段与 analysis 对齐 yaw 差达 2.18°（28.237，pre）；逐帧 d_yaw 差 ≤0.061°。README §1「T-54 C6 缺陷一并修复」的括注只覆盖双乘 180/π，建议明确「对齐口径仍以 analysis 为准」，避免读者把 JSONL yaw 当对齐值。
2. GN 重组用 `pre.rot` 求轴/法向，但 `corr_pts_/residuals_` 来自最后一次 `ObsModel` 迭代（末次迭代状态）；严格说是「近 GN 步」。本跑单帧更新 <0.6°，影响可忽略；README §1 的近似登记可补一句。
3. 原始 JSONL d_yaw 与 analysis 对齐 d_yaw 的窗口和不同（首秒 −2.250 vs −2.325；转窗 −4.719 vs −4.846）；README/矩阵引用的是 analysis 口径，建议在 §0 或表头注明「d_yaw 取 analysis 对齐复算」。
4. `build_t56.log` 止于 `make install -j1` 启动行，未含安装输出；install 库存在且哈希 `a69c5ea8…` 已核，属日志截取，非阻断。
5. README §4「两项均属 LIO 调参/行为变更」中的「两项」指 `esti_plane_threshold`／`filter_size_map` 两参数，而候选几何机制有三条（含 `valid_corr` 门控）；建议写成「两参数」，避免歧义。

## 5. 结论

**FAIL（文档层订正）；必须订正 1 条。** 数据/代际/复现层（改动面、note/04 sha、代际 identity/lib、构建、GN 数学与全部窗口数值、逐字节复现）均通过，核心判定「负航向来自对应几何、滤波跟随」不被推翻；按 §3 订正 README §0 L16（不动其它锚点/证据）后可二轮窄口径复核。本轮**不可**作为 T-20261208-56 的 L1 收口。