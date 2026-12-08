# T-20261208-54 · Faster-LIO 更新前/后观测（默认关闭）与 4.85 m 复现

- 卡：`.ai/tasks/T-20261208-54.md`｜负责人 `qoder`｜代次 1｜基线 `09585d88`（T-53 收口后）
- 性质：第三方例外第 4 例——**只读、默认关闭**的更新前/后观测；不改预测/匹配/更新算法与阈值
- 代际：`59a89280aa6c7f200f9bfb3b6e3467a82394ec7eedac8df0e6d2617f1ba2b9ef`（identity `d31602bc…`，`libfaster_lio.so` `00122855…`；与 4806aadd 相比只多本观测）
- 跑次：原 4.85 m Stage A 一次（`evidence_lio_turnwindow/t54_4p85/run1/`），异常复现

## 0. 结论

**直接观测确认：转向起始的航向亏损来自“扫描-地图测量更新”，不是 IMU 预测传播。**
- 更新前状态 `pre` 与用同一 IMU 流按滤波器相同积分（平均角速度/指数映射，从上一更新后状态起）离线复演的差 **≤0.22°/扫描**；说明 `pre` 就是 IMU 一致的外推。
- 逐扫描更新修正 `d_yaw = post − pre` 在转向起始连续为负：26.36→26.76 s 五帧合计 **−2.26°**；onset..+1 s 合计 **−2.92°**（10 帧，effect 均值 400、残差绝对均值 0.050 m）。发布（post）航向误差由这些负修正累积而成。
- IMU 输入与预测窗口干净：每扫描 14–23 个 IMU 样本（本跑转窗 18–23）、末端距扫描结束 2–5 ms；`gyro−GT` 在首秒 −0.227°（cmd→onset −0.01°、+1..+3 −0.09°）；离线复演与 `pre` 一致。
- 与 T-52 的“更新侧”结论一致，但这次是**更新前/后直接证据**；T-52 靠 gyro 积分外推的推断被证实。
- **仍不能从本观测分离更新内部的具体偏差源**（匹配残差的旋转分量未记录）；但三个外部事实共同指向**扫描时间基线（快照被当作 0.08–0.1 s 扫掠）**：① 首秒修正为负且随转速出现，deskew 开/关两代际都出现（2d8b2700 对照 −3.04/−2.69°）；② 2.4 m 转向点使首秒亏损放大 3.6–5.6×（地图/几何调制）；③ 快照云被放到 `header+0.08~0.1 s` 的状态上匹配，旋转期等效“云落后状态 ~2.7°”。

## 1. 观测扩展（第四例外）

- 参数（默认关闭）：`debug/update_probe_en=false`、`debug/update_probe_path`。
- 每扫描一条 JSONL：`stamp`、`pre_pos/pre_q/pre_yaw`、`post_pos/post_q/post_yaw`、`d_yaw`、`d_pos`、`effect_feat_num_`、`res_n`、`res_mean`、`res_abs_mean`。
- 代码：`laser_mapping.h` +7 行、`laser_mapping.cc` +53 行，**0 删除**；不触碰预测/匹配/更新/阈值/launch/判据。
- 改前/改后 sha256（已登记 `note/04` 第四例外）：
  - `.h` `008a47ba…` → `9d39b938…`
  - `.cc` `f7fa5c25…` → `22fb6d72…`
- 生产默认 `update_probe_en=false`，行为与 4806aadd 相同（本跑只在 `/tmp` mapping 副本打开）。

## 2. 代际与复现

- 构建：`scripts/build/target_workspace.py build --target x86_sim --install --abi x86_64 --environment-sha256 3ea6015f…`（r5-builder），build_key `59a89280…`，`install.ready.json` identity `d31602bc…`，rc=0（`build.log`/`build.rc`）。
- 跑：`NAV_INSTALL_PREFIX=…59a89280…/install`，`DIAG_SCRIPT=scripts/verify/lio_t54_update_diag.sh`，`UPDATE_OUT=<run>/update_probe.jsonl`；限幅 1.0/1.0，state dump 与点云探针同 T-52。
- 异常复现：`SMOKE_LIO lio_loop=53.556 m gt_loop=0.874 lio_gt_delta=52.682`；A③ 0.874 FAIL、A④ **0.0881 FAIL**；`SUMMARY pass=9 fail=2`。
- probe：441 条（与 441 次扫描一一对应）；启动行 `[update-probe] enabled -> …`；每扫描 effect 234–416、残差绝对均值 ~0.05 m。

## 3. 更新前/后分解（`analysis/update_analysis.json`、`update_turn.csv`）

- 零点：GT yaw rate>0.05 连续 2 帧 → `gt_onset=26.317`（cmd 26.240）。
- baseline（转前 3 s）：`pre_err` 中位 +0.236°、MAD 0.240°；`post_err` +0.268°/0.237°。
- 首个 post 持续异常帧：**26.545（onset+0.228 s）**：pre_err −0.359°（已被前一帧更新拉低）、post_err −0.641°、`d_yaw −0.282°`、effect 406、残差绝对均值 0.049 m。
- 首秒（onset..+1，10 帧）：Σ`d_yaw` **−2.92°**；mean pre_err −1.296°、post_err −1.589°；effect 均值 400、残差绝对均值 0.050 m。
- +1..+3 s（20 帧）：Σ`d_yaw` −1.81°；mean pre −3.69°、post −3.78°；effect 均值 299。
- **离线复演**：从上一扫描 `post` 出发，用同一 IMU 样本的平均角速度/指数映射积分到当前扫描，与 `pre` 的逐扫描差 −0.02..−0.22°（21 个样本/扫描）⇒ `pre` 与 IMU 一致，更新前不存在“少转”的传播错误。
- 因此 `pre` 的累计误差 = 之前各帧更新修正的继承；`post` 的误差由更新负修正持续累积。更新是起点，预测与 IMU 输入无责。

## 4. 决定的修复对象与下一步

- **修复对象：扫描-地图测量更新的输入时间基线**（不是 IMU 预测、不是 deskew 开关本身）。
- 具体候选：仿真云是 `header` 时刻的**快照**，而 Faster-LIO 按“扫掠”把 `lidar_end_time_` 推到 `header+t_max`（本跑 t_max 0.071–0.100 s）或 `header+mean_scantime`（time=0 回退 0.1 s）。旋转期匹配的是“云在 t、状态在 t+0.08~0.1”的组合，更新把状态转角拉回。
- **建议最小修复（属第三方行为变更，须先核准）**：给 faster_lio 增加默认关闭的 `mapping/snapshot_scan`（true 时 `lidar_end_time_=lidar_bag_time_`，deskew 视为 no-op），仅在仿真 yaml 开启；A/B 用本 probe：`d_yaw` 在转向首秒应回落到 |≤0.2°/扫描|，pre/post 均贴 GT；再按 4.85 m 连续三轮 A④<1% 且 LIO 轨迹与 GT 一致验收。
- 备选（无第三方改动）：仿真端产生真实扫掠时间（当前插件按点序号合成 offset，非真实采样），或调整 header 使 `header+t_max` 等于快照时刻；但这会改动仿真时间语义，需同步 IMU/判据，风险更大。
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

- 证据：`evidence_update_probe/{build.log,build.rc,identity.json,install.ready.json,generation_identity.txt,libfaster_lio.sha256}`；`evidence_lio_turnwindow/t54_4p85/run1/{update_probe.jsonl,odom,gt,imu,cmd,tf_static,faster_lio_state}.jsonl`、`cloud/`、`analysis/`、`roslogs/`（mapping/gazebo + data_sha256）、`console.out`。
- 代码：`scripts/verify/lio_t54_update_diag.sh`、`lio_t54_update_analysis.py`；vendored 改动两文件（见 §1）。

## 6. 边界与未决

- 观测只读、默认关闭；生产行为不变（默认代际仍 4806aadd；本跑只在诊断代际开启）。
- 单跑（4.85 m）用于复现与直接观测；跨跑一致性由 T-52/T-53 承担。A④ 仅作 smoke 结果，不作稳定门。
- 快照时间基线是**当前最有证据的修复候选**，但“更新内部残差方向”未直接记录；若核准修复，先以本 probe 的 `d_yaw` 归零作为第一验收，再跑三轮 Stage A。
- S3 直行 0.180 m 偏差继续挂账；M2 未启动；`run8_diag/scan.log` 未动。