# L1 复核 · R5-01 LIO raw/cloud 双录分叉（方案 1 扩展） · f6245f70

- 被审提交：`f6245f70b9cf5e09e9bc7e8feb2092aa75729bd2`
  （`test(R5-01): raw/cloud 双录分叉（方案1扩展）`，父提交 `924f273c`）。
- 任务卡：`.ai/tasks/T-20261208-06.md`；安装代际
  `ee805c1189edb19224090f6903dbff4b56559b289dbb1c85727a357b5c45a2ed`
  （identity `fb36267d…`）。
- 审验方式：独立 L1 子代理、只读复核；逐件读原件，并在 `ros1-slam-sim` 容器内核对
  安装代际 `install.ready.json`、harness/world/CSV/LIO 配置 sha256，以及
  `/opt/ros1-slam/{note,scripts}` 与宿主仓库的挂载对应；用提交版
  `scripts/verify/flypoint_attribution.py` + 同 sha world 对 `run1/` 重算归属
  （输出逐字节一致），2026-12-08；主代理未参与判断。
- 结论：**PASS（10/10，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show --name-status f6245f70` 共 165 件（162 A / 3 M）。
   代码面仅 `scripts/verify/flypoint_capture.py`（M，+43/−0）与
   `scripts/verify/flypoint_attribution.py`（M，+17/−1）；文档面仅
   `R5-01_RESULT_MATRIX.md`（+2/−2）；其余 162 件全在
   `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_flypoint_raw/`。
   无 `subprojects/`、`navigation/`、生产/LIO 参数、外参、CSV、vendored 源件改动；
   `.ai/` 生成件与 `TASKS.md`/`HANDOFF.md`/`state.json` 未动；复核时工作树干净。
2. **录制器双订与配对 PASS**：`flypoint_capture.py:113-137` 新增 `on_raw()`（与配准侧
   同一 `|z|>10` 阈值，只记计数与飞点），`:220` 新增 `/rslidar_points` 订阅；
   `match_raw()` 按 `header.stamp` 最近邻、容差 0.2 s。`run1/frames.jsonl` 295 帧
   全部含 `raw_*` 字段，`raw_missing_frames=0`；295 个 `raw_stamp` 去重后与配准帧
   一一对应，`raw_dt` 全为 0.0（|dt|>0.2 为 0 帧），`raw_frame_id` 全 `rslidar`、
   配准 `camera_init`；帧 stamp 单调递增，sim 跨度 29.405 s、帧间隔中位 0.1 s（10 Hz）。
   原始/配准帧确实成对。
3. **双录读数 PASS**：由 `frames.jsonl` 重新汇总与 `attribution.json` 逐项一致——
   raw 总点 **1,857,224**、`|z|>10` **0**（0.0）；registered 总点 **135,011**、
   飞点 **35,617**（0.263808）；`input_branch=**B_registration_only**`；
   逐相位 raw 全 0%，registered out 0.08% / turn 0.13% / back 6.81% / post 98.91%；
   `map_transform_missing=0`。`fly/*.npy` 143 个与 143 个飞点帧索引逐一对齐，
   点数和恰为 35,617；`raw_fly/` 为空（0 文件）。
4. **Stage A 读数 PASS**：`raw_run1/stageA.txt` 与 `run1_console.out` 互核一致：
   rc=1、`[FAIL] A④: 飞点 0.0768 ≥1%` 为唯一 FAIL、A0 RTF **0.453**、
   A③ GT drift 0.488、点云 10.0 Hz、IMU 200 Hz、`lio_loop=40.363`、
   `phases out=True turn=True back=True`、`SUMMARY marks pass=10 fail=1`、
   `M2 SMOKE: FAIL`。`README_RAW.md` §1 引数与原件逐项相同。
5. **归因可复算 PASS**：以提交版 `flypoint_attribution.py` + 同 sha world
   （源码树与安装树均 `6da40073…`）对 `run1/` 重算，输出与 `attribution.json`
   **逐字节一致**；`attribution_stdout.txt` 与 `attribution.json` 同 sha
   （`e240b1fc…`），无手改痕迹。
6. **证据真实/退净 PASS**：`run1_console.out` 退净面三条 `[PASS]`（四口相对基线
   零新增、端口身份面零新增、派生进程零残留）；`raw_run1/exitbase.txt` 与
   `exitclean.A.txt` 四端口（11311/11312/11313/11345）TCP/UDP 全 0、进程零命中。
   `capture.pid=46384` 与 console `recorder pid=46384` 一致；`capture.log` 内嵌 meta
   与 `meta.json` 相等（295 帧、65.1 s）。样张 `lite3.pcd` sha256 前/后均为
   `047c72…`，`lite3.pcd.bak` 同 sha 且与 `data/maps/lite3.pcd` 一致；
   `gazeboA.log`/`mappingA.log` 原件在盘（mapping 415 条 In/downsamp 行，均值
   In 3029 / downsamp 438，与配准帧均点 457.7 同量级），证据全文无 `/devel/` 串。
7. **安装代际 PASS**：console 与 `run1/meta.json` 的 install prefix 均为
   `…/ee805c1189edb19224090f6903dbff4b56559b289dbb1c85727a357b5c45a2ed/install`；
   容器内该代 `install.ready.json` identity_sha256=`fb36267d…`，CSV
   `aa486c66…`、LIO 配置 `b7caf5bd…` 与既定安装产品一致；`mappingA.log` 的
   `faster_lio_online (faster_lio/run_mapping_online)` 与 console rospack 均落该
   安装树；harness sha256 `590427f5…` 与提交件相同，容器
   `/opt/ros1-slam/{note,scripts}` 为宿主仓库挂载，本跑证据直接落入该目录。
8. **README 口径 PASS**：`README_RAW.md` §2 明写 `input_branch=B_registration_only`
   （输入 1.86 M 点无 `|z|>10`；飞点只在 `/cloud_registered` 出现，且仍集中在
   back 末段/post）；§3 明写原始帧为传感器系、未做 world 变换、只按同一 `|z|>10`
   计数，且“原始帧每帧约 6.3k 点、配准后约 460 点，绝对率不可互算；分叉依据是
   输入飞点为 0，不是两率相等”——未把两率互算、未用 raw 帧坐标做 world 断言；
   同时声明不改生产/LIO/插件/CSV/外参/判据，不写 PASS/真机许可。
9. **矩阵 PASS**：`R5-01_RESULT_MATRIX.md` 仅两处变化——证据根增列
   `evidence_flypoint_raw/`；Stage A 行补“raw/cloud 双录 raw 1.857 M 点 **0** 飞点、
   registered 35.6 k 飞点 ⇒ **B 配准后野值**（`evidence_flypoint_raw/README_RAW.md`，
   代际 `ee805c11…`）”。行状态仍 `FAIL（安装接线 PASS）`，退出条件仍“A④<1% 可重复后
   同代际复跑”，§6 保留“**R5-01 未达正式出口**”；未把 FAIL 洗成 PASS，无虚假修复/
   正式出口。
10. **判据/阈值/生成件 PASS**：`subprojects/simulation/ws/src/lite3_gazebo_sim/verify/
    m2_smoke.sh` 不在变更集；A④ `le "$FR" 0.01` 与 `|z|>10` 定义与父提交相同；两个
    录制/分析脚本的 `10.0` 阈值与父版逐字相同，新增仅 0.2 s 匹配容差（本任务双录
    机制参数，不是判据）。提交面全在任务卡白名单内；`note/` 未入可执行代码副本
    （证据目录无 `*.py/*.sh/*.launch`），`lite3.pcd.bak` 为样张数据备份
    （与既有证据同 blob `577d20a…`）。

## 非阻断

- A④ 0.0768（harness 自带 `/cloud_registered` 订阅口径）与录制器全帧 registered
  0.2638、相位表属不同分母；`README_RAW.md` 未像 `OPEN_SCENE.md` 那样显式提示
  “两口径分母不同、不得互算”。B 判定依据是 raw 飞点为 0，不受影响；建议下轮补一句
  口径说明。
- 全量原始点云未归档，raw 0 飞点只能由 `frames.jsonl` 的 `raw_total/raw_fly` 计数
  复读，无法离线重点复核；建议下轮附 per-frame raw z 极值或抽样哈希以加固证据强度。
- `meta.json` 的 `git_head` 为空（与 `evidence_flypoint_open` 同型），运行未绑定提交
  sha；脚本版本由 raw_* 字段形态与容器仓库挂载共同指认。建议 hook 注入
  `FLYPOINT_GIT_HEAD`。
- `input_branch` 在 `raw_fly==0` 时即输出 `B_registration_only`，即使 registered 无
  飞点也一样；命名/分支语义偏松，本跑不受影响。
- raw 的 `|z|>10` 计数在 rslidar 传感器系（与 map←camera_init 同为 15° 俯仰）；
  README 已声明不做 world 变换，结论应限定为“输入无 `|z|>10`”，不覆盖输入远点质量/
  量程异常。
- `run1/raw_fly/` 为空目录，git 不跟踪空目录，fresh clone 中不会出现该目录；空态
  以 295 帧 `raw_fly=0` 与 0 个 npy 文件为证。建议留占位说明或把该空态写进 meta。
- 矩阵表头代际仍为 `10644a56…`（前一轮已列的非阻断延续），Stage A 行已注
  `ee805c11…`，可在下次矩阵更新时同步表头。

**L1 判定：PASS。**