# L1 独立复核报告 · T-20261209-09（T-63 在线外参估计开关 A/B，extrinsic_est_en）

- 复核人：独立 L1 复核人（本 session 为独立复核会话，未参与 T-63 施工；本轮唯一仓内新增文件为本报告，未改其他文件、未 `git add/commit/push`）
- 时间：2026-12-09
- 被审提交：**`74c6fddc`**（完整哈希 `74c6fddcd9d469e19889d48ac4366ea8a8b8c28a`，`git rev-parse` 自算；父 `9420c5053874f5f6c289202e5bd803264dda19c0`，即卡面基线）
- 后续提交：**`2ded14f6`**（完整哈希 `2ded14f60251ac63776f9f144fd5b23a3f521c7f`；父即 `74c6fddc`，仅新增 8 份 `roslogs/code_ref.txt` 共 +48 行，无其他改动）
- 范围：`evidence_extrinsic/**`（六跑 + `pilot_A1` + `attempt1_both_false` + `driver.out/rc` + `code_ref.txt`）、`R5-01_RESULT_MATRIX.md` §23、`scripts/verify/lio_t63_ext_{diag,run,ab}.sh`

## 一、结论

**PASS。** 五条验收全部成立（前提订正核对一致）；六跑全部读数独立复算零差；判定边界、卫生与提交纪律均正确。未发现 FAIL 级缺陷；列 6 条非阻塞项（§六），均不影响读数与判定。

## 二、前提订正核对（PASS）

- `m2_mapping.launch` 实际内容：`sim_extrinsic_zero` 默认 **true**，条件 param 同时设 `mapping/extrinsic_R=I`、`extrinsic_T=[0,0,0]`、`extrinsic_est_en=false`（源件 sha256 `857075f8…` = console 记录值）。
- 生产 yaml `faster_lio_outdoor.yaml`（代际 `a8a8e75b…` install/share 同件）：`extrinsic_est_en: true`、工厂 T `[-0.011,-0.02329,0.04412]`，被上述 launch 覆盖。
- 故 **B=false 是仿真生产现状，A=true 是新配置**；卡面验收 4 的「est=false 使…」措辞与前提相反，本报告按实际方向审计：检验「est=true 相对现状 est=false 能否使 under 降至约 0 或 ≥50% 且可重复」。README §0/§2 与矩阵 §23 均已写明该订正，未沿错误方向解读。

## 三、五条验收对照

### 1) 仅 /tmp 根级 ext 覆盖；无代码/构建/其他参数改动；实载值日志；代际一致 —— PASS

- `git show 74c6fddc --stat`：231 文件（228 证据 + 矩阵 §23 + 3 个新脚本），0 删除；非证据文件仅 `R5-01_RESULT_MATRIX.md` 与 `scripts/verify/lio_t63_ext_{diag,run,ab}.sh`；无 `ws/src`/vendored/源 launch/world/urdf/yaml。
- 注入点：`lio_t63_ext_diag.sh` 第 47–48 行把 `<param name="mapping/extrinsic_est_en" …/>` 插到 `</launch>` 前（文档序在 `sim_extrinsic_zero` 条件 param 之后）→ 根级覆盖成立；实载回读 A=true、B=false（`ext_param.txt`、`meta.json` 双证），pilot_A1=true。
- 有效性：worker 源码 `navigation/vendored/10_slam/faster_lio/src/laser_mapping.cc:91` 用**全局** `nh.param("mapping/extrinsic_est_en")`（`app/run_mapping_online.cc:25` 为全局 `ros::NodeHandle`），`private=<unset>` 属正常；`:800` 起 `extrinsic_est_en_` 实际开关 12 维 Jacobian 外参列 → 开关真实生效。
- 代际 `a8a8e75b69f3…` 六跑 + pilot console 各唯一命中；场景 `m1_world(default)`、起点 (0.000,0.000)、限幅 1.0/1.0、plane 0.10 六跑一致；`extrinsic_R=I/T=0` 六跑 meta 一致。

### 2) A/B 交替各三跑；state dump+update probe；场景/限幅一致 —— PASS

- `lio_t63_ext_ab.sh` 顺序 `A1:1 B1:0 A2:1 B2:0 A3:1 B3:0`；`driver.out` 串行 03:56:29→04:10:41，各跑 117–124 s，无重叠。
- 完整性：`update_probe.jsonl` 行数 = `faster_lio_state.jsonl` 行数 = mapping 日志 `IEKF Solve and Update … called times`，六跑分别 440/427/446/439/432/425；六跑日志均有 `[state-dump] enabled`、`[update-probe] enabled`。
- 场景一致：六跑 cmd 相位 `out/turn(wz=+0.6)/back/post` 完全相同；`params.txt` plane=0.1、meta 限幅 1.0/1.0 一致。

### 3) 首秒 under/Σgn、逐扫描、A③/A④、飞点、首异常；T-61 0.6 对照与区间 —— PASS（含 1 条非阻塞：T-61 对照未写入 README/§23，L1 已代算）

- 首秒 under/Σgn、effect/res、loop/fly、A③/A④、首异常/0.15 m 复算见 §四，与 README 表/矩阵 §23 逐值零差（从原始 `update_probe.jsonl` 独立重算，非只读 analysis JSON）。
- 逐扫描：六跑 `update_probe.jsonl`（425–446 行）+ `analysis/update_turn.csv`（转窗 24 帧）齐全；L1 复算转窗逐扫描均值 d_yaw 见表（README 未列入，属表述缺口，不影响判定）。
- 区间：README §1 已报 A 0.016–2.347、B 1.941–3.493。
- T-61 0.6 组对照（`evidence_rate/README.md`：under +2.02/+1.36/+2.11，均值 1.83，区间 1.36–2.11）：A 均值 1.362 低于 1.83 但区间与 T-61 重叠、A3=2.347 超 T-61 上界；B（现状）均值 2.524 高于 T-61。该对照支持「跑间波动主导、不可重复」，但 T-63 README/矩阵 §23 未写入对照文字（非阻塞，建议补一行）。

### 4) 判定边界（按实际方向） —— PASS

- 实测：est=true 相对现状使 under 均值降 **46.0%**（未达 ≥50%）、中位降 19.4%、配对 −3.477/−0.414/**+0.406**（2/3，A3 反向更差）、A1 近零 0.016（单一强信号）。
- 结论措辞：README/矩阵均写「部分作用、不可重复、不能确认为根因 / 可动杠杆而非已证根因」，全文无「已解决/根因已证」；如实写出 A1 近零与 A3 反向；生产保持 est=false、A=true 仅诊断臂；下一步 `offset_R_L_I/offset_T_L_I` 逐扫描观测为「下一步应…（属 L2）」提案（state dump 字段仅 bg/ba/grav/cov，无 offset 字段 ⇒ 未做，表述一致）；A④ 明示不作稳定门；S3 挂账、M2 未启动。

### 5) 不改 launch/world/判据/阈值/生产/代际；Gazebo 独占；只 commit 不 push —— PASS

- 提交无 launch/world/vendored/生产配置/判据改动；矩阵 §23 为文件尾追加（`@@ -359,3 +359,18 @@`，+15 行，前文未动）；/tmp 诊断覆盖项（plane 0.10、限幅 1.0、debug 探针）六跑同值同法。
- Gazebo 独占：六跑串行；exitbase 四口 TCP/UDP=0 ×6；exitclean 计数面 0 ×6（身份面在无监听时为空，与 T-62 同格式）；残留 rosout PID 107024 属 12-08 18:51 既有进程，按 R26 惯例不入判据。
- 仅本地提交：`origin/main..HEAD` = **48**；`git branch -r --contains 74c6fddc` / `2ded14f6` 均空；两提交均不含 `run8_diag/scan.log`；工作区仅该文件**既有**脏改动（mtime 2026-12-08 12:07，早于本卡），非本卡所为。

## 四、复算表（独立重算 vs README/矩阵，逐值零差）

逐扫描均值 d_yaw = `analysis/update_turn.csv` 转窗 24 帧均值（onset−0.4…+2.0 s）。

| 跑 | est | 首秒 Σd (°) | under (°) | Σgn (°) | 逐扫描均值 d_yaw (°/帧) | effect | res_abs (m) | lio_loop (m) | fly | A③ | A④ | 首异常 dt (s) | 0.15 m dt (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| A1 | 1 | −0.016 | 0.016 | −0.054 | −0.065 | 386.1 | 0.0522 | 33.176 | 9.17% | 0.662 F | 0.0917 F | +1.320 | +0.441 |
| B1 | 0 | −3.493 | 3.493 | −1.922 | −0.189 | 406.6 | 0.0540 | 93.503 | 13.57% | 0.533 F | 0.1357 F | +0.264 | +0.871 |
| A2 | 1 | −1.724 | 1.724 | −0.793 | −0.145 | 393.0 | 0.0473 | 69.872 | 8.82% | 0.616 F | 0.0882 F | +0.307 | +1.011 |
| B2 | 0 | −2.138 | 2.138 | −1.060 | −0.086 | 403.4 | 0.0460 | 50.825 | 8.85% | 0.667 F | 0.0885 F | +0.207 | +1.912 |
| A3 | 1 | −2.347 | 2.347 | −1.236 | −0.160 | 404.4 | 0.0431 | 20.479 | 7.41% | 0.778 F | 0.0741 F | +0.111 | +1.504 |
| B3 | 0 | −1.941 | 1.941 | −1.598 | −0.143 | 391.0 | 0.0519 | 57.197 | 11.95% | 0.746 F | 0.1195 F | +0.170 | +0.767 |

- under：A 均值 1.362 / 中位 1.724 / 0.016–2.347；B 2.524 / 2.138 / 1.941–3.493；均值降 46.0%、中位降 19.4%；配对 −3.477/−0.414/+0.406。
- Σgn 均值：A −0.694 → B −1.527；effect 均值 394.5 → 400.3；res 均值 0.0475 → 0.0506。
- loop 均值 41.2 → 67.2 m（配对 A1<B1、A2>B2、A3<B3）；fly 均值 8.5% → 11.5%（配对 2/3 A 更低，A2≈B2）。
- 逐扫描均值：A −0.065/−0.145/−0.160（均值 −0.123）vs B −0.189/−0.086/−0.143（−0.139）；配对仅 A1 更低，中位 A −0.145 vs B −0.143（A 略差）⇒ 与「不可重复」一致。
- 首异常/0.15 m：A +1.320/+0.307/+0.111 s、+0.441/+1.011/+1.504 s；B +0.264/+0.207/+0.170 s、+0.871/+1.912/+0.767 s（`audit/turn_frames.json` dt_zero；A1 显著推迟，A3 提前）。
- 复算来源：`update_probe.jsonl`+`gt.jsonl`+`imu.jsonl`+`cmd.jsonl` 按 `lio_t54_update_analysis.py` 口径独立重算（onset_plus1 窗），六跑与 `analysis/update_analysis.json` 的 sum_d_yaw/sum_gn_step/mean_effect/mean_res_abs **完全一致**；loop/fly 取 `roslogs/stageA.txt`；A③/A④ 取 console 判定行；首异常/0.15 m 取 `audit/turn_frames.json`。

## 五、attempt1 无效轮核对（PASS，不作结论）

- `attempt1_both_false/`：`attempt1_raw.tar.gz` 完好（132 条目，六跑原件）；自 tar 内直接读取六份 `ext_param.txt` 均为 `ext_est_global=false`，与 `driver.out` 六跑 false 一致。
- README §2/矩阵 §23 披露「注入在 `sim_extrinsic_zero` 条件 param 之前被覆盖、两臂均 false」，明确不作为 A/B 结论；处理为注入移至 launch 末尾后重跑。

## 六、残余风险与非阻塞项

1. **T-61 0.6 组对照未写入 README/矩阵 §23**（卡面验收 3 要求）：L1 已代算（见 §三.3），结论指向「区间重叠、波动主导」；建议补一行，不影响判定。
2. **逐扫描均值未入 README**：数据在 `update_probe.jsonl`/`update_turn.csv`；L1 复算表明配对仅 1/3 更优，支持「不可重复」；建议补报。
3. `/tmp` 复制件与 diff 未归档（仅 console 记 sha，当前 `/tmp` 已清理不可重放），与 T-57/T-59/T-61 同惯例；T-62 曾归档 `m2_t62.diff`，建议后续沿用。
4. 六跑 `/tmp/m2_mapping_t63.launch` sha 互异（内嵌 run 专属 probe 路径 + ext 布尔），差异来源由脚本与 ext 回读共同佐证；建议未来归档 diff 以彻底消除歧义。
5. `pilot_A1` 内部路径仍为改名前的 `test_A1`（probe.log/cloud meta），ext=true 回读成立；建议 README 注明改名。
6. 六跑 `run.rc=1` 未注（smoke A③/A④ 已知 FAIL，非中断）；建议比照 T-61/T-62 补一句。
7. `run8_diag/scan.log`：两提交均未含（0 处）；工作区脏改动为 2026-12-08 12:07 既有状态，非本卡所为；矩阵「未动」指本卡未动，成立。
8. 边界限制（README 已自述）：单代际/单场景、每臂三跑，under 跑间 0.016–3.493 波动大，仅能作方向/区间陈述，不外推因果。

## 七、卫生核查明细

- code_ref：`git rev-parse 74c6fddc:<path>` 与 5 条 blob 5/5 一致（`0dc3c4cc/07f20f25/357920e4/c17bf7fc/ce9492ce`）；`2ded14f6` 新增 8 份 code_ref 同 sha256 `e8e12ea3…`。
- `data_sha256`：7 份清单（六跑各 10 项 + pilot 9 项，共 69 项）`sha256sum -c` **全过**。
- 源件哈希：console 记录的源 launch/smoke（`7c1e4211/857075f8/590427f5`）与仓库 `subprojects/simulation/ws/src/lite3_gazebo_sim/` 现件一致；代际 `a8a8e75b…` 目录存在于本仓 workspaces。
- 矩阵 §23 追加式修改；`note/` 内无 `.py/.sh` 代码副本（脚本仅在 `scripts/verify/`）。

## 八、命令摘录

```bash
git rev-parse 74c6fddc 2ded14f6 74c6fddc^ 2ded14f6^
# 74c6fddc…8c28a / 2ded14f6…1c7f / 74c6fddc^=9420c505…9c0 / 2ded14f6^=74c6fddc
git show 74c6fddc --stat && git show 74c6fddc --name-only --format="" \
  | grep -vE 'evidence_extrinsic/|R5-01_RESULT_MATRIX\.md|^scripts/verify/lio_t63_ext_(diag|run|ab)\.sh$'   # 空
git show 74c6fddc --name-status --format="" | grep -E '^(D|R|C)'      # 空
git show 2ded14f6 --stat                                              # 8 文件 code_ref，+48
git show 74c6fddc -- .../R5-01_RESULT_MATRIX.md                       # @@ -359,3 +359,18 @@ 追加
for p in lio_t63_ext_diag.sh lio_t63_ext_run.sh lio_t63_ext_ab.sh lio_t54_update_analysis.py lio_t52_turn_frames.py; do
  echo "$p $(git rev-parse 74c6fddc:scripts/verify/$p)"; done                       # 与 code_ref.txt 5/5 一致
for r in A1 B1 A2 B2 A3 B3 pilot_A1; do (cd ".../evidence_extrinsic/$r" && sha256sum -c roslogs/data_sha256.txt); done   # 69/69 成功
grep -n "sim_extrinsic_zero" -A4 .../m2_mapping.launch        # 默认 true → R=I/T=0/est=false（:21-25）
grep -n "extrinsic_est_en" navigation/vendored/10_slam/faster_lio/src/laser_mapping.cc   # :91 nh.param 全局；:800 生效分支
python3（内联，import lio_est_gt_align）  # 六跑原始 probe 重算 under/Σgn/effect/res：与 analysis JSON 逐值零差
python3（内联）  # turn_frames 逐扫描均值、audit 首异常/0.15 m、stageA loop/fly
tar tzf attempt1_both_false/attempt1_raw.tar.gz | wc -l                # 132
tar xzOf attempt1_both_false/attempt1_raw.tar.gz {A1,B1,A2,B2,A3,B3}/ext_param.txt  # 六份全 false
grep "called times" {A1,B1,A2,B2,A3,B3}/roslogs/mappingA.log | tail -1  # == probe == state 行数
git branch -r --contains 74c6fddc; git branch -r --contains 2ded14f6  # 均空（未 push）
git rev-list --count origin/main..HEAD                                # 48
git status --short                                                    # 仅既有 scan.log 脏改动（mtime 12-08）
```

未推送数：**48**（`git rev-list --count origin/main..HEAD`，HEAD=`2ded14f6`）。