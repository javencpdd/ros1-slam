# T-20261209-02 · 平面筛选与 valid_corr 淘汰观测（第六例外，默认关闭）

- 卡：`.ai/tasks/T-20261209-02.md`｜负责人 `qoder`｜代次 1｜基线 `072aa9b1`（T-57 收口后）
- 授权：T-57 裁定规则——B 组未改善即转选项 2：观察平面筛选与 `valid_corr` 各自淘汰了哪些对应点（本条为观测授权；任何匹配行为修复另案裁定）
- 性质：第三方例外第 6 例——只读、默认关闭的门控/淘汰分解；不改预测/匹配/更新算法与阈值
- 代际：`b4dec08eb242294adb628bdf39bbedb88a5acc60d7cc1e664af3a7d9fabc3373`（identity `d8280a87…`，`libfaster_lio.so` `a4cb2e11…`）
- 跑次：原 4.85 m Stage A 一次（`run1/`），异常复现；门控分解见 §3

## 0. 结论

**负航向不是"门控淘汰掉了正确对应"造成的；它由匹配层本身带入，且叠加了一处工程缺陷。**

1. **被平面拟合拒绝的点（若入选）会带来更大的负偏置**：首秒若把 `plane_rej` 点按假设 GN 计入，其聚合步长为 **−75.4°**，而实际更新仅 −1.87°。即平面门控在"排除负贡献"，方向正确，不是偏置源。无地图点（近邻 <3）无法定义法向，只能计数（首秒 300 个/8 帧）。
2. **通过 `valid_corr` 的"有效对应"自身即带负航向**：首秒 Σ`gn_step_valid` **−1.705°**（占实际 Σd_yaw −3.974° 的 43%），转前 3 s 仅 −0.44°。即使门控完全正确，匹配几何在转向起始仍会产生约 −1.7° 的首秒亏损。
3. **`valid_corr` 拒绝的点没有被剔除**（上游行为）：`point_selected_surf_[i]` 在 `valid_corr` 为假时保持真，`corr_pts_` 仍以**陈旧残差**收录它们。首秒这类点占 effect 的 **18.3%**（593/3239；占 valid+stale 的 18.4%）、H 的 **34%**，其"旧残差"GN 步长 **−2.060°**（按帧求和口径占 52%）。这是独立于几何偏置的一处门控缺陷。
4. **上游还存在 `std::vector<bool>` 并发写竞争**：`point_selected_surf_` 在 `par_unseq` 循环中按位写，末态与近邻/平面上限不完全一致——`effect − (valid+stale)` 每帧 0–13 点（中位 1）；`gn_h` 与 `h_valid+h_stale` 的相对差中位 0.16%、p90 8.4%、少数高杠杆帧最大 55%。分组符号不受影响（首秒两组均强负），但分解精度以此为界。

**修复对象判定：匹配层（scan-to-map measurement），不是 IMU/预测或滤波增益。** 匹配层内有两条独立机制：
- **(A) 陈旧对应入选**（`valid_corr` 拒绝未清选择 + 旧残差）：可单点修复，预期移除首秒约一半负修正，但不会消除 (B)；
- **(B) 有效对应几何自身负偏**（地图滞后/法向与权重）：需要鲁棒加权、法向或地图更新侧的单变量验证。

本卡只到判定与提案，不改生产行为；修复 (A) 属第三方行为变更，已提交裁定（§5）。

## 1. 观测扩展（第六例外）

- 参数沿用 `debug/update_probe_en=false`（默认关）+ `update_probe_path`；每扫描在既有 probe 行追加 `gp` 对象：
  - 计数：`cnt`（降采样点数）、`no_map`（近邻 <3）、`plane_rej`（`esti_plane` 未过）、`valid`（`valid_corr` 过）、`stale`（选中但 `valid_corr` 拒绝）、`stale_zero`（其中残差为 0）；
  - 垂直偏航 GN：`h_valid/g_valid`、`h_stale/g_stale_old`（实际旧残差）与 `g_stale_cur`（若用当前 pd2）、`h_prej/g_prej`（平面拒绝点的"若入选"假设）；
  - 机体系法向方位桶（前/左/后/右，x 前 y 左）：三组各自的 `n` 与 `g`。
- 代码：`laser_mapping.h` +4 行、`laser_mapping.cc` +97 行，**0 删除**；仅在 `update_probe_en=true` 时计算；不改匹配/预测/更新/阈值/launch/判据。sha256 与第六例外登记见 `note/04_配置改动diff.md`。
- 语义限制：`prej` 使用被拒平面（阈值外的拟合）法向，仅作"若入选"假说；`stale` 分组的 p_body/normal 与真实 corr 相同，残差分别按旧值与当前 pd2 记。

## 2. 代际与复现

- 构建：`scripts/build/target_workspace.py build --target x86_sim --install …`（r5-builder，env `3ea6015f…`），rc=0（`build_t58_full.log`/`build_t58.rc`）；build_key `b4dec08e…`、identity `d8280a87…`、install `libfaster_lio.so` `a4cb2e11…`（与 devel 一致）。
  - 过程记录：首次安装后再次 `--install` 会因 `materialized.symlinks.txt` 中两项（`livox_laser_simulation/scan_mode`、`livox_ros_driver2/launch_ROS1`）已物化为目录而冲突；清除这两处生成物后重跑即 rc=0。属构建工具重复安装的可复现坑，未改任何产品代码。
- 跑：`GEN=b4dec08e… RUN_NAME=run1 bash scripts/verify/lio_t58_gate_run.sh`（sim 容器；`PLANE_THR=0.10`，限幅 1.0/1.0，update probe/state dump/cloud probe 同 T-57）。
- 复现：`SMOKE_LIO lio_loop=56.370 gt_loop=0.559 lio_gt_delta=55.811 samples=223`；A③ 0.559 FAIL、A④ **0.0849 FAIL**；`SUMMARY pass=9 fail=2`。
- probe：395 条，全部含 `gp`；`params.txt` `global=0.1 private=<unset>`；启动日志 `MODE=install` 指向本代际。

## 3. 门控分解（`gate/gate_analysis.json`、`gate/gate_scans.csv`）

零点：GT yaw rate>0.05 连续 2 帧 → `gt_onset=25.492`（cmd 25.415）；首个 post 异常 25.708（+0.216 s，d_yaw −0.424°、effect 411、残差 0.033 m）。转前基线 pre_err 中位 +0.42°。

| 窗 | n | Σd_yaw | Σgn_all | Σgn_valid | Σgn_stale_old | Σgn_prej(假设) | valid | stale | stale 占比 | stale_zero | plane_rej | no_map |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 转前 3 s | 26 | −0.208 | −0.525 | −0.442 | **+8.502** | −109.6 | 10,059 | 141 | 1.4% | — | 360 | — |
| 首秒 | 8 | **−3.974** | −1.866 | **−1.705** | **−2.060** | −75.4 | 2,624 | 593 | **18.4%** | 0 | 142 | 300 |
| +1..+3 s | 16 | −2.394 | −0.914 | +0.293 | −0.522 | −1252.8 | 2,795 | 2,165 | 43.6% | — | 451 | — |

表中 `stale 占比 = stale/(valid+stale)`。GN 步长按窗内逐帧 `−Σg/Σh×57.3` 求和；`Σd_yaw` 为四元数复算（Ry15 对齐）。首秒实际负修正 ≈ valid + stale（−3.77° vs −3.97°）；`prej` 为反事实，不计入实际。

方位桶（首秒，`g>0 ⇒ GN 步长为负`）：
- 有效：n `[20,383,1924,297]`、g `[+0.67,+28.3,+29.1,+9.3]`；
- 陈旧：n `[9,135,292,157]`、g `[+25.3,+835.6,+2009.9,+1071.9]`；
- 平面拒绝（假设）：n `[0,9,118,15]`、g `[0,+63.6,+272.0,−0.7]`。

后/左扇区贡献最大；负偏置是全向几何性的，不是单点野值。

## 4. 一致性与已知限制

- `effect − (valid+stale)`：0–13 点/帧（中位 1），源于上游 `std::vector<bool>` 在 `par_unseq` 下按位写的竞争，末态选择位与近邻判定不完全同步。
- `gn_h` vs `h_valid+h_stale`：中位相对差 0.16%、p90 8.4%、少数转前高杠杆帧最大 55%；首秒窗口最大值 20.3%。结论仅依赖分组符号与量级，且首秒两组均强负；精确比例以本表为界，不外推小数位。
- `prej` 只覆盖"近邻够但平面拟合被拒"的点；无地图点（近邻 <3）无法定义法向，未计入任何 GN 组。
- 单跑、单代际、GT 仅评估；A④ 不作稳定门；S3 挂账；M2 未启动。

## 5. 修复提案（须裁定，本卡未实施）

**(A) 清除 `valid_corr` 拒绝的选择位**（单机制，第三方行为变更）：
- 改动点：`ObsModel` 中 `valid_corr` 为假时置 `point_selected_surf_[i] = false`（并保证该点不进入 `corr_pts_`）；不引入新阈值。
- 预期：移除首秒约 −2.0°/52% 的陈旧对应负修正；有效对应仍约 −1.7°，因此单靠 (A) 不会通过 Stage A，但可判定 (A) 的实际占比。
- 复验：新诊断代际 4.85 m 三跑，首秒 Σd_yaw/Σgn_step、effect、lio_loop、A④；若显著改善再按 Stage A 判据（三轮 A④<1% + LIO/GT 一致）；否则转 (B)（鲁棒权重/法向/地图更新）。
- 风险：清选择位会减少 effect ~18%，须区分"修正量变小"与"匹配减少"——同时看残差、有效匹配数与整段轨迹。

**(B) 有效对应几何负偏**（若 (A) 不足）：候选为地图滞后/对应时间基线、法向估计或鲁棒权重；每项单变量 A/B，仍默认关闭、`/tmp` 诊断配置先行。

## 6. 边界

- 纯仿真；观测默认关；生产默认 0.10、launch/yaml/vendored 行为不变（仅新增默认关观测）；不改阈值；GT 仅评估；S3 挂账；M2 未启动；`run8_diag/scan.log` 未动。
- 证据：`evidence_gate_probe/{build_t58_full.log,build_t58.rc,identity.json,install.ready.json,generation_identity.txt,libfaster_lio.sha256}`；`run1/{update_probe.jsonl,odom,gt,imu,cmd,tf_static,faster_lio_state}.jsonl`、`cloud/`、`analysis/`、`gate/`、`roslogs/`、`console.out`、`params.txt`；工装 `scripts/verify/{lio_t58_gate_run.sh,lio_t58_gate_analysis.py,lio_t54_update_analysis.py,lio_t57_plane_diag.sh}`。