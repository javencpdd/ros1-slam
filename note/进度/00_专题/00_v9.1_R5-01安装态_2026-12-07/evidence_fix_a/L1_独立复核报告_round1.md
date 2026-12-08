# T-20261209-05（T-59）修复 A：`valid_corr` 拒绝清选择位（默认关闭，单机制 A/B 诊断）· L1 独立复核报告

- 复核人：Qoder 独立 session（独立 L1 复核人，未参与 T-59 施工、未认领施工权；本报告为本轮唯一仓内新增文件）
- 时间：2026-12-09
- 被审提交：**`fac42b23`**（完整哈希 `fac42b236768023594c8ca9d3823d7383e21b2f8`，父 `fafbba54f7b7451db0ea0f1df95ad1ef6b86f60c`）；其后续 **`9d26029d`**（完整哈希 `9d26029dc22226489df9a1c0f69e0654bbcafb29`）仅新增 7 份 `code_ref.txt`（绑定 fac42b23，8 行/份，无其他改动）
- 复核对象：卡片 `.ai/tasks/T-20261209-05.md`；`evidence_fix_a/`（`README.md`、`A1..B3/`、`attempt1_bool_typing/`、`ab_summary.json`、`ab_driver.out/rc`、`build_t59.log/rc`、`identity.json`、`install.ready.json`、`generation_identity.txt`、`libfaster_lio.sha256`、`code_ref.txt`）；`note/04_配置改动diff.md` 第七例外；`R5-01_RESULT_MATRIX.md` §19；工装 `scripts/verify/lio_t59_fix_{diag,run,ab}.sh`、`lio_t59_fix_summary.py`、`lio_t54_update_analysis.py`（含 `lio_est_gt_align.py`）；vendored diff `fac42b23^..fac42b23`
- 方法：只读 `git`／`python3`／容器 `ros1-slam-sim` 内只读 `sha256sum`、`strings`、文件核验；不重跑仿真、不重建代际、不改任何代码/README/矩阵/note04/证据，未 `git add/commit/push`。临时件仅 `/tmp/l1_t59_*`（复算脚本 heredoc，不落仓）
- 口径：`d_yaw` 按四元数 `Ry(15°)` 对齐复算（与仓内分析器同口径，不用 JSONL `d_yaw_deg` 字段）；首秒窗 `[onset, onset+1.0]`（`stale/cleared` 用 `[onset, onset+1.0)`，与分析器/汇总器各自实现一致）；`Σgn` 为逐扫描 `−gn_g_yaw/gn_h_yaw×57.3` 的窗内求和

## 结论：PASS

修复 A 确为**默认关闭、单机制开关**：vendored 仅 `.h` +3、`.cc` +14/−1，全部新增行为受 `valid_corr_clear_en_`（默认 false）控制，无阈值/预测/更新/launch/yaml 改动；`note/04` 第七例外前后 sha 与父提交/工作树逐一相等。新代际 `build_key a8a8e75b / identity ac5f6cf0 / lib fc5b5112` 构建 `rc=0`，`install` 与 `devel` 库同 sha（容器内实查）、库内 `strings` 含本例外新符号；A/B 交替六跑 A=关/B=开实载逐跑一致，代际/场景/4.85 m/限幅一致。六跑首秒 `Σd/Σgn/effect/res/stale/cleared/lio_loop/fly` 全部独立复算一致（A 均值 −1.827、B −2.597、effect −66.6、res +37.8%、loop 44.99→60.60、fly 6.9%→11.4%），B 三跑均比其配对 A 更负（3/3）、effect 三跑全低、loop/fly 三对逐跑全差；机制生效（`gp.fix_a=1`、`cleared 515–569`）但非修复，默认关保留、不启动 fix-on Stage A，判定分支正确。attempt1 无效原因（`value="1"` 被定型 int、`param<bool>` 回退 false）有直接证据、保留方式充分、未被当作 A/B 结论。边界（生产 launch/world/yaml、S3 挂账、M2 未启动、只 commit 不 push、`run8_diag/scan.log` 未入提交、docs/lint 基线不变）成立。**可作为 T-20261209-05 的 L1 收口，绑定 `fac42b236768023594c8ca9d3823d7383e21b2f8`。** 余项均为非阻断（见 §五、§六），其中 C1 为证据文字过度表述，须顺带订正（不影响分支判定）。

## 一、5 条验收逐项 + attempt1 披露

| # | 卡片验收 | 结论 | 独立证据 |
|---|---|---|---|
| 1 | 仅新增默认关闭开关 `debug/valid_corr_clear_en`；不改阈值/预测/更新/其他匹配语义；`note/04` 第七例外（前后 sha、默认关） | **PASS** | `git show --numstat fac42b23`：`.h` 3/0、`.cc` 14/1（全提交非证据件另有 note04 1/0、矩阵 15/0、scripts 22+88+26+105）；新增仅 `.h:192-193`（`bool valid_corr_clear_en_=false`、`std::vector<uint8_t> cleared_flag_`）、`.cc:113` 参数读取、`.cc:341-342` 启用时清零 `cleared_flag_`、`.cc:650-652` `valid_corr` 失败清选择位、`.cc:707-710` probe 计 `n_cleared` 并 `continue`、`.cc:746-747` `gp` 增 `fix_a/cleared`，**全部受 `valid_corr_clear_en_`（默认 false）或其观测门控制**；关闭时 `corr_pts_`/`residuals_`/匹配/预测/更新路径逐行不变（A 组 `gp.fix_a=0,cleared=0`，`stale` 语义与 T-58 同）。无 `.launch/.yaml/.world` 改动。`note/04` 第七例外 `.h 56521e8b…→0a60ede6…`、`.cc e665e8de…→340a492f…` 与实物逐一相等（父提交 blob=`56521e8b…`/`e665e8de…`，被审提交 blob=工作树=`0a60ede6…`/`340a492f…`，均 `sha256sum` 实测） |
| 2 | 新代际构建 `rc=0`；A/B 交替各三跑（A=关 B=开），启动日志核验实载；代际/场景/4.85 m/限幅一致 | **PASS** | `build_t59.rc=0`；`build_t59.log:3165-3169` 编译 `laser_mapping.cc.o` 并链接 `devel/lib/libfaster_lio.so`；`identity.json` 自身 sha256=`ac5f6cf0…`（=`generation_identity.txt` identity=`install.ready.identity_sha256`），`build_key` 由 `generation` 字典复算=`a8a8e75b…`，`profiles_sha256=25d1ca44…`=`tooling/build/profiles.json` 实测，`builder_sha256=9bf36c3d…`=`scripts/build/target_workspace.py` 实测，`package_sources_sha256=66e3f247…` 用仓内 `source_fingerprint` 对本树（含被审 `.h/.cc`）复算一致；`install.ready` 另两 sha（`setup 42e35f97…`、`python_inventory f222650e…`）与代际目录实物相等；`install/devel` 两库同 sha `fc5b5112…` 且 `install/staged_libs.sha256` 记录同值，库内 `strings` 含 `debug/valid_corr_clear_en`、`,"fix_a":`、`,"cleared":`、`valid_corr_clear_en_`、`cleared_flag_`、`n_cleared`。六跑顺序 A1 B1 A2 B2 A3 B3（`ab_driver.out` 19:32:21→19:44:08，全部 `MODE=install prefix=…a8a8e75b…/install`）；`params.txt` 六跑 `plane_global=0.1`、`fix_global`=false/true/…（`fix_param.txt` 0/1 交替）；`mappingA.log` 启动参数面 `/debug/valid_corr_clear_en: False/True`，probe 逐跑 `gp.fix_a` 恒 0/1（A1 432、B1 434、A2 440、B2 443、A3 442、B3 429 行）。`/tmp` mapping 副本按 `lio_t59_fix_diag.sh` 注入法逐跑重建，sha 与六份 console 全同（A1 `d9ad2112…`、B1 `e221e5a1…`、A2 `7f50444a…`、B2 `e5072d9b…`、A3 `29379d3c…`、B3 `4d9ee3b2…`），gazebo 副本 `3d7e53cc…`（限幅 1.0/1.0）与 smoke `f34b8f46…`（`fwd_out` 判据 4.85 m）六跑全同 |
| 3 | 逐跑首秒 `Σd_yaw/Σgn`、effect、残差、`stale/cleared`、`lio_loop`、A④；判定是否超 A 波动、是否仅匹配减少 | **PASS（数字全对；C1/C2 两处文字订正，非阻断）** | §二复算表：六跑全部与 `analysis/update_analysis.json`、`ab_summary.json`、console 逐一相等；B 三跑 `Σd` 均比其配对 A 更负（B1 −2.340<A1 −2.019；B2 −2.015<A2 −1.357；B3 −3.435<A3 −2.105），B 均值 −2.597 低于 A 区间下限 −2.105，effect 三跑全低（B max 340.8<A min 394.1），loop/fly 三对逐跑全差；但 **B2 −2.015 落在 A 区间 [−2.105,−1.357] 内**（比 A3 少负 0.090、比 A1 少负 0.004），README §0“B 三跑均比 A 最负者更负”、§4“三跑全部低于 A 区间”为过度表述且与 `ab_summary.decision.b_outside_a_range=false` 自相矛盾（订正见 §六 C1；不影响“无改善→默认关”判定）。A④：A1 PASS（0.0036<1%），B1/B2/B3/A2/A3 FAIL；README §4“A④/回环仍 FAIL”对 A1 不精确（C2，非阻断）。`stale` 未清 0 的 `std::vector<bool>`（`.h:112`）在 `par_unseq` 下按位写竞争解释与代码相符，且以 `fix_a=1`、`cleared>0`、B 组逐扫描 `stale>0` 行均伴随 `cleared>0` 佐证“开关已生效、清位写有丢失”，未据此宣称修复（如实） |
| 4 | 若 B 可重复改善→fix-on Stage A 三轮；否则默认关保留；矩阵 §19 + L1 PASS；S3 挂账、M2 未启动 | **PASS** | B 无改善（均值/配对/loop/fly 均更差），README §0/§4 明确“默认 false 保留、不启动 fix-on Stage A 三轮”；矩阵 §19 已入（15 行）且“判定/边界”行与 README 一致；S3 直行 0.180 m 挂账、M2 未启动在 README §5、矩阵 §19 边界行均写明；L1 PASS 即本报告 |
| 5 | 不改 launch/world/生产配置；只 commit 不 push | **PASS** | 提交文件清单（203 件）＝4 件源码/文档（`.h`、`.cc`、note04、矩阵）＋4 件 `scripts/verify`＋195 件证据目录，无 `.launch/.world/.yaml`；生产 `m2_mapping.launch 857075f8…`、`m2_gazebo.launch 7c1e4211…`、`m2_smoke.sh 590427f5…` 与仓内实物同 sha（未改）；生产 `faster_lio_outdoor.yaml` `esti_plane_threshold: 0.1`；开关仅经 `/tmp` 副本根级 `<param>` 注入；`main` 领先 `origin/main`（`efbedacc`）32 提交，`git branch -r --contains fac42b23` 为空＝未 push；`run8_diag/scan.log` 在两提交均无（`git ls-tree` 空），工作区该文件为 2026-12-08 12:07:07 既有修改（4 行，最后一次入仓提交 `946b7e7a`，早于本卡） |
| 披露 | attempt1（`value="1"` 无效轮）必须披露 | **PASS** | 原因与处理在 README §2 与 `attempt1_bool_typing/README.md` 双处披露；压缩包实查：其 B1/B2/B3 `fix_param=1`、`params.txt fix_global=1`（**整数**，attempt2 同位置为 `true/false` 布尔串），而逐跑 `gp.fix_a` 全 0、`cleared_total=0`，即 `param<bool>` 回退 false 成立；按注入法重建 attempt1 `/tmp` mapping 副本（`value="1"`）sha=`a5c49944…` 与 attempt1 console 完全一致；用仓内汇总器对解包数据重生成 `ab_summary` 与提交件逐值相等（证明压缩原件即汇总来源）；全文未把该轮计入 A/B 结论 |

## 二、独立复算表（E；自 raw `update_probe.jsonl` + `analysis` + console）

onset 独立复算：GT 四元数→yaw→unwrap→`np.gradient`，`|rate|>0.05 rad/s` 连续两帧、自 `turn_cmd−2 s` 起——六跑与 `update_analysis.json` 完全相同（下表）。窗 `[onset, onset+1.0]`，n=10（10 Hz）。`stale/cleared` 为 `[onset, onset+1.0)` 内 `gp` 逐扫描求和。

| 跑 | fix | onset | n | Σd_yaw(°) | Σgn(°) | effect | res_abs | stale | cleared | lio_loop(m) | fly | A③(漂移) | A④(飞点) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| A1 | 0 | 25.948 | 10 | −2.019 | −1.269 | 394.1 | 0.0634 | 600 | 0 | 20.083 | 0.0036 | 0.573 FAIL | **PASS** |
| B1 | 1 | 26.215 | 10 | −2.340 | −1.008 | 327.5 | 0.0735 | 131 | 546 | 31.938 | 0.0852 | 0.703 FAIL | FAIL |
| A2 | 0 | 25.650 | 10 | −1.357 | −0.466 | 399.1 | 0.0507 | 669 | 0 | 78.583 | 0.1143 | 0.658 FAIL | FAIL |
| B2 | 1 | 27.027 | 10 | −2.015 | −0.738 | 340.8 | 0.0607 | 104 | 515 | 88.088 | 0.1343 | 0.521 FAIL | FAIL |
| A3 | 0 | 26.658 | 10 | −2.105 | −1.308 | 400.0 | 0.0416 | 629 | 0 | 36.301 | 0.0881 | 0.812 FAIL | FAIL |
| B3 | 1 | 26.124 | 10 | −3.435 | −1.185 | 325.2 | 0.0803 | 57 | 569 | 61.785 | 0.1219 | 0.531 FAIL | FAIL |

分组与派生（复算与 `ab_summary.stats/decision` 一致）：

| 量 | A 均值（min…max） | B 均值（min…max） | 判定 |
|---|---:|---:|---|
| Σd_yaw | **−1.827**（−2.105…−1.357） | **−2.597**（−3.435…−2.015） | 3/3 配对更负；B 均值低于 A 下限；**B2 在 A 区间内** |
| Σgn | −1.014（−1.308…−0.466） | −0.977（−1.185…−0.738） | 几乎不变 |
| effect | 397.7（394.1…400.0） | 331.2（325.2…340.8） | −66.6（−16.7%，README 称约 −17%） |
| res_abs | 0.0519（0.0416…0.0634） | 0.0715（0.0607…0.0803） | +0.0196（+37.8%，README +38%） |
| lio_loop | 44.989（20.083…78.583） | 60.604（31.938…88.088） | 3/3 配对更差 |
| fly | 0.0687（0.0036…0.1143） | 0.1138（0.0852…0.1343） | 3/3 配对更差 |
| stale（首秒和） | 600/669/629 | 131/104/57 | A 合计 1898、B 292 |
| cleared（首秒和） | 0 | 546/515/569 | B 合计 1630 |

- **可重现性**：`python3 scripts/verify/lio_t54_update_analysis.py --run <A1..B3> --out /tmp/…` 重生成的 `update_analysis.json` 除 `run` 路径外与提交件**逐字段相等**（六跑），`update_turn.csv` 与提交件 `diff` 为空（A1 验证）；`python3 scripts/verify/lio_t59_fix_summary.py` 重生成 `ab_summary.json` 与提交件**完全相等**（attempt2 与 attempt1 各一次）。
- **一致性旁证**：B 组逐扫描 `stale>0` 的帧全部同时 `cleared>0`（无“只 stale 不 cleared”帧）；B 组 `stale+cleared` 逐跑 677/619/626 与 A 组 `stale` 600/669/629 同量级——同一批无效选中被“清掉/漏写”二分，支持 `vector<bool>` 位写丢失解释。
- **口径核实**：`effect`=probe `effect_feat_num_`（入选匹配数）；`res_abs`=`res_abs_mean`；`Σgn`=逐扫描 `−Σg/Σh×57.3` 之和（`laser_mapping.cc:891-906`，对 `corr_pts_` 计，即实际更新集，A 含陈旧旧残差、B 已清）；`lio_loop`=`SMOKE_LIO` 首末 `/Odometry` 相对位移（动窗 `mot=1` 内，post 段不计）。
- **A④ 逐跑**：console 明示 A1 `[PASS] A④ 0.0036<1%`，其余五跑 `[FAIL] A④`（0.0852/0.1143/0.1343/0.0881/0.1219）；README 表未单列 A④（以 fly 列可推），§4 概括“A④/回环仍 FAIL”对 A1 不精确（C2）。

## 三、代际/构建/证据链复算（B）

- **构建 rc 与代际**：`build_t59.rc=0`；`build_t59.log` 含 `laser_mapping.cc.o` 编译（:3165-3168）与 `Linking … devel/lib/libfaster_lio.so`（:3169），`Base path`/`Install space` 均指向 `…/a8a8e75b…`；日志尾部停在再一次 `make install -j1` 回显（与 T-58 同型截断，见 §五-6）。
- **build_key 自证**：由 `identity.json.generation`（去掉 `build_key`）按 `sha256(json.dumps(..., sort_keys=True))` 复算 = `a8a8e75b69f3f68d4e02f1dd9aba5a8e51f0e91c593b4a2366aec6f025eee0e5`（与目录名/README/`generation_identity.txt` 一致）。
- **identity 自证**：`sha256sum identity.json`=`ac5f6cf0bbd7185c211066435a25b6cd77ebf7ca7353fa089566e48233f42ee1`=`install.ready.identity_sha256`。
- **源指纹**：调用仓内 `scripts/build/target_workspace.py:source_fingerprint`，以 `identity.json` 的 43 包 + `profiles.json` 的 python 包映射对**本仓树**复算 `package_sources_sha256`=`66e3f2475777da62adf186e80868b1439fe10c138d1f0c22b881d4b15ee202d4`，与代际记录**完全一致**⇒代际源码即被审源码（容器内 `/opt/ros1-slam/navigation/vendored/…/laser_mapping.{h,cc}` sha256 亦= `0a60ede6…`/`340a492f…`）。
- **库与安装**：容器与仓内代际树实测 `install/lib/libfaster_lio.so`=`devel/lib/libfaster_lio.so`=`fc5b5112ad3484fab37f7c9c540a5c3732df77c0efb6e194d9ad2cf129489eb6`；`install/staged_libs.sha256` 记录 `fc5b5112… ./libfaster_lio.so`；`install/setup.bash`=`42e35f97…`、`install/python_packages.sha256`=`f222650e…`（= `install.ready` 两字段）；`strings` 落库符号见 §一-2。

## 四、边界与卫生（G）

- **生产面**：`git show fac42b23 --name-only` 无 `.launch/.world/.yaml`；生产 `m2_mapping.launch`/`m2_gazebo.launch`/`m2_smoke.sh` 与仓内实物同 sha（`857075f8…/7c1e4211…/590427f5…`）；`faster_lio_outdoor.yaml` 仍 `esti_plane_threshold: 0.1`；开关仅 `/tmp` 副本根级 `<param>`（六份 `/tmp` 副本按注入法重建 sha 全同 console）。
- **证据卫生**：两提交均未含 `run8_diag/scan.log`（`git ls-tree` 空；该文件工作区 4 行修改为 2026-12-08 12:07:07 既有状态，非本卡）。
- **code_ref**：7 条 blob 与 `git rev-parse fac42b23:<path>` 逐一相等（脚本 4 件 + `lio_t54_update_analysis.py` + vendored `.h/.cc`）；`9d26029d` 六份运行目录 `roslogs/code_ref.txt` 与顶层同文（内容相同）。
- **docs/lint**：`python3 scripts/ops/compile_notes.py --check` rc=9，唯一失败仍为 `04 段数 548 ≠ 期望 537`（既有基线）；`python3 scripts/ops/lint_notes.py` rc=5（断链 40、孤儿 432、戳失真 23、空件 0、同名 10 组），断链清单**无**本卡文件（两份新 README 无 Markdown 链接、无“最新更新时间”戳），rc 与既有基线同码。
- **只 commit 不 push**：`main` 领先 `origin/main`（`efbedacc`）32 提交；`fac42b23`/`9d26029d` 均不在任何远端分支（`git branch -r --contains` 为空）。

## 五、残余风险与非阻断观察

1. **C1（须订正）**：README §0“B 三跑均比 A 最负者更负”与 §4“B 的 Σd 三跑全部低于 A 区间（更负）”不成立——B2 −2.015 落在 A 区间 [−2.105,−1.357] 内（比 A3 −2.105 少负 0.090、比 A1 −2.019 少负 0.004），与 `ab_summary.decision.b_outside_a_range=false` 矛盾。正确表述：“B 三跑均比其配对 A 更负；B 均值低于 A 区间下限；B1/B3 低于区间下限，B2 在区间内。无改善判定不变。”矩阵 §19“（−3.435…−2.015，三跑全更负）”建议同步限定为“均比配对 A 更负”。
2. **C2（建议订正）**：README 表以 A③ 列为主，未单列 A④；§4“A④/回环仍 FAIL”对 A1 不精确（A1 A④ 实为 PASS 0.0036<1%，A③ FAIL 0.573；其余五跑 A④ FAIL）。建议改为“回环（A③）六跑全 FAIL；A④ 除 A1 外五跑 FAIL”。
3. **B 组 post 段更新失效观察**：`mappingA.log` 中 B1/B2/B3 各出现 `No Effective Points` 2/22/9 次（`effect num : 0` 1/10/3 扫描），A 三跑均为 0；时间均落在 post 阶段（back 完成、`mot=0` 之后约 7–11 s，`lio_hist` 已闭窗），不影响首秒/loop/fly 读数，但说明 B 在静止段可将更新集清空。README 未提及，建议后续观测卡补记（非阻断）。
4. **`vector<bool>` 归因**：README 将剩余 `stale`（57–131）归因上游 `std::vector<bool>` 在 `par_unseq` 下按位写竞争，与代码（`.h:112` + `.cc:650-652` 并发写位）相符，且证据自证“开关已生效”；属合理解释而非严格证明，建议措辞标为“推断/残留”。
5. **attempt1 汇总键名**：`attempt1_bool_typing/ab_summary.json` 的 `fix_a` 取自 `fix_param.txt`（实为注入的 `fix_global`），B 组显示 1.0 而实际 `gp.fix_a=0`；README 已披露，但键名易误读，建议加注“fix 为注入值、非实载”。
6. **构建日志截断**：`build_t59.log` 尾部停在 `make install -j1` 回显（与 T-58 同型）；本轮已用 `install/devel` 库同 sha、`staged_libs.sha256`、`install.ready` 三 sha、库内 `strings` 补齐证据链，风险已大幅中和；仍建议后续把最后一次 install 尾部输出纳入日志。
7. **默认关路径的观测 schema**：`gp` 在 `update_probe_en=true` 时新增 `fix_a/cleared` 两键（A 组恒 0），属 debug 观测面变化，README §1/note04 已披露，不影响匹配/预测/更新与生产默认。

## 六、订正建议（PASS 附，均为文档性、无需重跑/重建）

- **C1**：README §0 第 2 条与 §4 第 1 条、矩阵 §19 首秒行——按 §五-1 的正确表述改写（明确 B2 在 A 区间内、3/3 配对更负、均值低于下限）。
- **C2**：README §4“A④/回环仍 FAIL”与 §3 表——补 A④ 逐跑或改为“A③ 六跑全 FAIL；A④ 除 A1 外五跑 FAIL”。
- **建议**：§五-3 post 段 `No Effective Points` 观察可补入 README §4/§5 或后续卡；attempt1 汇总键名加注。

## 七、命令摘录

```bash
# 被审提交与范围
git rev-parse fac42b23 fac42b23^ 9d26029d 9d26029d^          # fac42b23… / fafbba54… / 9d26029d… / fac42b23…
git show --numstat fac42b23                                   # .h 3/0  .cc 14/1  note04 1/0  matrix 15/0  scripts 22/88/26/105
git show fac42b23 --name-only | grep -vE 'evidence_fix_a/'    # 仅 4 源码/文档 + 4 scripts
git cat-file blob fac42b23^:navigation/vendored/10_slam/faster_lio/include/laser_mapping.h | sha256sum   # 56521e8b…
git cat-file blob fac42b23:navigation/vendored/10_slam/faster_lio/src/laser_mapping.cc | sha256sum       # 340a492f…
sha256sum note/04_配置改动diff.md                              # ae3869c5… = commit blob
git rev-parse fac42b23:<7 个 code_ref 路径>                    # 7/7 与 code_ref.txt 一致

# 代际/构建
cat evidence_fix_a/build_t59.rc                               # 0
sha256sum evidence_fix_a/identity.json                        # ac5f6cf0… = install.ready.identity_sha256
python3 - <<'PY'  # build_key 复算 → a8a8e75b…；source_fingerprint 复算 → 66e3f247…
PY
docker exec ros1-slam-sim sha256sum <gen>/install/lib/libfaster_lio.so <gen>/devel/lib/libfaster_lio.so  # 均 fc5b5112…
docker exec ros1-slam-sim grep libfaster_lio <gen>/install/staged_libs.sha256                             # fc5b5112… ./libfaster_lio.so
strings -a <gen>/install/lib/libfaster_lio.so | grep -E 'valid_corr_clear_en|fix_a|cleared'              # 新符号在库
sha256sum <gen>/install/setup.bash <gen>/install/python_packages.sha256                                  # 42e35f97… / f222650e…

# 六跑开关/场景复建与核对
python3 …  # 按 lio_t59_fix_diag.sh 注入法重建 /tmp mapping 副本（fix=false/true、plane=0.10、六跑路径）
sha256sum 重建件                                             # A1 d9ad2112… B1 e221e5a1… A2 7f50444a… B2 e5072d9b… A3 29379d3c… B3 4d9ee3b2…（= console）
sha256sum 重建 gazebo 副本 / smoke 副本                        # 3d7e53cc… / f34b8f46…（六跑同）
grep -n 'valid_corr_clear_en' evidence_fix_a/{A1..B3}/roslogs/mappingA.log   # False/True/False/True/False/True
grep -h 'fix_global=' evidence_fix_a/{A1..B3}/fix_param.txt    # 0/1/0/1/0/1；probe 逐跑 gp.fix_a 恒 0/1

# 复算
python3 /tmp/l1_t59_recompute.py                              # 独立四元数/窗口复算：六跑 Σd/Σgn/effect/res/stale/cleared 与提交件全同
python3 scripts/verify/lio_t54_update_analysis.py --run … --out /tmp/l1_t59_ana/<run>   # JSON 逐字段同（除 run 路径）、CSV diff 空
python3 scripts/verify/lio_t59_fix_summary.py --base …evidence_fix_a --out /tmp/…      # 与 ab_summary.json 完全相等
tar xzf attempt1_bool_typing/attempt1_raw.tar.gz -C /tmp/l1_t59_attempt1                 # B 组 gp.fix_a=0、cleared=0；params fix_global=1（int）
python3 scripts/verify/lio_t59_fix_summary.py --base /tmp/l1_t59_attempt1 --out …       # 与 attempt1 ab_summary 完全相等

# 边界/工具基线
git status -sb; git branch -vv; git branch -r --contains fac42b23; git rev-list --count origin/main..main  # 领先 32、未 push
git ls-tree -r fac42b23 --name-only | grep run8_diag         # 空（未入提交）；scan.log mtime 2026-12-08 12:07:07
python3 scripts/ops/compile_notes.py --check                 # rc=9，唯一 [fail] 04 段数 548 ≠ 期望 537
python3 scripts/ops/lint_notes.py                            # rc=5；断链 40、孤儿 432、戳失真 23、空件 0（无本卡文件）
```