# HDL 定位与 gate 路线裁定包（2026-12-10，待裁定）

> 最新更新时间：2026-12-10。**只出方案，不施工**：本件不改代码、不跑仿真、不改判据/阈值/gate/生产件。
> 供主理人裁定 HDL 定位（P4 四工况的位姿前置）与安装态 `hdl_gate`/locloss 链的推进顺序。

## 0. 推荐（一句话）

**拆成两张卡，A 先行、B 后行**：先修 HDL 仿真定位初值/地图对齐（A），稳定后再补安装态
`hdl_gate` 与 locloss 链（B）。理由见 §3。

## 1. 事实基线（全部有据，未改读数）

1. **装配旧视图已修**（T-20261210-10，`238afe59`，L1 PASS `93a9f30a`）：最终代际
   `8139fc47…`/identity `39cb9f21…` 安装态三工况复跑 **`v8_nodes=9/9`、`cannot launch=0`、
   NODE 检查 9× ok**（此前缺失的 global/path_goal/local/mux3d 全部在册）；`render.json` 三例
   `ok:true`。证据 `evidence_p4_install/assembly_fix_2026-12-10/`（rerun3）。
   即：**装配层不再是阻塞**。
2. **HDL 发散仍在**（同上复跑）：`place est_gt_offset=31.544 m`（限 0.15）；装配就绪唯一红
   `/v8/local/pose window=0`；机器判定 **nav INVALID、cancel INVALID、obstacle FAIL**
   （obstacle 离线 A/A2/B/C/D 5/5 PASS、在线缺）；**locloss 缺 `hdl_gate`**、单独登记不混算。
   历史同型读数：rerun2 `32.404/9.999/9.999`、对齐探针 t+3 接近 (3.43,2.25)、t+10/-49 m、
   t+20/-382 m（矩阵 §6/§30、`evidence_p4_install/rerun2_2026-12-10/`）。
3. **`/hdl_odom` 链不是死的**：同链独立拉起后 `rostopic echo -n1 /hdl_odom` 得真实位姿
   （map→base_link），`stdbuf -oL rostopic hz` 实测 **约 9.85 Hz**；旧法
   `timeout 5 rostopic hz | grep` 因 SIGTERM 丢管道块缓冲造成**假阴性**（0 命中），
   不能作为“链死”证据（`assembly_fix_2026-12-10/rerun3/hdl_odom_liveness.txt`）。
4. **T-44 gate 合成源三态 PASS ≠ 安装态 locloss 链完整接入**：T-44 在三个代际绑定下验证
   `hdl_gate` 的**起/切/恢复三态 PASS**（合成注册模式 10 Hz + 真实 HDL 链 attach；该 launch
   无 raw 话题，已验证 `/hdl_odom→/hdl_odom_gated`），但 **locloss 读数仍 INVALID**（P4 回归
   的 locloss 用例依赖 `hdl_gate` 注入，安装态链路未完整接入、链无 BT/mux、`/cmd_vel` 无消息）。
   证据 `../00_v9.1_hdl_gate隔离_2026-12-08/README.md`、T-20261208-12/44 记录与矩阵 §8/§2b.6。

## 2. 问题拆解

- **P4 四工况（nav/obstacle/cancel/locloss）共同的前置是“可用的算法位姿”**：当前 HDL 定位
  未收敛（place 超限、`/v8/local/pose` 无流），四工况无法进入行为判据（INVALID/FAIL 均由此）。
- **gate 与 locloss 链是独立于估计器的一条工装链**：它决定 locloss 用例能否注入/恢复与判定，
  但它的**验收成立也依赖定位可用**（在发散定位上跑 locloss，恢复段仍无法有效判定）。
- 因此两者是“前置—后继”关系而非平行等价选项：A 解位姿，B 解工装；B 可以在 A 未定时开工，
  但 B 的出口验收要等 A 稳定后才能拿到有效读数。

## 3. 选项

| 选项 | 内容 | 优点 | 风险/代价 | 出口条件（建议） |
| --- | --- | --- | --- | --- |
| **A. 先修 HDL 仿真定位初值/地图对齐** | 针对 HDL 估计器在仿真域的初值/地图对齐问题做诊断与修复（候选切面：`/initialpose` 注入时序、`lite3.pcd` 与仿真世界几何对齐、HDL 参数/多分辨率初值假设、TF/外参链） | 直击当前唯一总阻塞：位姿不可用；修好后四工况才能真正进入判据 | 可能触及 HDL 估计器/地图初值（此前明确属“另裁”面，需授权与单变量纪律）；仿真域 HDL 曾被 M2-R2C 记录为“仿真验证终止”，需先证可修 | `place est_gt_offset ≤0.15 m` 且 `/v8/local/pose` 连续流；上述读数在**三轮独立启动**可重复（沿用可重复性协议），期间不得改判据/阈值 |
| **B. 先补安装态 `hdl_gate` 与 locloss 链** | 把 gate 注入/恢复接进安装态 locloss 用例链（gate 组件、BT/mux 通路、`/cmd_vel`、注入点与恢复复核），使 locloss 从 INVALID 变为可判定 | 工装面独立、可与 A 解耦推进；完成后 locloss 用例不再因“缺 gate”被记 INVALID | 不能解四工况的位姿阻塞；在 HDL 发散状态下 locloss 的恢复段仍可能无法有效判定（可能再得 INVALID） | locloss 用例可注入/恢复且**在 HDL 稳定后可复跑**；注入/恢复证据（停稳、恢复不自行复动）齐备；不改判据/阈值 |
| **C. 拆成两张卡，A 先行、B 后行（推荐）** | A 卡先立（定位初值/地图对齐修复），A 出口达成后 B 卡再立（gate+locloss 链补齐），各自独立 L1 | 单一变量、单战线纪律；避免在发散定位上反复拿 INVALID 空转；B 的验收天然可用 A 的稳定位姿做恢复判定 | 串行推进，日历时间稍长 | 两卡各自出口如上；A 出口未达前不启动 B 的验收面（B 卡可先写好方案但不施工） |

## 4. 推荐与理由

**推荐 C（拆两张卡，A 先行、B 后行）**：

1. **A 是唯一总阻塞**：四工况与 locloss 的有效判定都依赖可用位姿；先解 A 才能让后续任何
   行为判据有读数意义。
2. **B 先行会在发散定位上产出又一批 INVALID**：locloss 的“恢复后不自行复动”判据在定位
   不可用时无法成立，先做 B 大概率只是把 INVALID 换个名字。
3. **单战线与单变量纪律**：A、B 改动面不同（估计器/地图 vs 工装 gate 链），拆卡可以各自
   独立 L1、独立取证，避免混源。
4. A 修复一旦成功，B 的 locloss 验收可在同一稳定基线上一次拿到有效读数。

## 5. 待裁定问题

1. 是否授权 A 触及 HDL 估计器参数/地图初值/`/initialpose` 时序（此前属“另裁”面）？授权的
   边界（只读诊断 vs 可改参数）与单变量纪律如何限定？
2. A 的“地图对齐”以什么为权威真值（`lite3.pcd` 与仿真世界几何的既定映射 or 重新采集）？
3. B 的 locloss 链是否仍走 P4 回归的 `rosnode kill /hdl_gate` 注入面，还是按 T-44 的
   `hdl_gate` 组件接安装态 launch？
4. A 出口的“三轮独立启动”是否沿用 Stage A 的可重复性协议（预锁定、全过、任一次超限整轮
   另起）？
5. 两张卡是否都归属 R5-01 运行门禁工作包，验收绑定本专题证据目录？

## 6. 边界

- 本件不实施：不改 HDL 估计器/地图初值/gate/阈值/判据/生产件，不跑 Gazebo/四工况。
- 矩阵/出口评估中 HDL 行现状（§6/§30/§2b.6/§2b.9）不因本件变化；出口仍「未达」。
- 本件不复活 T-20261208-25（two_floor，human/blocked），与 two_floor 运行级规划件无关。

## 附：独立 L1 复核记录（T-20261210-14，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-14` / `7d9d178e1a1a60a5805002f03d5ce401d4e71c86`（12 位 `7d9d178e1a1a`）
- 复核日期：2026-12-10；方式：只读 + 抽核源值；未跑仿真；未 commit、未 push。

### 逐项结果表

| 验收项 | 结果 | 关键读数（命令/原件） |
| --- | --- | --- |
| 1. 四项事实（装配旧视图已修 / HDL 发散仍在 / `/hdl_odom` 非死链 / T-44 三态 PASS ≠ 安装态 locloss 链完整接入） | **PASS** | 逐条抽核见下「四项事实抽核」 |
| 2. 选项 A/B 与推荐 C（拆两张卡、A 先行 B 后行，≥1 处理由；A/B 各有出口建议与风险；无实施动作/参数改动） | **PASS** | §3 表格三列齐（内容 / 风险·代价 / 出口条件建议）；§4 四条理由；全文为方案语言，未落任何参数、判据、代码动作 |
| 3. 范围/卫生（仅新建 1 件、不跑仿真、无判据·阈值·gate·生产件改动、docs/lint 无新增红、只 commit 不 push） | **PASS** | `git show --name-status 7d9d178e` 仅 1 个 `A`（+77 行）；`git status --porcelain` 复核开始时为空；`git rev-list --count origin/main..main` = 18 |

### 四项事实抽核

1. **装配旧视图已修：成立。** `rerun3/{nav,obstacle,cancel}.stdout` 三例均含 `v8_nodes=9 (expect>=9)`（`driver.log` 载三例编排与 rc，节点读数在 stdout）；`grep -c "cannot launch" rerun3/ev/*_graph/graph.log` = **0/0/0**；三例 NODE 检查各 **9× `ok=True  ok`**（此前缺失的 global/path_goal/local/mux3d 均在册）；三例 `render.json` 均 `ok:true`；提交 `238afe59`（施工）、`93a9f30a`（L1 PASS）均在。
2. **HDL 发散仍在：成立。** place `est_gt_offset` = **31.544 / 9.999 / 9.999 m**（限 0.15）；readiness 唯一红 `TOPIC loc /v8/local/pose stream ok=False window=0`；机器判定 nav **INVALID**（缺 nav_arrival.json）、obstacle **FAIL**（离线 A/A2/B/C/D 5/5 PASS、在线=缺）、cancel **INVALID**（缺 cancel.json）；locloss 缺 `hdl_gate` 单独登记、不混算（`loc_stop.json` 缺）；rerun2 `32.404/9.999/9.999` 在册；对齐探针 t+3 (3.429, 2.254)、t+10 −49.015、t+20 −381.699 在矩阵 §6/§30 与 `evidence_p4_install/align_probe/align.out` 在册。
3. **`/hdl_odom` 链不是死的：成立。** `rerun3/hdl_odom_liveness.txt`：旧法 `timeout 5 rostopic hz | grep` = **0 命中**；`echo -n1` 得真位姿（`frame_id: map` / `child_frame_id: base_link`，rc=0）；`stdbuf -oL` 实测 **9.852 / 9.867 Hz**（约 9.85 Hz），旧法假阴性结论成立。
4. **T-44 gate 合成源三态 PASS ≠ 安装态 locloss 链完整接入：成立（口径注记见 N1）。** `../00_v9.1_hdl_gate隔离_2026-12-08/README.md`：管件三态（合成注册 10 Hz）PASS、真实链 attach 三态 PASS（9.97 Hz）、locloss **INVALID**（`mode_sim_hdl.launch` 无 BT/安全 mux/速度源、`/cmd_vel` 无消息、无 `localization_ok`、`/sim/odom_gt` 50 Hz 在）；矩阵 §8 同源同口径，出口评估 §2b.6 与之一致。

### 卫生与门禁读数

- `python3 scripts/dev/dev.py docs --check` → **rc=9**，唯一输出为既有「[fail] 04 段数 548 ≠ 期望 537」，与本件无关。
- `python3 scripts/dev/dev.py lint` → **rc=5**：范围 629 份（现行面）、断链 **40**、戳失真 **23**、空件 **0**（与父一致）；孤儿 **477**。本件文内无 markdown 链接（`](` 计数 0）、文内戳 2026-12-10 不旧于提交、且提交仅新增此 1 件 ⇒ 孤儿增量恰为自身 +1（476→477），证据/文档新增固有成本，**判非阻断**。
- 相对路径抽核（≥3 处，全部存在）：`../00_v9.1_hdl_gate隔离_2026-12-08/README.md`；`evidence_p4_install/assembly_fix_2026-12-10/`（含 `rerun3/hdl_odom_liveness.txt`、三例 stdout、READING、L1 报告）；`evidence_p4_install/rerun2_2026-12-10/`；矩阵 §6/§8/§30 与出口评估 §2b.6/§2b.9 在位，出口仍「未达」。
- 边界自查：文档头部与 §6 均明写「不实施、不跑仿真、矩阵/出口现状不变」；未复活 T-20261208-25（`.ai/TASKS.md` 记 ⛔ blocked / human，相符）。

### 发现

- **N1（部分成立，非阻断）**：事实 ④「T-44 在**三个代际绑定**下验证」措辞与证据不符——T-44 为单一安装代际 `1c678d77…` 下的**三重身份绑定**（build_key + `install.ready.json` sha256 `fc6ab30b…` + `identity.json` sha256 `edebd4c1…`）；README 与矩阵 §8 均无「三个代际」记载。主体结论（三态 PASS、locloss INVALID、不代表四工况）不受影响，后续行文建议改为「三重身份绑定」。
- **N2（部分成立，非阻断）**：事实 ② 对齐探针读数的括注为「矩阵 §6/§30、`evidence_p4_install/rerun2_2026-12-10/`」，原件 `evidence_p4_install/align_probe/align.out`（2026-12-08）未直接点出；矩阵 §6 已载同值、rerun2 READING 亦指向该件，可追溯性成立，属引注精度问题。

### 结论

- **`L1 PASS`**：验收 1–3 全过；blocking 0 件；N1–N2 非阻断（不改变事实基线与推荐）。

- 边界：除本节外未改任何文件；本节落盘后按坑17执行 `setfacl -m u:ros1-slam:rwx <本文件>`。