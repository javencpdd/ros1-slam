# T-20261209-12 · 离线回放等价性与逐点去畸变开关单变量验证（诊断）

> 2026-12-09。诊断卡，非晋级卡：不改生产、不改判据、不改代际；只 commit 不 push。
> 结论一句话：**回放链数据面等价已证（同一二进制、同一参数、直道 ≤0.08 m），但实跑的后段发散不能从 bag 复现；按卡内判定第三支——仿真 bag 只能做跨算法初筛，不能作 faster_lio 验证判据。A/B 按门停止，未跑。**
> 后续（2026-12-09，T-20261209-13）：本目录 §0 的外参实载缺陷已修（m1/m2_mapping.launch 改 `<rosparam>` 列表），
> 新代际 `05314210…` 的安装态基线重跑见 `../evidence_extrinsic_fix/`；本目录读数保留为修复前证据，不回改。

## 0. 先说根因：仿真外参实载是未定义值（新发现，生产隐患）

仓内 `m2_mapping.launch` 用

```xml
<param name="mapping/extrinsic_R" value="[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]"/>
<param name="mapping/extrinsic_T" value="[0.0, 0.0, 0.0]"/>
```

设零外参。roslaunch 的 `type="auto"`（`roslaunch/loader.py:58-103`）对列表字面量**不做 YAML 解析，原样存成字符串**。实测参数服务器：

```
/mapping/extrinsic_R: '[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]'   (str)
/mapping/extrinsic_T: '[0.0, 0.0, 0.0]'                                  (str)
```

节点侧 `laser_mapping.cc:95-96` 用 `nh.param<std::vector<double>>(..., std::vector<double>())`，
字符串转 `vector<double>` 失败 ⇒ 回退空 vector ⇒ `common_lib.h:40-43 MatFromArray` 对空
vector 做 `v[0..8]` 越界读 ⇒ **外参是进程堆残留的未定义值**：

```
[diag] extrinsic extrinT_size=0 extrinR_size=0 T=(3.000000,0.000000,0.000000)
       R=(9.0000,0.0000,0.0000,0.0000,5.1e152,1.1e303,0.0000,0.0000,6.0e154)
```

后果：逐点去畸变把 2761 个点全算成非有限值 → 体素降采样塌成 1 点 →
`Too few points, skip this scan!` ×300、零条 `[ mapping ]` 行（R0/R1）。**安装代际原装二进制
与仓外编译件表现完全一致**（R1 证明这不是仓外构建的问题）。

该值取决于启动时刻的堆布局，因此**同一 launch 配置下"稳定"、不同参数组合下会变**：
实跑（带 `debug/state_dump_*` 等额外参数）恰好落在"能跑"的一侧。
已有历史证据（`evidence_deskew/A1`、`evidence_extrinsic/pilot_A1`、`evidence_geom/run3`
的探针 `meta.json`）都记录了同样的字符串类型——说明历史 sim 跑的 LIO 外参一直是未定义值。
本次回放工装的做法：**只在 /tmp launch 副本**里把这两行改成 `<rosparam>` YAML 块（语义不变：
R=I、T=0），仓内 launch 一字未动；`launch.diff` 逐跑留档。

外参对本卡指标的影响是实打实的（见 §3）：R3（工厂外参 T=[-0.011,-0.02329,0.04412]）
相对 R2（T=0）把首秒欠转从 **1.265° 抬到 2.451°**——4.4 cm 的外参差就足以让"欠转"读数翻倍。
所以**实跑记录的 1.491° 本身不是可复现的判据值**，除非先在实跑侧把外参钉死（不在本卡作用域）。

## 1. 工装

- 脚本：`scripts/verify/lio_offline_bag_deskew_replay.sh`（单跑）、`..._extract.py`（录包→jsonl）、
  `lio_t54_update_analysis.py`（复用 T-54 口径）、`..._summary.py`（等价性门 + 汇总）。
- 独立 master：`127.0.0.1:11321`（容器基础环境带 11311/11313，必须显式钉端口）。
- 播放：`rosbag play <bag> --clock --hz 1000 -r 0.5 -d 1 --queue 1000 --wait-for-subscribers --topics /rslidar_points /livox/imu /sim/odom_gt`。
  `/clock` **不在** `--topics` 里（只由 play 自己发），排除重复时钟。
- 录制：`/Odometry /cloud_registered /sim/odom_gt`；控制台整段落盘 `console.out`。
- 环境两份后端：
  - `BACKEND=gen`：安装代际原装二进制 `b4dec08e…/install/lib/libfaster_lio.so`
    （即实跑同一枚，控制台行号 `laser_mapping.cc:311/374` 与实跑一致）。
  - `BACKEND=outrepo`：仓外 `/tmp/outrepo_ws` 编译件，源码与仓库逐字节一致、**唯一差异**
    是 `include/imu_processing.hpp` 的 `DESKEW_EN` 开关（lib sha256 `6aa5b38f…`；
    源码核对见各跑 `preflight.txt`）。
- 收尾：`exitclean.txt` 记录端口零监听、零残留进程（每跑）。

## 2. 跑次与读数

`turn_raw.bag`（`evidence_turn_bag/run1`，303 帧云，15.692–46.004 s，72 MB，sha 见
`run1/turn_raw.bag.sha256`）。实跑（bag 来源）参考：`/Odometry` 302 帧，
首帧 (−0.060, −0.016, 0.017)@15.570、末帧 (−371.29, −53.62, −306.16)@46.252，
**loop=484.20 m（发散）**；GT loop 0.7269 m。

| 跑 | 后端 | 外参 | odom | Too few | downsamp min | loop (m) | under (°) | Σgn (°) | effect 窗均 | 残差 窗均 | 回执 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A1（旧尝试） | outrepo | 字符串→越界 | 0 | 299 | — | — | — | — | — | — | ENABLED |
| R0_outrepo_nopin | outrepo | 字符串→越界 | 0 | 300 | — | — | — | — | — | — | ENABLED ×301 |
| R1_gen_nopin | gen | 字符串→越界 | 0 | 300 | — | — | — | — | — | — | 无（原装） |
| R2_gen_zero | gen | 列表 R=I,T=0 | 299 | 0 | 307 | **0.716** | **1.265** | −0.634 | 421 | 0.0202 | 无（原装） |
| R3_gen_factory | gen | 列表 工厂 T | 300 | 0 | 308 | 0.759 | **2.451** | −0.744 | 417 | 0.0169 | 无（原装） |
| R4_outrepo_deskew1 | outrepo | 列表 R=I,T=0 | 299 | 0 | 307 | **0.715** | **1.261** | −0.555 | 416 | 0.0195 | ENABLED ×300 |

对照：**实跑 under=1.491°**（T-54 口径，onset+1 s，10 帧；`ref_t54/`）；
实跑同窗口 effect 均值 404.2、残差 0.0467。

等价性门（`summary_equiv_all.json`，E6 在原装后端不适用=N/A）：

| 跑 | E1 290–310 帧 | E2 无 Too few | E3 downsamp≥50 | E4 loop 几十~百米 | E5 under 1–3° | E6 回执 | E8 连续性 |
|---|---|---|---|---|---|---|---|
| R2_gen_zero | ✓ | ✓ | ✓ | ✗ (0.716) | ✓ | N/A | ✓ |
| R3_gen_factory | ✓ | ✓ | ✓ | ✗ (0.759) | ✓ | N/A | ✓ |
| R4_outrepo_deskew1 | ✓ | ✓ | ✓ | ✗ (0.715) | ✓ | ✓ | ✓ |

**唯一不过的是 E4**：回放 loop 0.715 m ≈ GT 0.727 m（轨迹贴 GT，健康），而实跑 odom loop
484.20 m（发散）。即 **bag 回放不复现实跑的后段发散**——这正是判定第三支的触发点。
（`loop.lio_loop_close_to_gt=true` 为诊断读数：回放轨迹本身没坏。）

## 3. 回放 vs 实跑：等价到什么程度

按 stamp 对齐（299 对，逐帧 `/Odometry` 对 bag 内实跑 `/Odometry`）：

| t (s) | 16.1 | 18.0 | 22.0 | 25.6 | 27.5 | 29.5 | 31.4 | 33.9 | 36.0 | 40.0 | 44.0 | 46.0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| \|Δpos\| (m) | 0.06 | 0.08 | 0.08 | 0.06 | 0.31 | 1.55 | 3.93 | 8.62 | 20.7 | 96.8 | 290.2 | 456.6 |

- **直道（16–25.6 s）两跑吻合 ≤0.08 m**，逐扫描 d_yaw 差均值 0.132°、effect 中位 372 vs 374
  ——数据面等价成立（同二进制、同参数、同云同时戳）。
- **转向窗（25.6–31.3 s，n=56）**：逐扫描 d_yaw 差均值 0.311°（max 0.837°）；实跑 effect
  从 ~27.7 s 起持续下滑（~313→186，回放稳定在 ~355–460），位置在 5.7 s 原地转里跑出 3.8 m 侧移。
- **后段（31.3–46 s）**：实跑彻底发散（effect 中位 161 vs 回放 515；odom 末帧 484 m 外），
  回放贴 GT 收在 0.72 m。发散**发生在欠转窗口（25.7–26.7 s）之后**，不污染 under 指标，
  但它决定了"实跑等价"不成立。

为什么复现不了（可证部分）：
1. bag 不含实跑的开头：实跑首帧 15.569，bag 首云 15.692、首 IMU 15.770 ⇒ 回放的 IMU 初始化窗
   （≈15.77–15.87）与实跑（≈15.57–15.68）不同、地图种子帧不同。faster_lio 在转向处的
   不稳定是分岔型行为：起点差一帧，实跑掉进发散支、回放留在收敛支。
2. 实跑外参是 §0 的越界未定义值（实跑那侧"稳定但未定义"）；回放侧是显式钉死的列表值。
   两者几何不可能逐位相等。
3. 已排除的工装嫌疑：重复 `/clock`（未播）、时间同步（同一消息时戳、同一二进制）、
   topic/订阅数（订阅门控 + 299 帧全处理）、预处理（in_num=原始/2、自遮挡盒回执与实跑逐字一致）、
   播放速率（节点只用消息时戳）。

## 4. 判定与边界

- 按卡内判定：**基线不等价（E4）→ 仿真 bag 只能做跨算法初筛，不能作 faster_lio 验证判据**；
  逐点去畸变 A/B 按"基线不等价就停止 A/B"未跑，本目录不含任何 A/B 结论。
- 附带的两个生产发现（不在本卡作用域，未改）：
  1. `m2_mapping.launch` 的零外参是字符串 → 节点越界读，实跑外参未定义（建议另开修卡：
     改 `<rosparam>` 或给节点加默认值/长度校验）。
  2. 由此，历史 sim 跑的"欠转/漂移"读数（含 1.491°）在钉死外参前都不具备跨轮可比性；
     外参敏感度实测：T=0 → 1.26°，工厂 T → 2.45°。
- 边界：`/cloud_registered` 只留逐帧点数/布局，不留点云本体；回放录包与工作区
  （`/tmp/offline_bag_deskew/*`、`/tmp/outrepo_ws`）为仓外诊断产物，不入仓；仓内 launch/
  world/阈值/生产配置/安装代际零改动。

## 5. 复现

容器内（`docker exec ros1-slam-sim bash -lc '...'`）：

```bash
cd /opt/ros1-slam
# 等价性参考（原装二进制 + 零外参）
RUN_NAME=R2 BACKEND=gen TOPIC_DIR=/opt/ros1-slam/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07 \
  bash scripts/verify/lio_offline_bag_deskew_replay.sh
# 工厂外参变体
RUN_NAME=R3 BACKEND=gen LAUNCH_ARGS="sim_extrinsic_zero:=false" ...（同上）
# A/B 用二进制基线（仓外，DESKEW_EN=1/0）
RUN_NAME=R4 BACKEND=outrepo DESKEW_EN=1 ...（同上）
# 抽取 + 分析 + 汇总
python3 scripts/verify/lio_offline_bag_deskew_extract.py \
  --replay-bag /tmp/offline_bag_deskew/R2/replay_out.bag \
  --src-bag <专题>/evidence_turn_bag/run1/turn_raw.bag --out <run_dir>
python3 scripts/verify/lio_t54_update_analysis.py --run <run_dir> --out <run_dir>/analysis
python3 scripts/verify/lio_offline_bag_deskew_summary.py \
  --run NAME=<run_dir> --ref <专题>/evidence_turn_bag/run1 --out summary.json
```

## 6. 目录

```
A1/                  旧尝试（同一外参字符串失败，已被 R0/R1 取代，原样保留含 play.out/run.rc）
ref_t54/             实跑参考（T-54 口径 update_analysis + update_turn.csv）
runs/R0_outrepo_nopin/     仓外诊断仪表二进制 + 字符串外参（含 [diag] 越界打印）
runs/R1_gen_nopin/         安装代际原装二进制 + 字符串外参（同塌缩）
runs/R2_gen_zero/          原装 + 零外参列表（等价性主证据）
runs/R3_gen_factory/       原装 + 工厂外参列表（外参敏感度）
runs/R4_outrepo_deskew1/   仓外二进制 DESKEW_EN=1 基线（A/B 门读数，A/B 未继续）
summary_equiv_all.json     五跑合并汇总（门 + 指标 + E7 诊断读数）
code_ref.txt               脚本绑定（commit + blob）
```

每跑目录：`console.out`、`params.txt`（含外参类型/长度实读）、`launch.diff`、`resolve.txt`
（实载库路径+sha）、`meta.json`、`run.log`、`preflight.txt`、`exitclean.txt`、`rosbag_info.txt`、
`replay_out.bag.sha256`、`topics.txt`；R2–R4 另有 `update_probe.jsonl`、`odom/gt/src_odom/cloud_meta.jsonl`、
`analysis/update_analysis.json`、`d_yaw_per_scan.csv`。