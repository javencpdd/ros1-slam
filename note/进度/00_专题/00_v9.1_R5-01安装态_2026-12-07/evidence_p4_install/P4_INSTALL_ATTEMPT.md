# P4 HDL 安装态三工况尝试（2026-12-08）

- 任务：`T-20261208-12`；代际 `ee805c11…`；外部安装态 `mode_sim_hdl` 链。
- 变更：`p4_regression.sh` 增加 `P4_WS_SETUP` / `HDL_INSTALL=1` 分支（跳过 asan；
  `place` 的 `/initialpose` 重初始化仍执行）；`p4_nav_hdl.sh` 支持安装 setup。
  默认 devel 行为不变。

## 1. 两跑读数

| 跑 | HDL 地图 | place GT err | est_gt_offset | 结果 |
| --- | --- | --- | --- | --- |
| nav1 | `sim_venue` | 0.000 m | **11.829 m**（限 0.15） | 前置拒绝；p4_nav_hdl rc=9（渲染失败） |
| nav2 | `lite3` | 0.000 m | **31.951 m**（限 0.15） | 前置拒绝；p4_nav_hdl rc=9 |

- 外部链本身可起：另一探针 `/hdl_odom` 约 10 Hz、零加载/spawn 错误
  （`evidence_p4_probe/P4_HDL_PROBE.md`）。
- 本卡的失败在 **HDL 估计与 world GT 的坐标对齐/初值**：`place` 已经
  teleport 到 (5.2,2.45) 并发布 `/initialpose`，但 `est_gt_ab_probe` 读到的
  偏移远大于 0.15 m；P4 判定链在进入四工况前按规则拒绝。
- `nav_graph` 另见 `GATE_FAIL: 渲染失败`；日志在 `nav1/nav2` 的 `nav_graph/graph.log`。
- 因此 **normal/obstacle/cancel/loc 四工况均未进入判定**；不能记 PASS/FAIL，
  也不能把外部链可启动当作 P4 通过。

## 2. 阻塞与退出

- 阻塞：安装态外部 HDL 链的地图/初值与 P4 world 起点未对齐；`p4_regression`
  的 asan 初始化路径（`/hdl/init_pos_*` + relay gate）在安装态没有等价替代。
- 责任：P4 运行门禁后继片（安装态 HDL 初始化 / 地图原点 / `hdl_gate`）。
- 退出：`place` 的 est_gt ≤0.15 m、`hdl_gate` 可注入后，再跑四工况；
  locloss 还需 raw→gate→hdl_odom 的 relay 设计。
- 本卡不改 LIO/阈值/生产代码；失败原件保留；不写 P4 PASS。

## 3. 文件

- `nav1/`、`nav2/`：console、setup/graph 日志、place 偏移。
- `evidence_p4_probe/`：HDL 链可出流探针。
## 4. 对齐探针（`align_probe/align.out`）

- 同一安装链、`map_name=lite3`，teleport 到 (5.2,2.45) 后发布 `/initialpose`：
  - t+3 s：HDL (3.429, 2.254)；GT (5.200, 2.450)；
  - t+10 s：HDL (-49.015, 11.795)；
  - t+20 s：HDL (-381.699, 24.458)；GT 恒定 (5.200, 2.450)。
- 判读：HDL 初值能靠近起点，但随后**持续发散**；`place` 的 est_gt 11.8/31.9 m
  是发散的读数，不是固定地图原点偏移。P4 四工况在此状态下不能进入判定。
- 新阻塞：HDL 仿真定位发散（与 LIO 发散同族，需算法/建图线处置）；
  `hdl_gate` 缺失另列。两者未解决前不跑 P4、不写 PASS。
