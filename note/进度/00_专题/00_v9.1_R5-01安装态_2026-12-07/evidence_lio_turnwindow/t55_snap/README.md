# T-20261208-55 · 快照时间基线 A/B：`/rslidar_points.time` 清零 relay（诊断）

- 卡：`.ai/tasks/T-20261208-55.md`｜负责人 `qoder`｜代次 1
- 目的：分离 T-54 匹配内部两候选——(a) 时间基线/deskew（快照被当扫掠）与 (b) 扫描-地图对应/几何
- 方法：只读 relay 把逐点 `time` 清零后转发到 `/rslidar_points_snap`（header/frame/点原样）；`/tmp` mapping 副本以 `common/lid_topic` 消费；同诊断代际 `59a89280`、同 4.85 m 轨迹、限幅 1.0/1.0、update probe 开
- 基线：T-54 `t54_4p85/run1`（time 非零、deskew 有效）

## 0. 结论

**清零逐点时间（deskew 关、`lidar_end_time_=header`）只把首秒更新侧负修正从 −2.92° 降到 −2.06°（约 29%），大部分偏差仍在 ⇒ 候选 (b) 扫描-地图对应/几何为主，(a) 时间基线/deskew 为次。**

- 首秒 Σ`d_yaw`（onset..+1，q 基复算）：基线 **−2.92°**（effect 400、残差绝对均值 0.050）→ 快照 **−2.06°**（effect 397、残差绝对均值 0.044）。
- 首个 post 异常：基线 26.545（onset+0.228 s，d_yaw −0.282、effect 406）；快照 26.986（onset+0.354 s，d_yaw −0.358、effect 418）。
- 仍发散：`lio_loop=54.195 m`（基线 53.556）、A③ 0.613、A④ **0.3112**（基线 0.0881；deskew 关使飞点率反而更差）——**清零时间不是修复**。
- IMU/预测侧未变：gyro−GT 首秒量级不变；relay 不改 header（cloud 探针见 t_max 全 0、header 间隔中位 ~0.1 s）。

## 1. 单变量核验（relay）

| 项 | 读数 |
|---|---|
| 输入/输出 | 468 帧；输入 time 非零点 **2,788,696**；输出 time 非零点 **0**；header/frame/width/fields/点未改（逐帧 relay.jsonl） |
| 帧间隔 | header 最大间隔 0.214 s（3 处 >0.15 s，与基线同量级） |
| cloud 探针（relayed） | 468 帧，`t_min=t_max=0.0`，`t_nonzero=0` 468/468 |
| mapping 配置 | `/tmp` 副本 `common/lid_topic=/rslidar_points_snap`；`update_probe_en=true`；生产 launch/adapter/vendored 未改 |

## 2. 与 T-54 基线对照（同 onset 口径）

| 指标 | 基线（T-54，time 非零） | 快照（T-55，time=0） | 差 |
|---|---:|---:|---:|
| onset (GT 0.05 rad/s) | 26.317 | 26.632 | 跑间相位差 ~0.3 s |
| 首秒 Σ`d_yaw` (onset..+1) | **−2.92°** | **−2.06°** | +0.86°（约 29% 改善） |
| 首秒 mean pre/post err | −1.30 / −1.59 | −0.68 / −0.88 | 同步减小 |
| 首个 post 异常 | +0.228 s，d −0.282，eff 406 | +0.354 s，d −0.358，eff 418 | 更晚、单帧更大 |
| effect 均值（首秒） | 400 | 397 | 健康 |
| 残差绝对均值（首秒） | 0.050 m | 0.044 m | 健康 |
| +1..+3 Σ`d_yaw` | −1.81° | −1.01° | 同样减小约 44% |
| `lio_loop` / A④ | 53.556 m / 0.0881 | 54.195 m / 0.3112 | 仍发散；A④ 更差 |

## 3. 判定与下一步

- **(a) 时间基线/deskew：次要贡献**。清零后首秒/后段负修正均减小（29%/44%），说明“快照当扫掠”确有一部分影响；但清零并没有把 `d_yaw` 归零，且飞点率变差，不能作为修复。
- **(b) 扫描-地图对应/几何：主要贡献**。在无 deskew、end=header、effect 397、残差 ~0.044 m 的健康匹配下，更新仍持续施加 −0.2°/扫描量级的负航向修正；结合 T-53 的 2.4 m 放大与 T-54 斜率检验（slope≪1、率无关负截距），主因落在对应关系/地图几何。
- **下一步（需裁定，属行为/调参边界）**：对“匹配/对应”做一项单机制 A/B。候选最小项：
  1. 地图体素/平面阈值（`filter_size_map` / `esti_plane_threshold`）单变量 A/B，看首秒 Σ`d_yaw` 是否随对应尺度改变；
  2. 增加默认关闭的对应统计观测（法向分布/权重/残差符号），定位“哪些对应把航向拉低”。
  两者分别属“LIO 调参”与“vendored 观测扩展”，按规则须先核准；**本卡不实施**。
- 复验口径（修后）：同一 update probe 下 `Σd_yaw(onset..+1)` 回落（|≤0.5°|）且 pre/post 贴 GT；再 4.85 m 三轮 A④<1% 且 LIO 轨迹与 GT 一致；2.4 m 仅诊断。

## 4. 复现入口

```bash
# 单跑：诊断代际 59a89280 + relay + update probe
NAV_INSTALL_PREFIX=<59a89280…>/install LIO_IMU_OUT=<run> STATE_DUMP=<run>/faster_lio_state.jsonl \
CLOUD_OUT=<run>/cloud UPDATE_OUT=<run>/update_probe.jsonl RELAY_LOG=<run>/relay/relay.jsonl \
LIO_IMU_DURATION=420 DIAG_SCRIPT=/opt/ros1-slam/scripts/verify/lio_t55_snapshot_diag.sh \
bash scripts/verify/lio_stagea_imu_run.sh

# 分析（同 T-54）
python3 scripts/verify/lio_t54_update_analysis.py --run <run> --out <run>/analysis
```

- 证据：`run1/{update_probe.jsonl,odom,gt,imu,cmd,tf_static,faster_lio_state}.jsonl`、`run1/cloud/`（relayed，t=0 468/468）、`run1/relay/`（relay.jsonl、relay_meta、relay.log）、`run1/analysis/`、`run1/roslogs/`（mapping/gazebo + data_sha256 + code_ref）、`console.out`。
- 工装：`scripts/verify/cloud_time_zero_relay.py`、`lio_t55_snapshot_diag.sh`；`lio_t52_cloud_probe.py` 新增 `--topic`（默认不变）。

## 5. 边界

- 纯诊断：relay 只清 time 字段；生产 launch/adapter/vendored/判据未改；默认代际仍 `4806aadd`/`59a89280`（probe 默认关）。
- 单跑 A/B（基线 T-54、快照 T-55 各一次）；跑间相位差 ~0.3 s，已用 onset 相对量比较；relay 增一跳，header 不变。
- 清零时间使 deskew 关闭、飞点率变差（A④ 0.3112），故它不是修复候选，只用于分离机制。
- S3 直行 0.180 m 挂账；M2 未启动；`run8_diag/scan.log` 未动。