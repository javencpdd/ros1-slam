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