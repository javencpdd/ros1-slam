# MAP-REC-01 独立 L1 复核报告（round2，被审 `f080bcde`＋`6deb6e15`）

**结论：PASS（三态判定：PASS）。** 被审工作件 `f080bcde9e5386a68f6d5f4fb8a1a29ee5447610`（2026-12-11 17:03:31 +0800）与勘误 `6deb6e15c0fc60eeae137e52dd1bd7f763c5e019`（2026-12-11 17:12:52 +0800，父＝`f080bcde`）。首轮唯一阻断 **B1 已闭合**：独立解析 `readings/bag_info.txt` 与 manifest `bag.topics` 逐 topic 完全一致（10/10，含行首 `/Odometry` 459 `nav_msgs/Odometry`），`sum(messages)`＝**62,854**＝`bag.messages`＝bag_info 头部 messages，`topics_count`＝10，`messages_match`＝true；且 `bag_info.txt` 与外置归档 bag 的独立 `rosbag info` 输出逐行一致（仅 path 行不同）。manifest 相对 `f080bcde` 版 diff 仅 topics 块＋`topics_count`/`messages_sum`/`messages_match`，其余字段零改动。回归面（PCD、bag、registry/真机/世界/launch、bag 入 Git、消费读数、文档门）全部通过；首轮 N1–N5 已按口径处置，新增 N6、N7 均为非阻断。本次为独立 L1 只读复核（会话 `l1-t20261211-09-maprec-r2`），除本报告外未修改仓库任何文件、未 commit、未 push。

## 复核信息

- 复核对象：`.ai/tasks/T-20261211-09.md`（`MAP-REC-01`，代次 1，`qoder`，状态 `in_progress`）；交接件 `note/进度/00_专题/交接给qoder_仿真地图重采与三件绑定_2026-12-11.md` 第 5 节；首轮报告 `note/进度/00_专题/00_v9.1_MAP-REC-01_2026-12-11/L1_独立复核报告.md`（审 `f080bcde`）。
- 仓库/分支：`/home/jack/ysc-code/ros1-slam`，`main`；复核起点 `git status --short` 为空，`git rev-list --count origin/main..main`＝**47**，HEAD＝`6deb6e15`，`6deb6e15^`＝`f080bcde`。
- 复核时点：2026-12-11 17:14 +0800 前后。
- 只读方式：`docker run --rm --network none` 只读挂载外置归档跑 `rosbag info`（容器已退出，无残留）；`docker exec ros1-slam-sim` 仅 `sha256sum` 只读核对安装闭包；未启动任何 ROS 进程，未触碰 11311/11313/11355；未写仓库（本报告除外）、未 commit/push；临时输出仅 `/tmp`（lint/docs 日志）。

## 1. B1 修复（独立解析 bag_info ↔ manifest）

**判定：PASS（B1 闭合）。**

先证 `readings/bag_info.txt` 是真实原件：本会话以 `docker run --rm -v <归档>:/bag:ro --network none --entrypoint bash ros1-slam:noetic-sim -lc 'source /opt/ros/noetic/setup.bash && rosbag info /bag/replay.bag'` 独立重跑，输出与 `bag_info.txt` 除 `path:` 行（`/tmp/maprec_20261211_165645/replay.bag` vs `/bag/replay.bag`）外**逐行一致**：version 2.0、duration 46.3s、start/end 3.14/49.48、size 292.8 MB、messages 62854、7 types、10 topics（`/tf (2 connections)`、`/tf_static (3 connections)` 后缀相同）。

独立解析（python 正则逐行；注意首行 `topics:      /Odometry …` 的行内首 topic）：

```text
bag_info topics: 10     manifest topics: 10
topic set equal: True   per-topic (messages,type) mismatches: NONE
/Odometry 459 nav_msgs/Odometry 在位；/tf 2776、/tf_static 3（connections 后缀已剥离）
sum bag_info = 62854 = sum manifest topics = bag.messages("62854") = bag_info 头 messages
topics_count = 10 = len(topics)；messages_sum = 62854 = sum；messages_match = true
types 段 7 条声明，topics 用到的 7 个 type 全部有声明（无 ":" 残留）
```

- 变更面：`git diff f080bcde 6deb6e15 -- …/manifest.json` 仅 topics 块（补 `/Odometry` 条目、9 处 `type` 由 `":"` 改为真值）＋ `bag` 内新增 `topics_count`/`messages_sum`/`messages_match` 三键；`world`/`collection`/`pcd`/`pcd_secondary`/`bag` 其余键/`generation`/`tool_sha256`/`consumers`/`boundaries` 一字未动（diff 仅 `@@ -75,44 +75,51 @@` 一个 hunk）。
- 采集记录附录 A 的 manifest 全文 `json.loads` 后与仓库文件 JSON **相等**（`True`），附录 topics 亦为 10 项、type 无 `":"`。

## 2. 勘误提交面

**判定：PASS（附 N6）。**

```text
$ git show --stat 6deb6e15
 manifest.json                                 |  27 ++-
 readings/install_fingerprints.txt             |  16 +-
 .../L1_独立复核报告.md                        | 247 +++++++++++++
 .../仿真地图重采_m1_world_v2_20261211.md      | 195 ++++++++-
 4 files changed, 459 insertions(+), 26 deletions(-)
$ git show --name-only --format='' 6deb6e15   # 上述 4 件，无第五件
```

- 提交面恰为清单四项：manifest、`install_fingerprints`、采集记录、首轮报告；首轮报告归档 blob 与工作区 sha 同为 `f91bf647…`，采集记录 blob 同为 `7a29aec3…`，工作树无未提交改动。
- `install_fingerprints.txt` 现 3 行：两条 lib sha＋`bag_format: v2.0` 注记；原 `Unknown command: '--version'` 与 rosbag 帮助文本 14 行已删净；两条 lib sha 与本会话容器内实读一致（第 3 项）。
- 采集记录：附录 A 贴 manifest 全文（与文件 JSON 相等）；§7 含首轮 FAIL（B1）说明与 N 项处置、历史 bag 与失败轮 PCD 口径；§2 失败轮口径保留；抬眼「最新更新时间：2026-12-11」在位。
- **N6（新增，非阻断）**：记录 §7「全仓现有 20 个 `.bag` 均为本卡前既有（`data/bags/` 1 个＋note v7/v8 证据 19 个）」计数/构成失准：实读 Git 跟踪 20 个**全部在 `note/`**（`00_专题` 19＝v8 17＋v9.1 R5-01 2026-12-07 2；`v7` 1），另 `data/bags/` 1 个未跟踪件，磁盘共 **21** 个。「本卡未新增仓内 bag」的实质成立（第 3 项），建议后续改记录时校正措辞。

## 3. 回归抽查

**判定：PASS（附 N1 复现说明）。**

```text
sha256sum scan.pcd        a8cfbd9ed6bb78d35f96c53b1c88314379ba81ab461aa2005a7099f9daa9b9e5  (8,947,707 B)
sha256sum scan_accum.pcd  6f8d57695377fac4c69dd0b55380646070d7f6015756600709a5787a421b16a4  (1,091,236 B)
PCD 头（二进制读）        FIELDS x y z intensity normal_x normal_y normal_z curvature；POINTS/WIDTH 279608；DATA binary
sha256sum <归档>/replay.bag  0e3f5929eb0dff615a0c982426463cee7edf50b5070b24bd24fc6e9bc8b4a808  (307,074,158 B)
```

PCD sha/POINTS/字节与 manifest 一致；bag 归档 sha/字节与 `bag.pointer`/manifest 一致，且可被 `rosbag info` 正常读出（第 1 项）。

- 边界：`git diff --name-only 6b0b5e7c 6deb6e15 -- data/maps/registry.json data/maps/registry.template.json subprojects/simulation/ws/src/lite3_gazebo_sim/worlds subprojects/simulation/ws/src/lite3_gazebo_sim/launch data/maps/real_lite3_20261103 navigation/robots` **为空**；`registry.json` 仍 5 项；两提交间全部改道都在 `data/maps/` 与 `note/进度/00_专题/`（越界清单为空）。世界文件 `m1_world_v2.world` sha `57c3aa28…`、`m2_gazebo.launch` `7c1e4211…`、`m2_mapping.launch` `d0566569…` 均与 manifest 一致；容器内 `libfaster_lio.so` `e9d11546…`、`liblite3_planar_drive.so` `e97a1c3b…` 与 manifest 一致。
- bag 入 Git：`git diff --name-only 6b0b5e7c 6deb6e15 | grep -i '\.bag$'` 无输出；`git ls-tree -r --name-only 6deb6e15 | grep -ci '\.bag$'`＝**20**，与 `6b0b5e7c` 的集合 `diff` **完全相同**（新增 0）。二轮清单里「该 grep 应为空」的字面预期与既有 N1 冲突——字面不空是因为 20 个历史证据 bag 在库；实质检查（集合 diff＋提交 diff）为空，成立。抽 2 个确认 mtime 早于本卡创建（2026-12-11 16:48）：`note/进度/v7/.../x2_g6_window.bag`＝2026-10-18 03:29:17、`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_extrinsic_fix/turn_raw.bag`＝2026-12-09 20:26:43（末次提交 `9d592c57` 2026-12-09）；`data/bags/nav_2026-11-12-07-34-12_0.bag`＝2026-11-12（未跟踪）。
- 失败轮：3 份 PCD（`scan.pcd`/`scan_fasterlio.pcd` 13,623,707 B、`scan_accum.pcd` 2,209,506 B）仍在工作区原目录，Git 树内无失败轮 `.pcd`（`git ls-tree … | grep 'failed_motion.*\.pcd'` rc=1）；失败轮 `readings/` 18 件在库（含 `FAILED.txt`），与记录 §2/§7 口径一致。

## 4. 消费证据

**判定：PASS（静态＋独立复算；未复跑 HDL）。**

- `readings/place_ab.json` 与采集记录 §5、manifest `consumers.hdl_place` **逐值一致**：hdl_hz 8.21、pairs 246、pair_quality 0.996、init_err dxy 0.1431、median 0.1396、p95 0.1759、max 0.1852、signed dx +0.1309±0.0316、dy +0.0176±0.0208、dz −0.11±0。
- `readings/globalmap_line.txt` `globalmap received: 46648 points -> NDT target`；本会话独立复算 `scan.pcd` 逐点 `floor(xyz/0.1)` 体素唯一数＝**46,648**，与 NDT target 精确相等（载入链再次闭合，复现首轮结论）。
- 记录未宣称 place PASS/HDL 修复：§0「不宣称 PASS/FAIL」、§5「不宣称 PASS，也不宣称 HDL 问题已修复」、§6「R5-01 出口仍『未达』」，与交接件 §6 一致。

## 5. 文档门

**判定：PASS（附 N4 延续）。**

```text
$ head -3 note/进度/00_专题/仿真地图重采_m1_world_v2_20261211.md
# 仿真地图重采：m1_world_v2 三件绑定（T-20261211-09，2026-12-11）
> 最新更新时间：2026-12-11。…
$ python3 scripts/dev.py lint        # rc=5
[lint] 范围 652 份 md（现行面）
  断链: 40   孤儿: 500   戳失真: 23   空件: 0   同名文件（跨目录）: 11 组
$ python3 scripts/dev.py docs --check   # rc=9
[fail] 04 段数 548 ≠ 期望 537
```

- 记录抬眼「最新更新时间：2026-12-11」在位；该件 0 条 markdown 链接，未入断链/戳失真榜。
- 与首轮基线（651 份/40/499/23/0/11）同比：+1 份为归档的首轮报告、孤儿 +1 随之；断链、戳失真、空件、同名组数均未变。
- `docs --check` 唯一 fail 为「04 段数 548≠537」的既有基线，本卡未触 `note/04`。

## 6. 回报数

- 复核起点未提交 **0**（`git status --short` 空）、未推送 **47**（`origin/main..main`＝47）。
- 本报告落盘后工作树仅新增 1 个未跟踪文件（本报告），仍未 commit、未 push。

## 阻断项与非阻断项

- **B1：已闭合（第 1 项，PASS）**——manifest `bag.topics` 与 `bag_info.txt`/bag 实物 10/10 一致，sum＝62,854＝`bag.messages`，`topics_count`＝10，`messages_match`＝true；manifest diff 面仅 topics 相关键。
- **N1（复现，非阻断）**：全仓 `.bag` 字面 21（Git 跟踪 20＋`data/bags/` 未跟踪 1）；被审两提交间 bag 集合 diff 为空，「本卡未新增仓内 bag」成立；二轮清单「grep 应空」的字面预期不适用于既有历史证据 bag。
- **N2（延续，非阻断）**：失败轮 PCD 留工作区未入 Git（记录 §2 已明写），二轮实读再次确认。
- **N3：已关闭**——`install_fingerprints.txt` 现 3 行、rosbag 报错噪声清零，lib sha 与容器内实读一致。
- **N4（延续，非阻断）**：`lint` 孤儿 500（首轮 499＋归档首轮报告 1）；新件无 md 入链属既定成本。
- **N5：已关闭**——采集记录附录 A 贴 manifest 全文，与文件 JSON 解析相等。
- **N6（新增，非阻断）**：记录 §7 历史 bag 计数/构成措辞失准（应为跟踪 20 全在 `note/`＋`data/bags/` 未跟踪 1＝磁盘 21）；实质结论不受影响。
- **N7（新增，非阻断，非本轮引入）**：manifest `bag.messages` 为字符串 `"62854"`，`messages_sum` 为整数 `62854`；语义相等但类型不一，建议后续生成器统一数值类型。

## 复核方式与清理

- 所有结论均以本会话实跑命令/读数或仓库实物复算为据；未以施工方日志自述替代（日志仅作被核对对象）。
- 未复跑采集/HDL；地图载入链以 46,648 体素等式独立闭合，place 配对数值未独立重算（原件在库、逐值交叉一致），已如实标注。
- 未修改、未 commit、未 push；除本报告外无仓库写入；`/tmp` 仅存 lint/docs 输出；`docker run --rm` 只读容器已退出（`--network none`），无残留进程，未占用 11311/11313/11355。

复核人：独立 L1 会话 l1-t20261211-09-maprec-r2