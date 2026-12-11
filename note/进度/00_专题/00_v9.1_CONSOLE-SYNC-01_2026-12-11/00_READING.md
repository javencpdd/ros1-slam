# console world_registry 同步现状（T-20261211-15，2026-12-11）

> 最新更新时间：2026-12-11。动因：用户指出 `subprojects/console/console/world_registry.json`
> 未更新。另存在 workbuddy 窄口径交接件《交接给qoder_世界注册表sha纠偏_2026-12-11.md》
> （只改 `m1_world` sha＋`updated`）；**用户在二选一中明确选择「同步现状」**：修 sha、移除已删
> PCD/2D 条目、重生成派生场景与 maps.json、同步修测试断言。本卡按用户选择执行，并保持
> `.world`、`data/maps/registry.json`、collections 零改动。

## 1. 问题与根因（改前读数 `before.txt`）

- `world_registry.py --check`：**FAIL** `m1_world: sha256 mismatch (registry fb52d5e6…, actual 6da40073…)`；
  `test_world_registry`：`Ran 4 tests, FAILED (failures=1)`。
- 根因：`m1_world.world` 在 `61cc5fe9`（R4-01C，2026-12-06）加 x 法向特征墙后未同步注册表
  （注册表最后提交 11-14）；`fb52d5e6…` 是 10-09 旧值。其余 16 个世界 sha 与实物一致。
- 第二类陈旧：`maps` 绑定与派生 `maps.json` 仍列已删 PCD/2D 条目
  （`mapped_m1`、`m1_world_synth_v1`、`mapped_nist`、`lite3` 2D），与 T-20261211-05/06 的清空态冲突。

## 2. 改动

1. `world_registry.json`：`--update-shas`（17 条复算，**仅 m1_world 值变化**：`fb52d5e6…`→`6da40073…`；
   `updated` → `2026-12-11T19:17:22+08:00`）；移除上述 3 条死 PCD 绑定（`nist_stairs`、`two_floor_nav`
   两条有效绑定保留）。其余世界条目逐字节未动。
2. `ui/assets/data/worlds/*.json`＋`worlds.json`：`build_world_scenes.py` 全量重建（16 份仅
   `generated` 时间戳变化；`m1_world` 场景同步为 9 盒/新 sha）。
3. `ui/assets/data/maps.json`：`build_maps_index.py` 重生成 → 仅剩 `two_floor_nav`、`nist_stairs`
   两条有效条目（`lite3`/`mapped_m1`/`m1_world_synth_v1`/`mapped_nist` 随文件消失）。
4. `ops/test_world_registry.py`：移除对已删 id 的硬编码断言，改为「死 id 不得出现在 bindings/maps」
   的断言；绑定一致性循环保留。

## 3. 改后读数（`after.txt`）

- `world_registry.py --check` → **PASS** 17 worlds, 2 maps, 16 stack bindings。
- `test_world_registry.py` → **Ran 4 tests, OK**。
- `py_compile`（registry/build 两器/测试）→ OK；`maps.json`/`worlds.json` JSON 可解析。

## 4. 边界

- 未改任何 `.world`、未改 `data/maps/registry.json`（仍 5 项）、未改 collections、未展示 collections、
  未改 `mode_sim_hdl`、未 push。
- 未运行 `check_console.sh` 的服务/curl 段（需起服务）；已跑其中与注册表/派生资产/语法相关的等价检查。

## 5. 证据

```
before.txt            改前 check/test 读数
update_shas.txt       --update-shas 输出
build_maps_index.txt  重生成 maps.json 输出（2 条）
after.txt             改后 check/test/py_compile
diffstat.txt          改动面与 HEAD
```

独立 L1：`note/进度/00_专题/00_v9.1_CONSOLE-SYNC-01_2026-12-11/L1_独立复核报告.md`。
## 6. 复核记录与口径注记（2026-12-11）

- 独立 L1：**PASS**（审 70455340；N 项非阻断：diffstat 记的是改动前 HEAD 9f41b9c9、
  `build_maps_index.py` 仍残留 3 条死 PCD 规则、服务级 console 展示未跑、lint 旧「36」口径）。
- 观察：复核期间 workbuddy 在旧交接件《世界注册表sha纠偏》上留下**未提交**作废批注，指向
  《世界注册表全量纠偏》（截至收口该文件尚未落盘），称注册表 17 条 path 前缀
  `ws/src/` 需改 `subprojects/simulation/ws/src/`、且磁盘部分世界未登记。本卡按用户
  「同步现状」选择执行（sha/死绑定/派生资产），不处理 path 口径与未登记世界——
  该两项留给后续全量纠偏卡；workbuddy 未提交批注未纳入本卡提交。
- diffstat.txt 中 HEAD 行记录的是生成时的父提交（9f41b9c9）；本卡提交为 70455340。
