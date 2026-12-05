# DOC-SYNC-02 退役目录文档与计划书核对点同步（T-20261206-07）

> 基线：`f611a108`（2026-12-06）。性质：文档一致性修复，不改代码/判据/构建。依据：用户待办清单第 2 项。

## 1. 红态（修复前）

- `ws/README.md`
  - 分层表仍以现役条目列出已消失目录：`src/40_navigation/`（目录已不在）、`src/60_safety/`、
    `src/90_supervisor/`、`src/90_platform/`（目录空、无受管文件）。
  - 自研包索引仍指旧路径：`lite3_scan`（R3-06B 已迁）、`lite3_safety`/`lite3_supervisor`（R3-06C 已并入
    `ws/src/navigation/safety`）、安全源表链接仍指 `src/60_safety/...`。
  - 既有断链（本轮 link 检查发现）：`nav_bt` 相对路径缺 `../`；`execution.py` 指向
    `framework/execution.py`（实为 `src/nav_platform/assembly/execution.py`）；`pose_safety.py` 指向
    `common/pose_safety.py`（已独立为 `navigation/algorithms/common/pose_safety` 公共包）。
- `note/计划书v9.1/README.md`
  - 核对点停在 `82af112f`（2026-12-05）；「下一步」仍指 `ws/src/80_algorithm/v8_algorithm/local_planner/`
    的迁移切片（该目录已由 R3-02/R3-06I 处置）。盘点口径 `82af112f..98ee6bf4` 为 59 个提交；
    本题施工时 HEAD 已为 66 个提交。

## 2. 修改（2 文件）

- `ws/README.md`：更新时间改 2026-12-06；`40/60/90_*` 分层行改为退役/退出并指向目标目录；
  安全源表链接改 `src/navigation/safety`；包索引 `lite3_scan`→目标目录、`lite3_safety`/`lite3_supervisor`→
  `navigation/safety`（不并存第二套授权）、`lite3_localization` 注明「仅 NDT 监测已迁、适配层待处置」；
  修 `nav_bt`/`execution.py`/`pose_safety.py` 三条断链；新增 `lite3_task_tools` 行。
- `note/计划书v9.1/README.md`：核对点更新为 `f611a108`（2026-12-06）；「下一步」改为 R3-06 收口
  ＋R4-01A 完成＋当前五步清单；进度快照新增 R3-06 与 R4-01A 两条（链接各证据目录），历史条目保留。

差异：`docsync_diff.txt`。

## 3. 验证

- 本地 Markdown 链接逐条解析：`ws/README.md` 63 条、`note/计划书v9.1/README.md` 29 条，**missing=0**
  （`docsync_links_final.log`）。
- `python3 -B scripts/ops/verify_design_baseline.py`：rc=0（15 页/32 包/AR/X/OPN；21–25 号导读链接仍在）。
- 退役行审计：`docsync_stale_audit.txt`（`ws/src` 实存目录对照）。
- 未改设计映射页正文（README 不在 15 页映射中），未改代码/判据/外参。

## 4. 超出本卡登记的发现

- `navigation/algorithms/planning/local/spatial/local_native/README.md:75` 仍链旧
  `navigation/platform/nav_platform/common/pose_safety.py`（同本卡修复的 pose_safety 迁移）；
  属目标树内部文档断链，未在本卡作用域，登记待后续文档切片顺手修复。

## 5. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。

## 6. 轮次 2（首轮 L1 FAIL 修复）

- 首轮独立 L1（报告 `L1_独立复核报告_a6457155.md`，保持未跟踪）判 FAIL，阻断 B1：任务卡
  验收要求 `lite3_localization`/`lite3_perception`「保留原位并注明待迁」，但 `ws/README.md`
  的 `lite3_perception` 行无待迁注记（`lite3_localization` 已有）。
- 修复：`ws/README.md` 该行补「R3-06 暂留 G6：w3 高程节点受 R278 落点裁定与仿真合同件 W5/W8
  约束，待设计域裁定；不在构建闭包」；证据 README 将「落后 HEAD 59 个提交」订正为「盘点口径
  `82af112f..98ee6bf4` 为 59，本题施工时 HEAD 为 66」（D1）；`docsync_stale_audit.txt` 增补
  `src/40_navigation/` 行覆盖（D2）。
- 复验：两文件本地链接 63/29 missing=0（`docsync_links_round2.log`）；`verify_design_baseline.py`
  rc=0；证据索引按终稿重封。

## 7. 独立 L1 复核（二轮）

- 复核单元 `l1-docsync-r2`，session `50658df8-4246-57c5-a642-c7cef38cfa22`；被审提交
  `a7fb19d2af34e45e46bd4bc919d86362ef0f6d8b`；报告 `L1_独立复核报告_a7fb19d2.md`（本轮收口提交入库）。
- 总评：PASS（B1 闭合，D1/D2 修复经独立复算，新增非阻断 D3）。B1 注记与 `84fd1106` 阶段登记逐项一致；
  D1 计数 59/66 复算吻合；D2 stale 审计 7 行逐字节 + 目录集 diff 为空；`f611a108..a7fb19d2` 8 件、
  链接 63/29 missing=0、基线 rc=0、15/15 页哈希相符；证据索引 5/5，两份未跟踪 L1 报告未入档。
- 接受 D3：`docsync_diff.txt` 原为轮次 1 差分，终版已按 `f611a108..a7fb19d2` 重封；首轮 FAIL 报告
  `L1_独立复核报告_a6457155.md` 按惯例保持未跟踪。
