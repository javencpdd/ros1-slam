# `m2_est_chain_probe.py` 字段定义（schema `m2_est_chain_probe/2`）

本探针只读：订阅 EST、GT、原始 Odom、点云、IMU 与定位状态，运行结束后一次性
输出聚合 JSON 与逐帧 raw JSONL。GT 只用于事后按 `header.stamp` 配对统计，**不进
任何位姿**；探针不改阈值、不注入数据。

## 1. 运行口径

容器内链路（底座 + `lio_gate` + 定位适配器）起来后：

```bash
scripts/verify/m2_est_chain_probe.py --seconds 120 \
  --out /tmp/m2_est_chain_probe.json \
  --raw-out /tmp/m2_est_chain_probe.raw.jsonl
```

- `--seconds`：墙钟采集时长，从订阅建立后开始计。
- `--skip`：稳态窗口起点 = 首帧 EST 时间戳 + `skip` 秒（默认 5.0）。
- `--pair-tol`：EST↔GT、EST↔Odom 按 `header.stamp` 取最近，容差默认 0.02 s。
- 话题默认值见脚本 `DEFAULT_TOPICS`，可用同名参数覆盖。
- `--git-root` 不传时从脚本所在目录向上找 `.git`。

## 2. `identity`（运行身份）

| 字段 | 定义 |
| --- | --- |
| `schema` | 本文件对应的探针 schema 标识。 |
| `field_doc` | 字段定义文件路径（仓库相对）。 |
| `probe_script` | 探针脚本仓库相对路径（找不到 git 根时为绝对路径）。 |
| `probe_blob_sha256` | 运行时脚本文件字节的 sha256，用于绑定实际执行的代码。 |
| `probe_source` | 脚本绝对路径。 |
| `git_root` | 探测到的仓库根；无 git 时为 `null`。 |
| `git_commit` | 运行时 `git rev-parse HEAD`；不可用为 `null`。 |
| `git_dirty` | 仓库工作区是否有改动；不可用为 `null`。 |
| `git_status` | `git status --porcelain` 的分类计数（`entries`/`deleted`/`modified`/`untracked`/`other`），用于解释 `git_dirty` 的来源；不可用为 `null`。容器只挂载仓库部分子树时，未挂载的跟踪文件会记为 `deleted`、被 `.gitignore` 覆盖的挂载数据会记为 `untracked`，这两类都是环境裁剪，不是人为改动。 |
| `argv` | 完整命令行参数。 |
| `cwd` / `hostname` / `user` | 运行时工作目录、主机名、用户。 |
| `python` / `ros_distro` | Python 与 ROS 发行版。 |
| `ros_master_uri` / `gazebo_master_uri` | 本次运行实际使用的 master URI。 |
| `nav_install_prefix` | 本次运行使用的安装前缀（固定安装树，若设置）。 |
| `started_wall` / `finished_wall` | 采集起止墙钟（Unix 秒）。 |
| `seconds_requested` | `--seconds` 请求值。 |
| `pair_tol_s` / `skip_s` | 配对容差与稳态跳过量。 |
| `topics` | 本次实际订阅的话题表。 |
| `raw_readings` | 主 JSON 中额外记录 raw 文件路径、sha256、行数与字段文档。 |

## 3. `counts` 与频率

`counts` 里 EST/GT/Odom 有**两种口径**，这是刻意区分：

| 字段 | 定义 |
| --- | --- |
| `est` / `gt` / `odom` | 按 `header.stamp` 四舍五入到 1 ms 后的**唯一戳个数**（配对索引大小）。 |
| `est_raw` / `gt_raw` / `odom_raw` | 实际收到的消息条数；与唯一戳个数之差即同毫秒重复戳数。 |
| `cloud` / `imu` | 实际收到的点云 / IMU 消息条数。 |
| `status` | 实际收到的定位状态 JSON 消息条数。 |
| `ok` / `ok_false` | 状态消息中 `ok is true` / `ok is false` 的条数。 |
| `status_parse_errors` | 状态消息 JSON 解析失败条数；`status - ok - ok_false - status_parse_errors` 为缺 `ok` 键的条数。 |

`hz.<topic>` 用**唯一戳**计算：`(n_unique - 1) / (last_stamp - first_stamp)`，
四舍五入 3 位；不足两帧记 0。因此 EST 的 `hz.est` 分母与 `counts.est` 一致，
而 `est_z_all.n` 用的是原始帧数（见 §5）。

`est_gap_max_s`：EST 唯一戳序列的最大相邻间隔（秒，3 位），是掉帧/卡顿的直接读数。

## 4. 配对与稳态窗口

- 配对：对每个 EST 唯一戳，在 GT 唯一戳中取最近者；绝对差 ≤ `pair_tol_s` 才成对。
  一个 GT 帧允许被相邻 EST 复用（10 Hz vs 50 Hz 时不会发生），配对只用于统计。
- `pairs`：全窗口配对对数。
- `pair_quality = pairs / counts.est`（3 位）。
- `steady` 窗口起点 = 首帧 EST 戳 + `skip_s`；只对 `est_stamp ≥ 起点` 的配对做
  误差统计与不变式。

## 5. 序列统计

`stats()` 对每个序列输出 `n`、`mean`、`std`（**总体标准差 `pstdev`**）、`min`、
`max`，均四舍五入 4 位；空序列的统计量为 `null`。

- `est_z_all` / `gt_z_all` / `raw_odom_z_all`：**全部原始消息**的 z 序列，n 等于
  对应 `*_raw` 计数（可能大于唯一戳数）。用于核对“全窗口无跳变”，不参与稳态结论。
- `steady`：只含稳态配对，字段：
  - `n`：稳态配对对数（不要求 Odom 配对成功）。
  - `dx_signed` / `dy_signed` / `dz`：`EST − GT` 的有符号分量。
  - `dxy`：逐对 `hypot(dx, dy)` 的统计。
  - `est_z` / `gt_z`：双方 z 的统计。
  - `raw_z`：与 EST 戳最近的原始 Odom z（容差 `pair_tol_s`）；未配上的对不进入
    该序列，故 `raw_z.n ≤ n`。
  - `est_z_slope_mps` / `dz_slope_mps`：以稳态起点为 0 的 OLS 斜率（m/s，6 位）；
    样本不足 2 时为 `null`。

## 6. `err_timeline`

稳态配对按 `floor(est_stamp - 稳态起点)` 分桶（1 s/桶），每桶输出：

- `sim_s`：桶序号（首桶 0）；
- `n`：桶内配对数；
- `dxy` / `dz` / `est_z` / `gt_z`：桶内**有符号**均值（4 位）。

`dz` 与 `est_z − gt_z` 在同一桶内严格相等；旧版 JSON 的 `dz` 未定义口径，本版以
此定义为准。空桶不输出。

## 7. `invariant`（EST ≡ T1∘Odom∘T2）

用 TF 在结束时以 `rospy.Time(0)` 读取：

- `T1 = map→camera_init`，`T2 = body→base_link`；
- 对每个同时具备 EST/GT/Odom 配对的稳态帧：
  `pred = T1 · Odom(camera_init←body) · T2`，取平移；
- `resid = EST_pos − pred`，输出三轴统计与 `resid_norm_max`（6 位）。

`t1_t2_found=false` 时 `invariant.n=0`，三轴统计为空。Odom 配对容差同 `pair_tol_s`。
该残差只覆盖 `T1∘Odom∘T2`；T3（`plan_ref_z`）与状态面质量门控不在本不变式内。

## 8. `tf_chain` 与 `status_last`

`tf_chain` 在结束时读取五条边：`map→camera_init`、`camera_init→body`、
`body→base_link`、`base_link→rslidar`、`map→base_link`；每条记录 `xyz`（5 位）与
`rpy_deg`（3 位，ZYX）。读取失败时该边只有 `error`。

`status_last` 是最后一条可解析的 `/nav/local/localization_status` JSON 原文，外加：

- `age_s`：采集结束时距该消息到达的墙钟秒数（3 位）；
- `rejected.*` / `duplicate` / `samples`：适配器自身的**累计计数**，不是本探针窗口
  计数，二者不可混用。

## 9. raw JSONL（逐帧原始读数）

默认写到 `<out>.raw.jsonl`，第一行 `kind=header` 含 `identity`、`steady_from`、
`est_gap_max_s`；之后每行一个记录：

- `kind=est` / `kind=gt`：`stamp`、`wall`、`pos`；
- `kind=odom`：`stamp`、`wall`、`pos`、`quat`；
- `kind=pair`：`est_stamp`、`gt_stamp`、`odom_stamp`、`dx/dy/dz/dxy`、
  `est_z/gt_z/raw_z`、`steady`。

复算口径：

- `counts.est_raw` 等 = 对应 `kind` 行数；唯一戳数 = 按 `stamp` 去重后行数；
- 全部 `kind=pair` 行数 = `pairs`；`steady=true` 行数 = `steady.n`；
- 用 `kind=est`/`gt` 的 `pos` 可重算 `est_z_all`/`gt_z_all` 与 `err_timeline`；
- `kind=pair` 的 `dx/dy/dz` 可重算 `steady.*`；
- 不变式残差需要 `kind=odom` 的 `pos+quat` 与主 JSON 的 TF 读数复算，raw 文件不
  重复存矩阵。

主 JSON 的 `raw_readings.sha256` 是 raw 文件字节哈希；raw 头部 `identity` 不含
`raw_readings` 自身，避免自引用。需要完整运行身份时以主 JSON 为准。

## 10. 与旧版 JSON 的差异

旧 `note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/m2_est_chain_probe.json`
由未入仓的一次性脚本生成，字段语义未定义。本版保持其重叠字段同名，并补充：

- `identity`、`raw_readings`、`counts.*_raw`、`counts.status_parse_errors`；
- `err_timeline.dz` 明确为有符号 `EST−GT` 均值；
- `steady.raw_z.n ≤ steady.n` 的口径写明；
- 旧版 `counts.est=539` 与 `est_z_all.n=540` 的差即“唯一戳 vs 原始帧”，本版用
  `est`/`est_raw` 两字段显式化，不再靠 `n` 反推。

旧 JSON 作为历史证据保留，不回改；新运行以本 schema 为准。
