# G5 地图注册表真实消费（2026-12-08）

- 任务：`T-20261208-10`；安装代际 `ee805c11…`。
- 只读探针：`scripts/verify/map_registry_probe.py`；无数据/代码修改。
- 安装态导入：
  - `nav_platform` → `<install>/lib/python3/dist-packages/nav_platform/__init__.py`
  - `nav_maps` → `<install>/lib/python3/dist-packages/nav_maps/__init__.py`
- 活动 app：`m2_far_est_r401c.yaml`（M2/FAR 图 fixture）。

## 1. 活动消费结果

- `map` 声明：`v8_m1_hdl@2`。
- registry sha：`f0cfe4a904b08820ec07242b1d40de1a4aad39d8fcc8804b3d65116eadb2d745`
- 实物 sha：`f0cfe4a904b08820ec07242b1d40de1a4aad39d8fcc8804b3d65116eadb2d745`
- **sha_match = true**；task `map` 为 `v8_m1_hdl@2`，与 app 一致。
- 结论：**G5 活动消费链在安装态成立**；解析器、注册表、地图文件三者一致。

## 2. 全表审计

- 注册表 11 条：**9 OK / 2 FAIL**。
- 未消费的历史偏差（本批不擅自改数据）：
  - `v8_m1_hdl@1`：`data/maps/generated/v8_m1_hdl_v1.json` 哈希不符（R0-02 G5 原始项）；
  - `ramp_scan10@2`：`data/maps/generated/r3_01_ramp/ramp_scan10_v2_fused.json` 哈希不符。
- 两者均未被活动 app 消费；`v8_m1_hdl@2` 已替代 v1。
- 处置：登记为数据面注册表债；修注册表须数据责任人/裁决，不在本卡改。

## 3. 边界

- 本卡证明“活动 app 的地图消费链”；不等价于“注册表 11 条全部有效”。
- 仿真结果不构成真机许可。

## 4. 文件

- `probe.json` / `probe.err`：安装态探针原始输出。
- `scripts/verify/map_registry_probe.py`：只读复跑入口。