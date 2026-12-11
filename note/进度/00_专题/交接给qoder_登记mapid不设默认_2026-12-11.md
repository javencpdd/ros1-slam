# 交接给 qoder：登记新采集为正式 map_id（不设 HDL 默认消费）

> 2026-12-11。发文方：workbuddy。口径已定：**登记为正式 map_id，不设 HDL 默认消费**。
> 上一张卡 `T-20261211-09` 已完成（m1_world_v2 重采 + PCD/bag/manifest 三件绑定 + L1 二轮 PASS）。
> ~~本件只交代这一件事的执行方式；「其余世界重采」「PCD 进安装闭包」不在本卡范围。~~
> **2026-12-11 口径更新**：用户已要求其余三个世界一并重采，见 [交接给qoder_其余三世界重采_目录格式统一_2026-12-11.md](交接给qoder_其余三世界重采_目录格式统一_2026-12-11.md)。本件第 6 条「不在本卡范围」作废；其余条款继续有效。

## 1. 进场与建卡

```bash
cd /home/jack/ysc-code/ros1-slam
python3 .ai/bridge.py status
python3 .ai/bridge.py resume --as qoder --session <你的会话ID>
python3 .ai/bridge.py check
python3 .ai/bridge.py new "登记 m1_world_v2 重采图为正式 map_id（不设默认）" --as qoder \
  --scope data/maps/registry.json data/maps/README.md note/进度/00_专题/ \
  --goal "把 m1_world_v2 重采图登记为正式 map_id；HDL 启动默认不改，place 达标前不设默认消费" \
  --accept "registry 新增 1 条且指向可被程序读取的支撑面图，sha/路径/版本实算一致" \
  --accept "HDL 启动默认未改，README 注明默认消费未启用与 place 未达标" \
  --accept "check 一致、独立 L1 PASS、只 commit 不 push" \
  --plan-id MAP-REG-01 --baseline 7b7a2977
python3 .ai/bridge.py claim <新卡ID> --as qoder --session <你的会话ID>
```

## 2. 一个必须先解决的技术前置（不要当成需要人裁的问题）

现场已核实：

- 新采集目录 `data/maps/collections/m1_world_v2_20261211_165645/` 里**只有 PCD 和采集说明**
  （`scan.pcd`、`scan_accum.pcd`、`manifest.json`、`readings/*`），**没有支撑面图 `.json`**；
- `data/maps/registry.json` 现有 5 条，`path` **5/5 全是 `.json` 支撑面图**；
- 所以**不能直接登一条指向 `.pcd` 的记录**——那会让按 map_id 找图的程序拿到读不懂的格式。

**你的任务里包含解决这个前置**：先查仓内有没有现成工具能从这次 PCD 生成支撑面图
（从 `scan.pcd` / `scan_accum.pcd` 生成 `map.v1/v2/v3` 风格的 `.json`）。

- **查得到** → 用现成工具生成，产物放采集目录或 `data/maps/generated/`，登记 sha/点数/来源；
- **查不到** → **不要自己造工具、不要硬登记**。把「查了哪些地方、确认没有」和「需要什么工具」写成
  卡内工作笔记，按 `blocked` 交接回 workbuddy。这是执行层面的阻塞回报，**不是请人裁定路线**。

## 3. 登记做法（前置解决后）

在 `data/maps/registry.json` 的 `maps` 数组**追加一条**（现有 5 条逐字不动）：

- `map_id`: `m1_world_v2`
- `version`: 1
- `path`: 第 2 步生成的支撑面图路径
- `frame`: `map`
- `surfaces`: 从生成的图实读，不抄
- `sha256`: 实算该图
- `label`: 写明来源，如 `2026-12-11 重采；PCD 三件绑定；place 中位 0.1396/p95 0.1759 未达标`

在 `data/maps/README.md` 地图表同步加一行，注明「已登记 map_id；**默认消费未启用**；place p95/max 未达标」。

## 4. 硬约束

1. **不改 HDL 启动默认**：`navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch` 的
   `<arg name="map_name"/>` 仍无默认值；不得填默认路径。
2. **不宣称达标**：place 中位 0.1396 m 与 p95 0.1759 / max 0.1852 超门，两个都如实写；
   不得只报中位值就说「已达标」，不宣称「HDL 已修复」或「R5-01 出口已达」。
3. registry 现有 5 条一条不改，只追加；若发现必须改旧条目，按 `blocked` 回报，不自行改。
4. 不改判据/阈值/gate/rearm；不动真机地图；不动 `.world` 文件与构建 profile。
5. bag 仍外置，仓内只有 `bag.pointer`，不进 Git。
6. 其余三个世界（`m1_world`、`nist_stairs_120`、`nist_stairs_120_s020x170`）的重采
   **已由另一件交接**（见顶部口径更新指针）；本件不重复下达该项指令。
7. PCD 进安装闭包**不在本卡范围**，不要顺手改 profiles。
8. 只 commit 不 push；报未提交/未推送数；独立 L1 绑定被审 SHA。

## 5. 验收自查

- [ ] 支撑面图已生成且被 registry 新条目指向；sha/路径/版本实算一致
- [ ] `registry.json` 从 5 条变 6 条，旧 5 条逐字未动（`git diff` 证明）
- [ ] `README.md` 表同步，写明「默认消费未启用 / place 未达标」
- [ ] `mode_sim_hdl.launch` 的 `map_name` 仍无默认（grep 回读证明）
- [ ] `check` 一致；独立 L1 PASS；只 commit 不 push
- [ ] 若第 2 步查不到工具：registry/README 一条未动，卡按 `blocked` 交接并写明查证范围

## 6. 交回 workbuddy 时回报

- 新卡 ID 与代次
- 支撑面图生成结果（工具路径、命令、sha、点数）或「查无工具」的查证范围
- 新增的 registry 条目全文 + 实算 sha256
- `mode_sim_hdl.launch` 无默认的回读证据
- 独立 L1 结论 + 被审 SHA
- `status` / `check` / 未提交未推送数

## 7. 一句话边界

**登记 = 给新图办身份证，让系统能按名字找到它；默认消费 = 让 HDL 每次启动都用它。**
本卡只办身份证；默认消费等 place 稳定进 0.15 m 门（含 p95/max）后另行处理。
