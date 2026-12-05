# R3-03C · map_service 迁入 navigation/maps/navigation_maps_service（2026-12-05）

卡片：`T-20261205-12`（qoder，代次 1）。基线：`b6a9037986f231bc1e9f30bd790ea597ffae4305`。

## 一、切片职责与扩围登记

- **职责裁定**：`map_service.py` 属「地图内容/版本/增量服务」（设计书 03 第 46 行「可选版本/查询/增量服务」；施工计划第 87 行 W 列 `A:representation/map_service.py`；「地图资产管理与视图代码归 `navigation/maps/`」）→ 目标 `navigation/maps/navigation_maps_service/`，以纯 Python 发行 `navigation-maps-service`（`py-modules=["map_service"]`）接入构建，注册键＝顶层可导入名 `map_service`。
- **本卡作用域外、经既有授权登记扩围的纯路径/测试入口同步**（依据 `T-20261205-05` 常设授权：纯路径迁移、构建引用及测试入口同步问题，登记精确扩围后自主修复）：
  - `ws/src/80_algorithm/v8_algorithm/representation/tests/test_map_bundle.py`
  - `ws/src/80_algorithm/v8_algorithm/representation/tests/test_map_cache.py`
  - `ws/src/80_algorithm/v8_algorithm/representation/tests/test_map_delta.py`
  - `ws/src/80_algorithm/v8_algorithm/representation/tests/test_map_router.py`
  - `ws/src/80_algorithm/v8_algorithm/representation/tests/test_delta_map.py`
  - `ws/src/80_algorithm/v8_algorithm/representation/tests/test_multi_map_node.py`
  - 改动仅限各文件 sys.path 前导段（2–3 行）与一行注释（`test_map_bundle.py` 为 2 行 sys.path + 注释，其余 5 个为 3 行 sys.path + 注释），测试体零变更（L1 D3 订正）。
- **非目标**：不重构 map_router/map_bundle/map_cache/语义地图等其余 maps 资产（留 R3-03D）；不改 `map_service.py` 字节。

## 二、迁移清单与哈希

| 动作 | 旧路径 | 新路径 | 说明 |
|---|---|---|---|
| `git mv` | `ws/src/80_algorithm/v8_algorithm/representation/map_service.py` | `navigation/maps/navigation_maps_service/map_service.py` | **字节等价**：迁移前后 sha256 均 `a0816acb0efc30300deba6ddc7049d1c15f19d0cd72aabd5ad9a1b62ac9fd05c` |
| `git mv` | `ws/src/80_algorithm/v8_algorithm/representation/tests/test_map_service.py` | `navigation/maps/navigation_maps_service/tests/test_map_service.py` | 仅文件头注释与 sys.path 前导段按新位置改写（`parents[6]`→`parents[4]`，+geometry 行），测试体零变更 |
| `git mv` | `ws/src/80_algorithm/v8_algorithm/representation/tests/test_map_service_s3.py` | `navigation/maps/navigation_maps_service/tests/test_map_service_s3.py` | 同上 |
| 新增 | — | `navigation/maps/navigation_maps_service/pyproject.toml` | `name="navigation-maps-service"`、`packages=[]`、`py-modules=["map_service"]` |
| 新增 | — | `navigation/maps/navigation_maps_service/tests/__init__.py` | 空 |

- 迁移前哈希：`pre_migration_sha256.txt`；迁移后哈希：`post_migration_sha256.txt`。
- `migration_inventory.txt` 为提交前早期快照（不含其后生成的两份最终测试前导改写与 9 个证据文件；自含 `??` 条目）；完整清单以提交 `fa0517a6` 的 `git show --name-status -M` 为准（L1 D2）。
- 消费者路径同步（均只加注释 + 两/三行 sys.path，不改逻辑）：
  - `representation/map_bundle.py`、`map_router.py`、`delta_map_node.py`、`map_node.py`（map_node 补 sys/pathlib 前导）
  - `navigation/platform/nav_platform/regression/regression.py`（追加 geometry 与 maps-service 两行）
  - `scripts/verify/multi_layer_probe.py`、`same_xy_query_probe.py`（入口元组加 `'navigation/maps/navigation_maps_service'`）
  - 上述六个 representation/tests 文件（见 §一 扩围）
- 验证入口：`ws/src/navigation/verification/verification/catalog.py` 中 `mapping.map_service` 套件 cwd 改为 `navigation/maps/navigation_maps_service/tests`；`mapping.elevation_router` pythonpath 增补 `navigation/maps/navigation_maps_service`。
- 构建注册：`tooling/build/profiles.json` 新增 `"map_service": "navigation/maps/navigation_maps_service"`（构建产物断言按 `built/map_service.py` 通过）。
- `map_service.py` 内部 `HERE.parents[4]` 的 geometry 源码树回退在新位置解析为仓外路径（安装态由 dist-packages 提供，为防御式空操作）；按「实现体字节等价」要求保持原样，登记为 E 切片欠账（见 §五）。
- 旧路径检查（`old_path_reference_grep.txt`，两式：`representation/map_service` 与 `import map_service`）：功能性引用 0 处；剩余均为非功能性注记：`navigation/interfaces/README.md:32`（历史说明）、`note/计划书v9.1/*`（历史链接）、`note/进度/*`（历史证据快照）。旧测试路径变体不在上述两式覆盖内，`representation/README.md:47` 死链单独登记于 §五.3（L1 D4）。

## 三、回归（源码树视图）

入口：`PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify mapping`。

| 套件 | 基线（R3-03B，`5185790e`） | 本片 | 结论 |
|---|---|---|---|
| mapping 计划（9 套件） | 8 PASS + `mapping.map_bundle` FAIL，rc=1 | 同左，逐套件 DIFF: NONE | PASS（与基线等价） |

- 逐套件读数：map_service PASS / map_bundle FAIL / map_cache_delta PASS / elevation_router PASS / multi_map PASS / semantic PASS / open_data PASS / occupancy PASS / support_map PASS。
- `map_bundle` FAIL 为既有红态（基线即红），归 R3-03 后续切片。
- map_service 两测直跑（新位置）：21 tests OK（`unittest_map_service_after_migration.log`）。
- 原始 JSON：`mapping_plan_after_migration.json`。

## 四、构建与安装代际

- 构建环境：`ros1-slam:noetic-sim-builder`，`--environment-sha256 3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86`；持久日志 `workspaces/r303c_build.log`，摘录见 `build_log_excerpt.txt`。
- 代际：build_key `f8253936599c6b5bf3e94959fc93d061f45a63a8af2f21760331c75acdb41b44`。
- 读数：`BUILD_SH_RC=0`、`VERIFY_RC=0`、`IMPORT_CHAIN_RC=0`（安装态 `import map_service, support_map, v8_grid` 全部解析到本代际 `install/lib/python3/dist-packages/`）。
- identity（`generation_identity.json`，sha256 `3f1789ec9479c9f2f784e11f44486362e6eaf32d270438d48b6e46026b03b47d`）：profiles_sha256 `d0e80865…`（因本片新增 `map_service` 键而变化，属预期）。
- install.ready（`generation_install_ready.json`，sha256 `c1d871c6…`）：identity `3f1789ec…`、setup `42e35f97…`、python_inventory `267125a3…`。
- 安装字节与源码一致：`install/lib/python3/dist-packages/map_service.py` 与 `navigation/maps/navigation_maps_service/map_service.py` sha256 同为 `a0816acb…`（`installed_sha256.txt`）。
- 独立加载探针：在 `/tmp` 下 `env -u PYTHONPATH PYTHONPATH=<代际>/install/lib/python3/dist-packages python3 -c "import map_service"` rc=0，`map_service.__file__` = 本代际 dist-packages（`installed_import_probe.log`），无源码树回退参与。

## 五、剩余义务

1. `mapping.map_bundle` 既有红态（fixture 路径）→ R3-03 后续切片（与 R3-03B §五 R1 一致）。
2. `map_service.py` 内部 geometry 回退段在新位置解析仓外（防御式空操作）→ E 切片订正；文件内注释仍为 R3-03A 旧语境（"回退指向新位置"），与新位置事实不符，E 切片一并订正（L1 D1）。
3. `representation/README.md:47` 旧测试路径死链 → E 切片（并 `map_service.py` 行链接跟进）。
4. `navigation/interfaces/README.md:32` 历史注记保留不改。
5. 语义感知及支撑、障碍转换（`semantic_map.py`、语义桥等）按已复核归属迁入 `navigation/algorithms/perception/semantic/`（不归 Maps）；本卡早期工作稿曾误写入 Maps，按 2026-12-05 指令纠正。
6. 可选加固（L1 D5/D6，不阻塞）：`mapping.map_service` 套件可在 catalog pythonpath 显式登记 geometry（现由测试自插入承担）；`map_service.py:33` 契约包回退候选 `_p/'navigation'/'navigation'/'interfaces'` 疑为历史笔误，并入 E 切片审视（字节等价约束下原样保留）。

## 六、下一片

R3-03D：语义感知及支撑/障碍转换迁入 `navigation/algorithms/perception/semantic/`；地图缓存/增量/路由/打包（map_router/map_bundle/map_cache）仍归 `navigation/maps/`，另立切片。前置：本卡收口。
