# MAP-REC-02 独立 L1 复核报告（round 2，被审 `4a9c789b`＋`0548ed45`＋`baeb0110`）

**结论：PASS（三态判定：PASS；无阻断项，首轮 B1/B2 均已闭合）。** 被审提交 `4a9c789b1945d419323b7f0b63bac45580759d85`（2026-12-11 18:09:20 +0800）＋`0548ed454006f578195de4f10cdb8ea1c8bfae86`（18:10:04 +0800）＋勘误 `baeb0110861528d8fa335714f7936a49e0c15871`（18:16:51 +0800），复核日期 **2026-12-11**（起于 18:17，报告落盘 18:20 CST）。本轮为二轮独立 L1 只读复核（会话 `l1-t20261211-13-maprec2-r2`，未参与施工、未写首轮报告）：**B1 闭合**——自写递归键树比对，三份新 manifest 与 `m1_world_v2_20261211_165645` 基准各 129 条键路径完全一致（无缺、无多、无叶子类型差），对 `baeb0110^` 逐键 diff 仅删 4 键路径、`pcd_secondary` 的 sha/points/bytes 实值未被误改；**B2 闭合**——三份 `collection.wall_time` 为 `17:57:56–18:00:13` / `18:02:00–18:03:39` / `18:04:49–18:06:28` CST，起点与目录名 TS 对上、终点与 `readings/capture.log` host mtime 秒级吻合。回归面（PCD/bag sha、POINTS/字节、bag.topics 合计、NDT/place 读数）与首轮逐值一致且与原件一致；registry/真机/世界/launch/HDL 默认相对 `4a9c789b^` 零改动；无 `.bag` 入 Git；未提交 0、未推送 54；文档门维持既有基线。

## 复核信息

- 复核对象：任务卡 `.ai/tasks/T-20261211-13.md`（`MAP-REC-02`，代次 1，`qoder`，`in_progress`）；交接件 `note/进度/00_专题/交接给qoder_其余三世界重采_目录格式统一_2026-12-11.md`；首轮 FAIL 报告 `note/进度/00_专题/00_v9.1_MAP-REC-02_2026-12-11/L1_独立复核报告.md`（被 `baeb0110` 归档）。
- 基准：`m1_world_v2_20261211_165645`（MAP-REC-01 定稿 schema）；父链 `7b7a2977 → … → 4a9c789b → 0548ed45 → baeb0110`。
- 仓库/分支：`/home/jack/ysc-code/ros1-slam`，`main`；复核起点 `HEAD`＝`baeb0110`，`git status --short` 为空。
- 本报告是唯一落盘；临时脚本与输出只写 `/tmp`（`/tmp/l1r2_*.py`）；未复跑采集/HDL、未触碰生产端口（`11311`/`11313`/`11355`），本轮无需 docker。

## 1. 改动面（勘误提交）

**判定：PASS。**

```text
$ git show --stat baeb0110 | tail -1
 4 files changed, 254 insertions(+), 57 deletions(-)
$ git diff-tree --no-commit-id --name-status -r baeb0110
M	data/maps/collections/m1_world_20261211_175756/manifest.json
M	data/maps/collections/nist_stairs_120_20261211_180200/manifest.json
M	data/maps/collections/nist_stairs_120_s020x170_20261211_180449/manifest.json
A	note/进度/00_专题/00_v9.1_MAP-REC-02_2026-12-11/L1_独立复核报告.md
$ git diff 0548ed45..HEAD --stat -- data/maps/collections/
 3 files changed, 6 insertions(+), 57 deletions(-)   # 每份 manifest 21 行改动
$ git diff --stat 4a9c789b^..HEAD | tail -1
 112 files changed, 11545 insertions(+), 2 deletions(-)
```

- `baeb0110` 只动三份 `manifest.json`（各 21 行：1 行 `wall_time` 替换＋删 4 键块）并把首轮 FAIL 报告归档入库；未触 PCD/bag/readings/registry/世界/launch/判据。归档报告内容与首轮 FAIL 结论一致（248 行，未被改写为 PASS 口径）。
- 累计 `4a9c789b^..HEAD` 112 件＝三目录 109 件（36＋36＋37，含 s020x170 33 件 readings）＋`data/maps/README.md`＋采集记录＋归档报告。

## 2. B1 闭合（manifest 键树完全一致）

**判定：PASS（B1 闭合）。**

自写递归键树比对（dict 逐键展开、list 逐元素展开、叶子记类型；**未复用施工方或首轮脚本输出**）：

```text
$ python3 /tmp/l1r2_schema_cmp.py data/maps/collections/m1_world_v2_20261211_165645/manifest.json \
    data/maps/collections/m1_world_20261211_175756/manifest.json \
    data/maps/collections/nist_stairs_120_20261211_180200/manifest.json \
    data/maps/collections/nist_stairs_120_s020x170_20261211_180449/manifest.json
== m1_world_20261211_175756
  base paths: 129, this paths: 129
  missing (in base, not here): NONE
  extra   (here, not in base): NONE
  leaf/node-type diffs: NONE
== nist_stairs_120_20261211_180200
  base paths: 129, this paths: 129
  missing: NONE   extra: NONE   leaf/node-type diffs: NONE
== nist_stairs_120_s020x170_20261211_180449
  base paths: 129, this paths: 129
  missing: NONE   extra: NONE   leaf/node-type diffs: NONE
rc=0
```

对 `baeb0110^`（＝`0548ed45`）版逐键深度 diff（`/tmp/l1r2_manifest_diff.py`，先扁平化全部叶路径再比对）：

```text
== m1_world_20261211_175756
changed: 1   ~ collection.wall_time（旧 18:00:13–18:08:07 → 新 17:57:56–18:00:13）
removed: 3   - pcd_secondary.fields；- pcd_secondary.bbox_from_points.min；- .max（容器键 bbox_from_points 随之消失，合计 4 条键路径）
added:   0
== nist_stairs_120_20261211_180200 / == s020x170_20261211_180449
同构：changed=1（仅 wall_time）、removed=3（仅 fields/bbox.min/bbox.max）、added=0
```

- `pcd_secondary` 现 5 键（`path/source/sha256/points/bytes`），实值与首轮完全一致、未被误改：

| 目录 | pcd_secondary sha256（前 12） | points | bytes |
| --- | --- | --- | --- |
| m1_world_175756 | `419c49cc8888` | 94,225 | 1,130,872 |
| nist_stairs_120_180200 | `9e040d4fa4eb` | 217,838 | 2,614,230 |
| s020x170_180449 | `0ada7cbf1f7d` | 173,912 | 2,087,118 |

- 施工方 `baeb0110` 未把 schema 比对脚本入库（该提交仅上述 4 件，全仓亦无新增比对脚本）；其提交信息主张“键树与基准逐字段一致”，已由本次自写比对独立证实。另以首轮 L1 留在 `/tmp/schema_cmp.py` 的脚本（非施工方输出）交叉复跑，同为 `missing/extra/type diffs: NONE`。

## 3. B2 闭合（wall_time 校正）

**判定：PASS（B2 闭合）。**

| 目录 | 目录名 TS | manifest `wall_time` | `readings/capture.log` mtime | 判定 |
| --- | --- | --- | --- | --- |
| m1_world_20261211_175756 | `…_175756` | `2026-12-11 17:57:56–18:00:13 CST` | 18:00:13.599955776 | 对上（秒级） |
| nist_stairs_120_20261211_180200 | `…_180200` | `2026-12-11 18:02:00–18:03:39 CST` | 18:03:39.550131497 | 对上 |
| nist_stairs_120_s020x170_20261211_180449 | `…_180449` | `2026-12-11 18:04:49–18:06:28 CST` | 18:06:28.793598609 | 对上 |

- 起点与目录名 TS 逐字对上（175756→17:57:56、180200→18:02:00、180449→18:04:49）；终点与 `capture.log` host mtime 秒级吻合（`stat -c '%y'` 直读）。三份 `capture.log` 首行 `ts=` 与目录名一致、`world_sha` 与当前 `.world` 一致。
- 窗口内时序自洽：`topics.txt` mtime 17:58:18/18:02:24/18:05:11、`bag.log` 末写 18:00:05/18:03:31/18:06:20 均落在 [起点,终点]；`place_ab.json` 18:01:54/18:04:44/18:07:33（HDL 阶段，窗口后）不再被计入。与首轮判定的应改值（同表三行）逐字相等。
- 口径注记随值同写：“（容器 UTC 见 readings 文件 mtime；采集窗=TS→capture.log 落盘）”，与基准 `m1_world_v2` 的“ts→采集结束”口径一致。

## 4. 回归抽查（与首轮及原件逐值一致）

**判定：PASS。**

PCD（`sha256sum`＋二进制解析 POINTS/字节/bbox 独立复算）：

| 目录 | 文件 | sha256（前 12） | POINTS | 字节 | 与 manifest / 首轮 |
| --- | --- | --- | --- | --- | --- |
| m1_world_175756 | scan.pcd | `32df91697877` | 280,218 | 8,967,227 | 三处一致 |
| m1_world_175756 | scan_accum.pcd | `419c49cc8888` | 94,225 | 1,130,872 | 一致 |
| nist_stairs_120_180200 | scan.pcd | `2d14645bf2d3` | 464,152 | 14,853,115 | 一致 |
| nist_stairs_120_180200 | scan_accum.pcd | `9e040d4fa4eb` | 217,838 | 2,614,230 | 一致 |
| s020x170_180449 | scan.pcd | `fbfeba82179b` | 354,757 | 11,352,475 | 一致 |
| s020x170_180449 | scan_accum.pcd | `0ada7cbf1f7d` | 173,912 | 2,087,118 | 一致 |

- `pcd.fields`（8 字段）/`pcd.bbox_from_points` 与实算全等（scan_accum 为 3 字段 xyz，manifest 本就不含次要件 fields/bbox——B1 修复方向正确）；三目录工作区 `scan_fasterlio.pcd` 与 `scan.pcd` 同 sha（见 N3）。

bag 外置归档与 topics（`sha256sum`/`stat` 直读，未启容器）：

| 目录 | 归档 sha256（前 12） | 字节 | topics | messages＝Σ(topics) | sim 窗（s） | duration |
| --- | --- | --- | --- | --- | --- | --- |
| m1_world_175756 | `e007b81dfdb1` | 294,948,923 | 10/10＝bag_info | 65,972 | 2.84–51.48 | 48.6s |
| nist_stairs_120_180200 | `df25d47ad2aa` | 315,362,662 | 10/10 | 80,142 | 7.83–67.10 | 59.3s |
| s020x170_180449 | `0c5d47ea7e2a` | 321,224,319 | 10/10 | 80,817 | 5.93–65.61 | 59.7s |

- 归档 sha/字节与 `bag.pointer`、`readings/bag_archive_sha.txt`/`bag_archive_bytes.txt`、manifest `bag.*` 四方一致，且与首轮读数逐字相等；`bag.topics` 逐 topic（messages/type）与 `readings/bag_info.txt` 相等，消息合计三处（manifest `messages`/`messages_sum`/bag_info total）一致；`sim_time_window` 与 bag_info start/end 全等。

NDT/place（`readings/place_ab.json` 对 manifest `consumers.hdl_place` 逐字段，含 `init_err.dxy` 映射）：

| 世界 | NDT 点数（globalmap_line） | hdl Hz | pairs | init dxy | 中位/p95/max dxy | signed dx / dy |
| --- | --- | --- | --- | --- | --- | --- |
| m1_world | 49,171 | 9.97 | 298 | 0.086 | 0.0521/0.1268/0.1743 | +0.0516±0.0458 / +0.0053±0.0074 |
| nist_stairs_120 | 135,781 | 9.06 | 270 | 0.4045 | 8.3255/10.4416/10.6186 | +4.4557±2.1873 / +5.1855±2.5224 |
| s020x170 | 115,674 | 9.33 | 278 | 2.1193 | 7.2225/11.8143/12.0606 | +6.4587±3.2043 / −1.2542±2.3426 |

- 14 个对照字段/目录全部与 `place_ab.json` 相等（`all_match=True`，无差）；NDT 点与 `readings/globalmap_line.txt` 的 `globalmap received: N points -> NDT target` 相等；verdict 仍为“如实记录……不因重采宣称通过”，与首轮一致。
- 世界文件 sha 实算 `6da4…`/`9095…`/`80ed…`，与 manifest 及首轮一致；三目录 readings 件数 32/32/33、`capture.rc`/`probe.rc`/`hdl_verify.rc` 均 0，均未被勘误提交改动。

## 5. 边界与仓库状态

**判定：PASS。**

```text
$ git diff --stat 4a9c789b^..HEAD -- data/maps/registry.json data/maps/registry.template.json \
    subprojects/simulation/ws/src/lite3_gazebo_sim/worlds subprojects/simulation/ws/src/lite3_gazebo_sim/launch \
    navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch data/maps/real_lite3_20261103
（无输出，rc=0）
$ python3 -c "import json;print(len(json.load(open('data/maps/registry.json'))['maps']))"   # 5
$ grep -n 'name="map_name"' navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch
10:  <arg name="map_name"/>  <!-- 无默认 -->
$ find data/maps/real_lite3_20261103 -newermt '2026-12-11 17:50' | wc -l   # 0
$ git diff-tree --no-commit-id --name-only -r 4a9c789b^..HEAD | grep -ci '\.bag$'   # 0
$ git ls-tree -r --name-only HEAD | grep -ci '\.bag$'          # 20（历史证据，集合未变）
$ git ls-tree -r --name-only 4a9c789b^ | grep -ci '\.bag$'     # 20
$ find data/maps -name '*.bag' | wc -l                          # 0
$ git status --short | wc -l   # 0
$ git rev-list --count origin/main..HEAD   # 54
```

- registry（5 项）/模板/世界目录/launch 目录/`mode_sim_hdl.launch`/真机地图相对 `4a9c789b^` 全部零改动；`map_name` 仍无默认；判据/阈值/gate/rearm 无 diff；真机目录在采集窗口后 mtime 命中 0。
- 被审三提交新增 `.bag`＝0；`data/maps` 下无 bag（20 个历史证据 bag 为既有，沿用首轮 N1 口径，见 N1）。
- 未提交 0、未推送 54（`HEAD` 领先 `origin/main` 54，＝首轮 53＋勘误 1），与“只 commit 不 push”一致。

## 6. 文档门

**判定：PASS（维持既有基线，附 N2）。**

```text
$ python3 scripts/dev/dev.py lint
[lint] 范围 658 份 md（现行面）；断链: 40；孤儿: 505；戳失真: 23；空件: 0；同名文件: 11 组
rc=5
$ python3 scripts/dev/dev.py docs --check
[fail] 04 段数 548 ≠ 期望 537
rc=9
```

- 采集记录 `note/进度/00_专题/仿真地图重采_其余三世界_20261211.md` 第 3 行“最新更新时间：2026-12-11”，stamp 满足门；记录未引 `wall_time` 数值，B2 修复不产生文档面陈旧数。
- `lint` 断链 40/戳失真 23/空件 0/同名 11 组与首轮同值；范围 657→658（＋归档报告）、孤儿 504→505（＋1，归档报告未入 md 链，既有口径成本，N2）。`docs --check` 唯一失败项仍为 `04 段数 548≠537`，为交接说明的既有基线，本勘误未触 `note/04`。

## 阻断项与非阻断项

- **无阻断项**：首轮 B1（`pcd_secondary` 多 4 键）、B2（`wall_time` 取错）均闭合，回归/边界/文档面无新增问题。
- **N1（非阻断，第 5 项）**：全仓 `.bag` 字面检查非空（`HEAD` 20、`4a9c789b^` 20，集合未变；`data/maps` 0；被审三提交新增 0）。20 个为 `note/` 历史证据 bag，不追溯删除，沿用首轮 N1 与 MAP-REC-01 先例。
- **N2（非阻断，第 6 项）**：`lint` 孤儿 505（较首轮 504 ＋1＝首轮 FAIL 报告归档未入 md 链）；`docs --check` 的 `04 段数 548≠537` 为既有基线；均非勘误引入的断链/戳问题。
- **N3（非阻断，第 4 项）**：三目录工作区各有 `scan_fasterlio.pcd`（与 `scan.pcd` 同 sha），被 `.gitignore` 的 `data/maps/*` 忽略未入 Git，`readings/pcd_sha.txt` 已记其 sha；与首轮 N2 同源，不影响三件绑定。

## 复核方式与清理

- 所有结论以本会话实跑命令/读数与仓库实物复算为据；首轮报告与施工方日志只作被核对对象。B1 用自写脚本独立重写键树比对（未复用施工方输出；首轮 L1 的 `/tmp/schema_cmp.py` 仅作交叉印证）；B2 用 `stat` 直读 host mtime；bag sha/字节直接 `sha256sum`/`stat`，本轮无需 docker。
- 未复跑采集/HDL，未触碰生产端口；未修改、未 commit、未 push；除本报告外无仓库写入，临时脚本/输出只在 `/tmp`。

复核人：独立 L1 会话 l1-t20261211-13-maprec2-r2