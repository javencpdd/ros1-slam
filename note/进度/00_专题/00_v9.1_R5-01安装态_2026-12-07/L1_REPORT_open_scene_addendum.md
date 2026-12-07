# L1 增量复核 · R5-01 开阔对照 L1 PASS 与真值采样/口径订正 · 8b1a0092

- 被审提交：`8b1a00929de05b3b94d9ca6fc6d3f1b845704a71`
  （`docs(R5-01): 开阔对照 L1 PASS 与真值采样/口径订正`，父提交 `8ee3c22b`）。
- 审验方式：独立 L1 子代理、只读复核；在宿主机与 `ros1-slam-sim` 容器内实读原件、
  实算 sha256，并用提交版 `scripts/verify/flypoint_attribution.py` + 提交版
  `m1_open_5m.world` 对 run1/run2 重跑归因（两 JSON 与两 stdout 共四件逐字节一致），
  2026-12-08；主代理未参与判断。
- 结论：**PASS（5/5，无阻断）**

## 逐条证据

1. **变更面 PASS**：`git show 8b1a0092 --stat` 共 8 件，全部在申明范围内——
   `scripts/verify/flypoint_attribution.py`（M，+12/−3，唯一 hunk 在 `truth_model()`
   地面段）、`evidence_flypoint_open/OPEN_SCENE.md`（M，+17/−5）、`attribution.json`（M，+5/−5）、
   `attribution_run2.json`（M，+5/−5）、`attribution_stdout.txt`（M，+5/−5）、
   `attribution_run2_stdout.txt`（M，+5/−5）、`R5-01_RESULT_MATRIX.md`（M，+1/−1）、
   `L1_REPORT_open_scene.md`（A，102 行；8ee3c22b 树中不存在，属基线复核完稿补入）。
   `git diff 8ee3c22b 8b1a0092 -- subprojects/` 为空：无 world/harness/LIO/参数/阈值/
   生产代码/第三方改动；复核时工作树干净。
2. **地面采样自适应与重算 PASS**：脚本把地面网格改为取 box 模型包围盒
   （`lows/highs ± step`），无模型时回退旧硬编码范围。以提交版脚本实算
   `m1_open_5m.world`：truth_samples=**38,985**（地面 125×125=15,625＋8 个 box 面
   8×2,920=23,360）。`--run run1/run2 --world …` 重跑：`attribution.json`、
   `attribution_run2.json` 及两 `_stdout.txt` 四件全部逐字节一致。读数：
   NN 中位 **144.759/146.378 m**（144.8/146.4）、`truth_free_gt_2m_frac` **1.0/1.0**、
   back **69.007/97.261 m**（69.0/97.3）、post **196.561/177.639 m**（196.6/177.6），
   与 OPEN_SCENE 措辞逐项吻合。
3. **OPEN_SCENE 订正落实 PASS（六项逐一实核）**：
   - gzserver 措辞：`raw_run2/gazeboA.log:70` 有 gzserver 命令含
     `…/worlds/m1_open_5m.world`；`raw_run1/gazeboA.log` 无该命令行（`:89` 仅节点列表
     `gazebo (gazebo_ros/gzserver)`）；两跑 console `:21` 均有
     `[m2] stageA world=…m1_open_5m.world`。
   - world sha：宿主机与容器运行时
     `/opt/ros1-slam/subprojects/…/worlds/m1_open_5m.world` 均为
     `e866c46703cdee31d7ff38fd083bb341779414994b03ae4f2ce286d6081802d2`；
     harness `m2_smoke.sh` 两侧均为 `590427f5…`——run1 的“console＋运行时 sha”指认成立。
   - 未存原始全量点云：`run*/` 仅 `fly/*.npy`（录制器 `on_cloud` 只对 |z|>10 的点
     `np.save`，`flypoint_capture.py:144`）、`frames.jsonl`、`poses.jsonl`、`cmd.jsonl`、
     `tf_static.json`、`meta.json`，与订正措辞一致。
   - 33.19% 上下文：`evidence_flypoint/README.md` §1/§4 记 m1_world 带录制单跑
     A④ 0.3319；矩阵基线无录制 2.23%/10.23%；OPEN_SCENE 已写明“带录制单跑
     33.19%，无录制基线 2.23%/10.23%”。
   - 分母不可互算：录制器 296 帧/65.6 s、290 帧/65.1 s ≈4.5 Hz、
     `/cloud_registered` `queue_size=5`（`flypoint_capture.py:178`）；
     `evidence_flypoint/README.md` §3 记 A④ 为 `queue_size=1` 全帧；OPEN_SCENE 明写
     “不得把 A④ 的 9.73% 与相位的 100% 当同一分母”。
   - 夹具未随装：容器安装树
     `…/install/share/lite3_gazebo_sim/worlds/` 无 `m1_open_5m.world`，运行引用源码树
     绝对路径。
4. **矩阵与结论 PASS**：Stage A 行已补注“代际 `ee805c11…`”；读数 9.73%/10.09%、
   LIO 109/134 m 与两跑 `stageA.txt`（`lio_loop=109.068/134.160`、
   `fly_ratio=0.0973/0.1009`）及 console（`[FAIL] A④`、`SUMMARY pass=10 fail=1`、`rc=1`）
   一致；行仍为 `FAIL（安装接线 PASS）`、退出条件 A④<1% 同代际复跑；§6 仍记
   “R5-01 未达正式出口”。OPEN_SCENE 结论“开阔场景未消除发散／场景几何排除／
   输入链嫌疑”与两跑读数（A④ 均 ≥1%、back 29.5%/31.2% 起爆发、post 100%）一致，
   无虚假修复、无正式出口误报。代际实核：`run*/meta.json` install_prefix 含
   `ee805c11…`；容器 `install.ready.json` identity_sha256=`fb36267d…`、
   `identity.json` build_key=`ee805c11…`。
5. **作用域／生成件／判据 PASS**：8 件均在任务卡 `T-20261208-05` 白名单
   （`scripts/verify/flypoint_attribution.py`、`note/…专题目录`）；`.ai/TASKS.md`、
   `HANDOFF.md`、`state.json` 未动；`R5-01_RESULT_MATRIX.md` 无生成器引用（非生成件，
   属人工矩阵）；本提交未动 `m2_smoke.sh`、A0–A④ 判据行与阈值，捕获端飞点判据
   （|z|>10）未改，改动仅限归因工具地面段。另核对基线报告口径：
   `8ee3c22b` 共 225 件（223 A / 2 M）、`m2_smoke.sh` +4/−1，与
   `L1_REPORT_open_scene.md` 第 1 条一致。

## 非阻断

- `attribution_stdout.txt`/`attribution_run2_stdout.txt` 与对应 JSON 在 HEAD 为同一
  blob（`72916682`/`881ae977`），“stdout”实为 JSON 复制件而非独立控制台转录；
  本次以重跑逐字节一致作旁证，建议下轮落真实 stdout 或改名区分。
- 地面自适应对 `m1_world` 同样生效：按当前脚本其范围变为 x −2.1…7.1、y −4.7…4.7，
  truth_samples 23,451（旧硬编码 22,897）；历史 `evidence_flypoint/attribution.json`
  对应旧脚本 blob `756be208`，用新脚本复跑不会逐字节一致——引用历史读数宜同时记
  脚本 blob sha。
- OPEN_SCENE“ground 采样随 world 尺寸扩展到 12×12（38,985 点）”中 38,985 为含墙面的
  真值总采样（地面 15,625＋墙面 23,360）；建议改为“真值总采样 38,985（地面 15,625）”。
- 矩阵表头代际仍为 `10644a56…`，本提交按原建议仅在 Stage A 行补注 `ee805c11…`；
  后续矩阵更新时可同步表头代际说明。

**L1 判定：PASS。**