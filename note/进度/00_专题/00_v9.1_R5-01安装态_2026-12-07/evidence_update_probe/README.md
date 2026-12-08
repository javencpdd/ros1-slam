# T-20261208-54 · Faster-LIO 更新前/后观测（默认关闭）与 4.85 m 复现

- 卡：`.ai/tasks/T-20261208-54.md`｜负责人 `qoder`｜代次 1｜基线 `09585d88`（T-53 收口后）
- 性质：第三方例外第 4 例——**只读、默认关闭**的更新前/后观测；不改预测/匹配/更新算法与阈值
- 代际：`59a89280aa6c7f200f9bfb3b6e3467a82394ec7eedac8df0e6d2617f1ba2b9ef`（identity `d31602bc…`，`libfaster_lio.so` `00122855…`；与 4806aadd 相比只多本观测）
- 跑次：原 4.85 m Stage A 一次（`evidence_lio_turnwindow/t54_4p85/run1/`），异常复现

## 0. 结论

**直接观测确认：转向起始的航向亏损来自“扫描-地图测量更新”，不是 IMU 预测传播。**
- 更新前状态 `pre` 与用同一 IMU 流按滤波器相同积分（平均角速度/指数映射，从上一更新后状态起）离线复演的差：**转窗 21 个样本逐扫描 −0.02..−0.22°；全跑中位口径 −0.008..+0.058°/扫描**（逐样本变体 −0.277..+0.048°）⇒ `pre` 与 IMU 一致。
- 逐扫描更新修正 `d_yaw = post − pre` 在转向起始连续为负：26.36→26.76 s 五帧合计 **−2.26°**；onset..+1 s 合计 **−2.92°**（10 帧，effect 均值 400、残差绝对均值 0.050 m）。发布（post）航向误差由这些负修正累积而成。
- IMU 输入与预测窗口干净：每扫描 **15–25** 个 IMU 样本（转窗 18–23；mapping 日志 `v_imu` 16–26、均值 21）、末端距扫描结束 **≤5 ms（0.035–4.995，中位 ~2.6）**；`gyro−GT` 在首秒 −0.227°（cmd→onset −0.01°、+1..+3 −0.09°）；离线复演与 `pre` 一致。
- 与 T-52 的“更新侧”结论一致，但这次是**更新前/后直接证据**；T-52 靠 gyro 积分外推的推断被证实。T-52 已判“固定时间基线偏移不成立”；T-53 亦注明 2.4 m 同时改变地图范围/运动历史，不能把坐标与地图/历史分开。
 - **匹配内部的具体偏差源仍未分离**（匹配残差的旋转分量未记录）。两个候选：
  - (a) **扫描时间基线/去畸变**：仿真云是 `header` 时刻快照，而 `lidar_end_time_` 被推到 `header+t_max(0.071–0.100 s)`（time=0 时回退 `+0.1 s`）；deskew 又把快照按合成 offset 旋转；
  - (b) **扫描-地图对应/几何**：2.4 m 转向点使首秒亏损放大 3.6–5.6×（effect 转前 316–321 vs 384–400），说明地图范围/几何显著调制。deskew 关对照（`2d8b2700`）为**天然对照、非严格单变量**（不同代际/转速）。
- **斜率检验不支持“纯 0.1 s 时间基线”作为唯一解释**：逐扫描 `d_yaw` 对扫描内转角回归 **slope +0.07..+0.10、截距 −0.37..−0.53°/扫描、corr 0.09–0.25**（steady 段 corr≈0.12；L1 自产同量级）。若 δ=0.1 s、扫掠 0.1 s，slope 应≈1——实测不支持纯时间偏移；T-52 亦已判“固定时间基线偏移不成立”。因此时间基线/deskew 与地图形状两者都可能贡献，不能在本观测内定论。

## 1. 观测扩展（第四例外）

- 参数（默认关闭）：`debug/update_probe_en=false`、`debug/update_probe_path`。
- 每扫描一条 JSONL：`stamp`、`pre_pos/pre_q/pre_yaw`、`post_pos/post_q/post_yaw`、`d_yaw`、`d_pos`、`effect_feat_num_`、`res_n`、`res_mean`、`res_abs_mean`。
  - **已知缺陷（不阻断本卡证据链）**：JSONL 的 `*_yaw_deg/d_yaw_deg` 取自 `SO3ToEuler`（已含 ×57.3 得“度”）后又乘 180/π，实际为**真值 ×57.3**，且未作 `Ry(15°)` 对齐，不可与 GT 直比；**权威 `d_yaw` 以 `analysis/` 的四元数复算为准**。代码修正（÷57.3）与 note/04 重登记、代际重建并入下一卡，本卡不重建。
- 代码：`laser_mapping.h` +7 行、`laser_mapping.cc` +53 行，**0 删除**；不触碰预测/匹配/更新/阈值/launch/判据。
- 改前/改后 sha256（已登记 `note/04` 第四例外）：
  - `.h` `008a47ba…` → `9d39b938…`
  - `.cc` `f7fa5c25…` → `22fb6d72…`
- 生产默认 `update_probe_en=false`，行为与 4806aadd 相同（本跑只在 `/tmp` mapping 副本打开）。

## 2. 代际与复现

- 构建：`scripts/build/target_workspace.py build --target x86_sim --install --abi x86_64 --environment-sha256 3ea6015f…`（r5-builder），build_key `59a89280…`，`install.ready.json` identity `d31602bc…`，rc=0（`build.log`/`build.rc`）。
- 跑：`NAV_INSTALL_PREFIX=…59a89280…/install`，`DIAG_SCRIPT=scripts/verify/lio_t54_update_diag.sh`，`UPDATE_OUT=<run>/update_probe.jsonl`；限幅 1.0/1.0，state dump 与点云探针同 T-52。
- 异常复现：`SMOKE_LIO lio_loop=53.556 m gt_loop=0.874 lio_gt_delta=52.682`；A③ 0.874 FAIL、A④ **0.0881 FAIL**；`SUMMARY pass=9 fail=2`。
- probe：441 条（与 441 次扫描一一对应）；启动行 `[update-probe] enabled -> …`；effect **69–441**（首帧初始化 69；t≥10 s 187–441；转窗 294–415），残差绝对均值 ~0.05 m。

## 3. 更新前/后分解（`analysis/update_analysis.json`、`update_turn.csv`）

- 零点：GT yaw rate>0.05 连续 2 帧 → `gt_onset=26.317`（cmd 26.240）。
- baseline（转前 3 s）：`pre_err` 中位 +0.236°、MAD 0.240°；`post_err` +0.268°/0.237°。
- 首个 post 持续异常帧：**26.545（onset+0.228 s）**：pre_err −0.359°（已被前一帧更新拉低）、post_err −0.641°、`d_yaw −0.282°`、effect 406、残差绝对均值 0.049 m。
- 首秒（onset..+1，10 帧）：Σ`d_yaw` **−2.92°**；mean pre_err −1.296°、post_err −1.589°；effect 均值 400、残差绝对均值 0.050 m。
- +1..+3 s（20 帧）：Σ`d_yaw` −1.81°；mean pre −3.69°、post −3.78°；effect 均值 299。
- **离线复演**：从上一扫描 `post` 出发，用同一 IMU 样本的平均角速度/指数映射积分到当前扫描，与 `pre` 的逐扫描差：转窗 −0.02..−0.22°（21 个样本/扫描；全跑中位口径 −0.008..+0.058°）⇒ `pre` 与 IMU 一致，更新前不存在“少转”的传播错误。
- 因此 `pre` 的累计误差 = 之前各帧更新修正的继承；`post` 的误差由更新负修正持续累积。更新是起点，预测与 IMU 输入无责。

## 4. 决定的修复对象与下一步

- **修复层级判定：匹配（scan-to-map measurement），不是 IMU 预测，也不是滤波器预测传播；deskew 开关本身亦非充分判别。**
- **匹配内部仍有两候选**（见 §0）：(a) 扫描时间基线/去畸变；(b) 地图对应/几何。
- **区分二者的一项最小 A/B（属第三方行为变更，须先核准）**：在同一诊断代际增加默认关闭的 `mapping/snapshot_scan`（true 时 `lidar_end_time_=lidar_bag_time_`、deskew no-op），仅在 `/tmp` 仿真配置开启，4.85 m 同条件跑一次；用本 probe 看 onset..+1 的 Σ`d_yaw`：
  - 若 Σ`d_yaw` 回落到 |≤0.5°| 量级 ⇒ (a) 时间基线/deskew 为主，按此修复并做三轮 Stage A；
  - 若仍显著为负 ⇒ (b) 地图对应/几何为主，转去检查对应一致性/加权与地图更新。
  未核准前不改默认行为；生产默认 `update_probe_en=false`。
- 未取得量：匹配残差的**旋转分量/innovation 方向**（仅记残差长度）；若要直接分离“时间基线 vs 地图形状”，需在更新内部记录 `H` 的旋转块或残差符号分布（下一卡按需扩展，仍默认关闭）。

## 5. 复现入口

```bash
# 构建（r5-builder；与 4806aadd 同环境）
python3 -B scripts/build/target_workspace.py build --target x86_sim --install \
  --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 \
  --environment-sha256 3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86

# 原 4.85 m 跑（会写入 update_probe.jsonl；diag 只在 /tmp 副本打开 probe）
NAV_INSTALL_PREFIX=<59a89280…>/install LIO_IMU_OUT=<run> STATE_DUMP=<run>/faster_lio_state.jsonl \
CLOUD_OUT=<run>/cloud UPDATE_OUT=<run>/update_probe.jsonl LIO_IMU_DURATION=420 \
DIAG_SCRIPT=/opt/ros1-slam/scripts/verify/lio_t54_update_diag.sh \
bash scripts/verify/lio_stagea_imu_run.sh

# 分析
python3 scripts/verify/lio_t54_update_analysis.py --run <run> --out <run>/analysis
```

- 证据：`evidence_update_probe/{build.log,build.rc,identity.json,install.ready.json,generation_identity.txt,libfaster_lio.sha256}`；`evidence_lio_turnwindow/t54_4p85/run1/{update_probe.jsonl,odom,gt,imu,cmd,tf_static,faster_lio_state}.jsonl`、`cloud/`、`analysis/`、`roslogs/`（mapping/gazebo + data_sha256 + code_ref）、`console.out`。
- 代码：`scripts/verify/lio_t54_update_diag.sh`、`lio_t54_update_analysis.py`；vendored 改动两文件（见 §1）。

## 6. 边界与未决

- 观测只读、默认关闭；生产行为不变（默认代际仍 4806aadd；本跑只在诊断代际开启）。
- 单跑（4.85 m）用于复现与直接观测；跨跑一致性由 T-52/T-53 承担。A④ 仅作 smoke 结果，不作稳定门。
- 快照时间基线是**当前最有证据的修复候选**，但“更新内部残差方向”未直接记录；若核准修复，先以本 probe 的 `d_yaw` 归零作为第一验收，再跑三轮 Stage A。
- S3 直行 0.180 m 偏差继续挂账；M2 未启动；`run8_diag/scan.log` 未动。