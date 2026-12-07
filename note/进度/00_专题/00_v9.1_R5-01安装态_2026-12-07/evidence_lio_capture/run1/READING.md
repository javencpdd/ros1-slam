# T-20261208-20 · LIO 卡 A 缺件纯采集（run1）

- 时间：2026-12-08 05:02–05:05 CST（容器 `ros1-slam-sim`，Xvfb :99）。
- 提交基线：`68402a3d924d1c7edc646d1ee728693d4e0c43d6`（工作区含本卡未提交脚本）。
- 安装代际：`2d8b27008d635c2a941948f2bcb25ad4a27b3c098ca160e05526111f329ebf43`，
  identity `483169f2cf744c319920c282aa15eb147f0cd609d2827b078dc4b2d495fa1d91`。
- 正式安装件 sha256（`install_identity.txt`）：
  `run_mapping_online` `8e5b0316…`、`liblite3_planar_drive.so` `dfb90423…`、
  `faster_lio_outdoor.yaml` `b7caf5bd…`、`mid360-real-centr.csv` `aa486c66…553`。
- 入口：`bash docker/sim.sh smoke stageA`，`NAV_INSTALL_PREFIX=<gen>/install`，
  `M2_SMOKE_HOOK=/opt/ros1-slam/scripts/verify/lio_capture_hook.sh`。
- 采集脚本：`scripts/verify/lio_sensor_capture.py`（只订阅，不发命令、不改 LIO/launch/阈值）。

## 1. Stage A 同轮读数（`stagea_console.out`、`raw_logs/`）

- `MODE=install`；四个 rospack 包全部落代际安装 share；`rc=1`。
- 三相位 out/turn/back 全 done；`SUMMARY marks pass=10 fail=1`。
- A0 RTF 0.432；A① 9.7 Hz；A② 199.9 Hz；A③ GT drift 0.488 m；A④ `fly_ratio=0.1118`。
- `SMOKE_LIO lio_loop=93.736 gt_loop=0.488 lio_gt_delta=93.248 samples=231`。
- 唯一 FAIL 仍是 A④；本采集不改变该轮判定。

## 2. A1：`/Odometry` 初始姿态

- `odom_first.json`：stamp 15.339，frame `camera_init`，
  q=(0.000834, -0.000659, 0.000266, 0.999999)，
  RPY = **(0.096°, -0.076°, 0.030°)**。
- 前 1 s 9 个样本：roll ∈ [0.006, 0.307]°，pitch ∈ [-0.223, -0.030]°，yaw ∈ [-0.302, 0.038]°。
- 静态边实测（`tf_static.json`）：`base_link←rslidar` p=(0,0,0.34)、pitch **+15.000°**；
  `map←camera_init` p=(0,0,0.45)、pitch **+15.000°**。
- 判读：LIO 初始 body 姿态在 `camera_init` 中≈单位阵 ⇒ `camera_init` 是首帧 body 系，
  而 body（`rslidar`）相对 `base_link` 确有 +15° 俯仰；`map←camera_init` 的 +15° 与这条
  静态边同向同量，是必要的坐标对齐，不是重复施加。
- 采集在 `/cloud_registered` 就绪后挂入，可能晚于 LIO 最初几帧；但机器人此时仍在原点附近，
  前 1 s 姿态稳定在单位阵附近，足以判定初始姿态不是 15° 水平系。

## 3. A4：raw `/rslidar_points` 经 GT 配准到 map 后的 `|z|>10 m`

- 逐帧原件：`raw_frames.jsonl`；逐帧 CSV：`analysis/a4_frames.csv`。
- 284 帧、1,782,894 点，**0 点** `|z|>10 m`，总比例 **0.000000**；
  运动窗（out/turn/back）1,492,760 点，同样 **0 点**。
- 分相位：

| 相位 | 帧 | 点 | `|z|>10` | 比例 |
| --- | ---: | ---: | ---: | ---: |
| out | 94 | 614,384 | 0 | 0.000000 |
| turn | 53 | 332,076 | 0 | 0.000000 |
| back | 84 | 546,300 | 0 | 0.000000 |
| post | 53 | 290,134 | 0 | 0.000000 |

- `/rslidar_points` 是 `sim_adapter.repack_cloud` 的输出（`min_range=0.1`、地下 `zcut`），
  也是 faster_lio 实际消费的输入；它不做高 z 截断，`|z|>10` 计数不受这两个过滤影响。
- 配准方法：`/rslidar_points`（frame `rslidar`）→ `base_link`（静态边 p=(0,0,0.34)、pitch 15°）
  → `odom`（`/sim/odom_gt`，`odom←base_link`）→ `map`（`map←odom` 单位）。
  284 帧全部 `map_error=null`；GT 时差 `gt_age ∈ [-0.203, -0.042] s`
  （最近 GT 比扫描时间戳超前 42–203 ms，运动 0.3 m/s 量级对应 ≤6 cm 平移误差，
  不影响 `|z|>10 m` 的计数结论）。
- 判读：**输入原始扫描在 map 系没有成片野值**。同一轮 A④ 的 11.18% 来自
  `/cloud_registered`（LIO 配准后的输出云），是位姿发散后点云被错误位姿变换的结果，
  不能当作输入野值证据。

## 4. A2/A3（同一采集轨迹复核）

- `analysis/lio_cause.json`：283 个对齐样本（15.438–44.667 s），末端误差 218.561 m。
- 未加锚点旋转时首达 0.15 m：**16.671 s**，误差 0.1546 m，分量 (-0.0158, +0.0059, **+0.1537**)，
  z 占 99.4%；这是 `camera_init` 与 map 的 15° 帧差投影。
- 按实际 +15° 锚点旋转后，首达 0.15 m 推迟到 **25.863 s**（turn 相位 25.068 s 起，
  即转向前约 0.8 s），101/283 样本 ≤0.15 m；0° 仅 11/283、-15° 仅 6/283。
- 起步段 dz/水平位移：中位 **0.2523**、std 0.032、符号变化 1 次（接近 sin15°=0.259 的量级，
  但仍不能单独解释全程发散）。
- 离线换锚点：pitch 0° / +15° / -15° / A1-Kabsch 四种，末端均 218.5 m 量级，
  无一种让全程 ≤0.15 m。锚点不是单独充分病因。

## 5. 结论（卡 A 四选一）

**`(c) 锚点与输入都正常，病因在 LIO 内部（重力、零偏、协方差等）。`**

支持读数：

1. A1：初始姿态≈单位阵，`camera_init` 确为首帧 body 系；15° 锚点与 `base_link←rslidar`
   的 15° 静态俯仰一致，未重复施加。
2. A4：raw 输入 0/1,782,894 点超限，四个相位全 0；输入野值假设被否。
3. A3：四种锚点重算均发散到 218 m 量级，换锚点不能救回轨迹。
4. 同轮 A② IMU 199.9 Hz、A③ GT drift 0.488 m 正常，A④ 只在 LIO 输出云上恶化。

**边界**：一次采集、单场景；A4 只落逐帧计数与超限点，未保存全量 raw 点云（超限集为空，
`raw_fly/` 为空目录）；结论只覆盖本安装代际与本条仿真链，不写成真机能力或安全许可。
卡 B 未开，不改 LIO/launch/阈值。

## 6. 退净与完整性

- Stage A 退净：四口零新增监听、本跑派生零残留（`teardown.txt`、`raw_logs/exitclean.A.txt`）。
- 采集进程在 Stage A 收尾时收到清理信号，`meta.json` 记 284 帧、68.1 s、phase_end=post；
  out/turn/back/post 四相位均已覆盖，无运动窗丢失。
- 全目录 26 件 sha256 见 `sha256sums.txt`。

## 7. 复跑命令（需另行授权，本次只采一次）

```bash
GEN=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/2d8b2700.../install
docker exec -e NAV_INSTALL_PREFIX="$GEN" \
  -e M2_SMOKE_HOOK=/opt/ros1-slam/scripts/verify/lio_capture_hook.sh \
  -e LIO_CAPTURE_OUT=/opt/ros1-slam/note/.../evidence_lio_capture/run1 \
  -e LIO_CAPTURE_DURATION=180 \
  ros1-slam-sim bash -lc 'cd /opt/ros1-slam && bash docker/sim.sh smoke stageA'
python3 scripts/verify/lio_cause_analysis.py \
  --capture note/.../evidence_lio_capture/run1 \
  --out note/.../evidence_lio_capture/run1/analysis
```