# LIO 开阔场景对照（方案 3，2026-12-08）

- 任务：`T-20261208-05`；安装代际 `ee805c11…`（identity `fb36267d…`）。
- 目的：保持同一 LIO 二进制/配置、插件、外参、CSV 与 Stage A 驱动，只把场景从
  `m1_world` 换成 12×12 m 无箱开阔房（四墙距原点 6 m，地面/物理同 `m1_world`）。
- 场景件：`worlds/m1_open_5m.world`（新增验证夹具；默认 `m1_world` 行为不变；
  sha256 `e866c467…`）。夹具未随安装分发，运行以源码树绝对路径传入。
- 透传：`m2_smoke.sh` 新增 `M2_WORLD` 可选参数，仅转给
  `m2_gazebo.launch world:=…`，默认路径不变。

## 1. 两跑读数

| 跑 | rc | A0 RTF | A① | A② | A③ GT drift | A④ 飞点 | LIO loop | 三相位 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| open-1 | 1 | 0.453 | 10.0 Hz | 200 Hz | 0.487 | **0.0973** | 109.068 m | done |
| open-2 | 1 | 0.456 | 9.8 Hz | 200 Hz | 0.487 | **0.1009** | 134.160 m | done |

- 世界确已切换：`raw_run2/gazeboA.log` 的 gzserver 命令为
  `…/worlds/m1_open_5m.world`；`raw_run1` 由 console 的
  `[m2] stageA world=…` 行、运行时 world sha `e866c467…` 与 harness sha
  共同指认（该跑未把 gzserver cmd 落进 gazeboA.log）。
- 两跑均 A0–A③ PASS、A④ FAIL，与 `m1_world` 的 33.19% 相比飞点率下降，
  但**未归零**，LIO 相对位移仍 109/134 m。

## 2. 逐相位（录制器，open-1 / open-2）

| 相位 | 飞点率 open-1 | 飞点率 open-2 |
| --- | --- | --- |
| out | 0.0% | 0.0% |
| turn | 0.0% | 0.0% |
| back | 29.5% | 31.2% |
| post | 100.0% | 100.0% |

- 与 `m1_world` 同型：out/turn 干净，back 末段起爆发，post 整云全飞；
  飞点仍远离真值几何：ground 采样随 world 尺寸扩展到 12×12（38,985 点），
  两跑飞点对真值 **>2 m 占比 1.0**，NN 中位 144.8/146.4 m
  （back 69.0/97.3 m，post 196.6/177.6 m）。
- 对照口径：`m1_world` 带录制单跑 A④ 33.19%，无录制基线 2.23%/10.23%；
  两场景的 back/post 幅度不同（8.47%→29.5%/31.2%，95.47%→100%），
  只沿用“后段爆发、out/turn 干净”的同型判断，不把绝对值互算。
- 录制器相位分母（约 4.5 Hz、queue_size=5）与 A④ 全帧分母不同；
  不得把 A④ 的 9.73% 与相位的 100% 当同一分母。
- 结论：**开阔场景未消除发散**。按方案 3 判据，“仍飞点 ⇒ 变量在插件/LIO
  输入链”，不是长走廊障碍几何单独导致；场景几何从主因中排除。

## 3. 边界

- 本对照不调整 LIO 参数、阈值、外参或 CSV；只换 world。
- 开阔房无箱、四墙可见；若认为“开阔”本身导致特征不足，仍属输入/场景交互，
  但已排除 `m1_world` 箱体布局是必要条件。
- 仿真结果不构成真机许可。
- 下一候选：方案 2（CSV/量程复核）或方案 4（位姿/时戳断言），待裁定。

## 4. 文件

- `run1/`、`run2/`：`fly/*.npy`（飞点，map 系）、`frames.jsonl`、
  `poses.jsonl`、`cmd.jsonl`、`tf_static.json`、`meta.json`；**未存原始全量点云**，
  录制器约 4.5 Hz、`queue_size=5`。
- `raw_run1/`、`raw_run2/`：Gazebo/LIO 原始日志。
- `run1_console.out`、`run2_console.out`：完整控制台与退净记录。
- `attribution.json`、`attribution_run2.json`：逐相位/真值 NN 读数。