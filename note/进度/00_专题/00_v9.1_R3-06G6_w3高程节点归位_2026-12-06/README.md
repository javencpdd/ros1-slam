# R3-06-G6 w3 高程节点按 v9.1 目标归位 perception（T-20261206-10）

> 基线：`97497ee2`（2026-12-06）。性质：目标归位＋设计合同路径锚点同步；能力状态不变（仍搁置，不投入）。
> 依据：用户待办清单第 4 项（G6 处置）；`00_v9.1_R3-06_阶段收口登记_2026-12-06` §2。

## 1. 处置裁定

- v9.1 签发目标（perception → `navigation/algorithms/perception`）取代 R278 在 `ws/src/30_perception`
  的落点；R278 落点留底文件按历史保留，不删改。
- 节点能力状态**不变**：仍为搁置件（#46/B6 未销），不投入、不接入构建闭包、不因此声称任何判据/能力。
- 只做三件事：目录归位、README 相对链接同步、设计合同 W5 的落点断言随目标树同步（语义不变）。
  W8-3 留底断言保持原样（留底仍点名该节点）。

## 2. 迁移与改动

| 项 | 读数 |
|---|---|
| 4 受管文件 `ws/src/30_perception/lite3_perception` → `navigation/algorithms/perception/lite3_perception` | CMakeLists/package.xml/w3_elevation_node.py 三件 sha256 全同；README 仅 `70_bringup` 相对链接锚点（`g6_sha_before/after.txt`） |
| 设计合同 `v_w3_terrain_design_contract.sh` | W5 `NODE_LANDED` 改新落点；`NODE_ALL` 搜索根增至 `ws/src`＋`navigation`（全盘唯一语义不变）；提示语注明 v9.1 归位与 R278 留底并存 |
| `scripts/verify/pyst_face.txt` | 移除旧 ws/src 条目（70→69），加刷新注记；PYST 实检 69 件 rc=0 |
| `ws/README.md` | `lite3_perception` 行改指目标目录，注明仍属搁置能力、不在构建闭包 |

## 3. 验证

- 节点 `--selftest`：`W3_ELEV_SELFTEST PASS=10 FAIL=0`（`g6_selftest.log`）。
- 合同 W5 联合判复算（ROOT=仓库）：`NODE_LANDED` 在位、`NODE_ALL=1`、`Y_SPEC=1` ⇒ `W5_JOINT_OK`；
  W8-3 留底在位且点名节点 ⇒ `W8-3_LANDING_OK`（`g6_contract_checks.txt`）；合同 `bash -n` 通过。
- PYST 69 件 rc=0（`g6_pyst.log`）；SYN 88 件 rc=0（`g6_syn.log`）。
- 双目标 plan：lite3 21/30、x86_sim 31/43，rc=0；`lite3_perception` 均不在闭包（`g6_plan_*.json`），
  故不触发代际重建，既有代际 `aaeb9104`/`b196871f` 不受影响。
- 活动受管树旧路径引用：pyst_face R280 历史刷新注记 1 处（非功能）；另 `scripts/gen_shell_pkgs.sh:7`
  的一次性脚手架键仍指旧壳包路径（既有债，R3-06H §7 已登记待 R4-07，D1）。
- 合同整卷在仓库布局下另有 W6/W7 两条 FAIL（W7 锚点件属既有债，见 R3-06H §7；W6 为旧布局口径），
  与本提交 W5/W8 断言无关（D3）；`pyst_face` 头部历史派生式与维护面长期不一致（本提交前即如此，D4），
  本次只按 ws/src `lite3_*` 派生面同步条目计数。

## 4. 作用域

- 卡作用域＋扩围登记：`阶段收口登记` README 的 G6 行在 docs(verify) 回填归位结论。
- 未改节点实现/能力语义、未改冻结判据/外参、未引入 ROS2、未启运行窗。

## 5. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。

## 6. 独立 L1 复核

- 复核单元 `l1-g6-r1`，session `243a85a3-61d3-533f-aedd-b96e844f73b6`；被审提交
  `84ed6cb68dc729c3b413fc3c22675e1d1573736f`；报告 `L1_独立复核报告_84ed6cb6.md`（本轮收口提交入库）。
- 总评：PASS（0 阻断，D1–D4）。18 件差异全在作用域/扩围；3 件字节全同、README 仅链接；旧目录消失、
  全仓仅新落点 1 份节点；selftest 10/10；合同 W5 联合判与 W8-3 复跑通过；PYST 69/SYN 88 rc=0；
  双 plan rc=0 且节点不在闭包；证据索引 10/10。
- 接受 D1–D4：D1 gen_shell_pkgs 既有债已补记；D2 阶段收口登记在 docs(verify) 回填；D3 合同 W6/W7
  既有 FAIL 已登记；D4 pyst_face 历史派生式口径已说明。
