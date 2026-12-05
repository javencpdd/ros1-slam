# R3-03C 独立 L1 复核（绑定 fa0517a6）

绑定提交 `fa0517a6c5eed23714b7e2b94f896c4c00db028d`；基线 `b6a9037986f231bc1e9f30bd790ea597ffae4305`（对比基线 5185790e）

- 复核方式：独立 L1，只读；未改动任何已跟踪文件，唯一落盘为本报告；未执行 commit/push
- 复核单元／会话：`qoder-l1-r303c-maps` / `l1-r303c-20261205`
- 复核时间：2026-12-05 13:38 CST
- 任务卡：`.ai/tasks/T-20261205-12.md`；证据目录：`note/进度/00_专题/00_v9.1_R3-03C_map_service迁移_2026-12-05/`
- 复核环境：宿主 Python 3.10.12（构建容器 3.8.10，见 §五）；所有复跑均加 `-B`，结束后工作树仍干净

## 〇、起始状态

```
$ git rev-parse HEAD
fa0517a6c5eed23714b7e2b94f896c4c00db028d
$ git status --porcelain
（空）
$ git log --oneline -3
fa0517a6 refactor(R3-03C): map_service 迁入 navigation/maps/navigation_maps_service
b6a90379 docs(verify): T-20261205-11 独立 L1 复核 5185790e（总评 PASS，接受文档订正）
5185790e refactor(R3-03B): elevation 迁入 navigation/algorithms/perception
```

判定：PASS（HEAD 与审计目标一致，工作树干净）。

## 一、范围合规

**判定：PASS**

证据：

```
$ git show --stat fa0517a6        # 32 文件，+706/−4
$ git show --name-status -M fa0517a6
R100 map_service.py  （旧 representation → navigation/maps/navigation_maps_service）
A    navigation/maps/navigation_maps_service/pyproject.toml
A    navigation/maps/navigation_maps_service/tests/__init__.py
R097 test_map_service.py / R095 test_map_service_s3.py（随迁）
M    representation/{map_bundle,map_router,map_node,delta_map_node}.py
M    navigation/platform/nav_platform/regression/regression.py
M    scripts/verify/{multi_layer_probe,same_xy_query_probe}.py
M    tooling/build/profiles.json
M    ws/src/navigation/verification/verification/catalog.py
M    6 个 representation/tests（扩围）
A    note/进度/00_专题/00_v9.1_R3-03C_map_service迁移_2026-12-05/（12 个证据文件：5 json / 3 log / 4 txt… 见下）
```

- 逐路径对照任务卡作用域：新包本体、4 个 representation 消费者、`regression.py`、`scripts/verify`、`profiles.json`、`verification/catalog.py`、`note/进度/00_专题` 全部在册，无越权。
- 6 个 representation/tests 文件在卡片原始白名单外，依据 `T-20261205-05` 工作笔记（2026-12-05 10:28:21）真人授权「后续同类纯路径迁移/构建引用/测试入口同步问题可登记精确扩围后自主修复」，README §一 已按该授权登记精确扩围面；本代理核对原文属实。
- 无第三方包改动（无 `ws/src/30_3rd/`、`20_localization/` 等路径）；无二进制；证据目录内仅 `.md/.json/.log/.txt`，符合「note/ 不放可执行代码」。
- 未发现迁移之外的实现语义变更：`map_service.py` 零行变更（§二）；测试体零变更（§二）；其余均为路径/注册/验证域同步（§三）。

## 二、字节等价（文件本体与测试体）

**判定：PASS**

证据：

```
$ git ls-tree b6a90379 ws/src/80_algorithm/v8_algorithm/representation/map_service.py
100644 blob 72c10b0d75a43d708c968217bb21f512b0662e66
$ git ls-tree fa0517a6 navigation/maps/navigation_maps_service/map_service.py
100644 blob 72c10b0d75a43d708c968217bb21f512b0662e66    （同 blob，R100，0 行变更）
$ git show fa0517a6^:ws/.../representation/map_service.py | sha256sum
a0816acb0efc30300deba6ddc7049d1c15f19d0cd72aabd5ad9a1b62ac9fd05c  -
$ sha256sum navigation/maps/navigation_maps_service/map_service.py
a0816acb0efc30300deba6ddc7049d1c15f19d0cd72aabd5ad9a1b62ac9fd05c    （与证据 pre/post 一致）
```

两份测试：diff 仅文件头与 sys.path 前导段（`parents[6]`→`parents[4]`、+geometry 行、+1 行注释）。测试体（自 `import map_service as svc` 起至 EOF）逐字节相同：

```
test_map_service.py     old body sha256 ef99cfbaf51ddc3144d0bf7f6032b29fa6ef99c8dce472485a51b4c237029a85
                        new body sha256 ef99cfbaf51ddc3144d0bf7f6032b29fa6ef99c8dce472485a51b4c237029a85   （相同）
test_map_service_s3.py  old body sha256 25f54f2e72dceba9e4546135842f40d9f2639118d57105d89dcb6861501c61c6
                        new body sha256 25f54f2e72dceba9e4546135842f40d9f2639118d57105d89dcb6861501c61c6   （相同）
```

证据哈希对应关系（全部复算一致）：

| 文件 | 证据值 | 本次复算 |
|---|---|---|
| pre `map_service.py` | a0816acb… | `git show fa0517a6^:<旧路径>` = a0816acb… |
| pre `test_map_service.py` / `_s3.py` | 726031d1… / a25ec4f1… | 与 b6a90379 内容一致 |
| post `map_service.py` | a0816acb… | 当前文件一致 |
| post `test_map_service.py` / `_s3.py` / `pyproject.toml` | b37ca52e… / fd02a396… / 8784d605… | 当前文件一致 |

迁移后直跑（新位置）：`test_map_service` 11 项 + `test_map_service_s3` 10 项 = **21 tests OK**，与 `unittest_map_service_after_migration.log` 一致。新位置模块解析探针：

```
$ cd navigation/maps/navigation_maps_service/tests && python3 -B（按测试同型前导 import）
map_service : .../navigation/maps/navigation_maps_service/map_service.py
support_map : .../navigation/algorithms/common/geometry/support_map.py
contract    : .../navigation/interfaces/navigation_interfaces/validator.py
```

## 三、消费者同步与旧路径清理

**判定：PASS**

- `git grep -n "representation/map_service"` 功能性代码 0 处；命中全部为文档/历史快照：
  - `navigation/interfaces/README.md:32`（历史说明：该文件已改 `import navigation_interfaces.validator`，不属可执行引用）；
  - `note/计划书v9.1/*`（GitHub 固定提交 permalink 的历史链接）、`note/进度/*`（历史证据快照）。
- 上述与 README §二 登记逐条一致；另 `ws/src/80_algorithm/v8_algorithm/representation/README.md:47` 存在旧运行命令死链（`…/nav_platform/representation/test_map_service.py`），不在上述 grep 式覆盖内，但已在 README §五.3 作为 E 切片义务登记，属实。
- 消费者 diff 全部为前导段：4 个 representation 模块 + `regression.py` + 2 个 `scripts/verify` 探针，只加注释与 `sys.path`（`parents[5]`/`parents[4]` 换算正确，实测解析到仓根）。
- 6 个扩围测试文件：`git diff` 均为 **0 删除**、仅 3–4 行插入；把插入行剔除后与旧提交逐字节相等（脚本复原哈希一致），测试体零变更。
- 验证入口：`catalog.py` `mapping.map_service` cwd 改为 `navigation/maps/navigation_maps_service/tests`，`mapping.elevation_router` pythonpath 增补 `navigation/maps/navigation_maps_service`；与基线 catalog 对照仅此两处映射变化。
- 单套件 verbose 实跑证实 cwd/命令自洽：

```
$ … verify mapping --only mapping.map_service --verbose
status PASS rc 0；cwd = .../navigation/maps/navigation_maps_service/tests
command = ['/usr/bin/python3', '-m', 'unittest', 'test_map_service']；Ran 11 tests … OK
```

## 四、受影响验证实跑（亲自复跑）

**判定：PASS**（无 INVALID/超时）

| # | 命令 | rc | 读数 | 与证据/基线比对 |
|---|---|---|---|---|
| a | `cd 仓根 && PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify mapping` | 1（verdict 退出码，含既有红） | counts `{PASS:8, FAIL:1, INVALID:0, NOT_RUN:0, actual:9, expected:9}`，verdict FAIL，仅 `mapping.map_bundle` FAIL rc=1 | 与 `mapping_plan_after_migration.json` 9/9 同状态同 rc；与 R3-03B 基线（5185790e 证据）逐套件 **DIFF: NONE**；`run_spec.spec_id` 三方均为 `mapping:host_full:58d65eb4ab56` |
| b | `… verify mapping --only mapping.map_bundle --verbose` | 1 | FAIL rc=1；3 个 ERROR 均为 `FileNotFoundError: …/nav_platform/src/fixtures/map_single_floor.json` | 与基线既有红态同因（fixture 缺失），本片未引入 |
| c | `cd navigation/maps/navigation_maps_service/tests && python3 -B -m unittest test_map_service test_map_service_s3` | 0 | `Ran 21 tests … OK`（11 + 10） | 与 `unittest_map_service_after_migration.log`（21 OK）一致 |

逐套件读数（本次直跑）：map_service PASS / map_bundle FAIL / map_cache_delta PASS / elevation_router PASS / multi_map PASS / semantic PASS / open_data PASS / occupancy PASS / support_map PASS。

## 五、构建/安装代际读数复算

**判定：PASS**

代际目录：`workspaces/navigation/x86_sim/x86_64/f8253936599c6b5bf3e94959fc93d061f45a63a8af2f21760331c75acdb41b44/`

```
$ sha256sum <gen>/identity.json        3f1789ec9479c9f2f784e11f44486362e6eaf32d270438d48b6e46026b03b47d
$ sha256sum <gen>/install.ready.json   c1d871c6f44dd129663506adc6766a8d92bdf516952b864f3a72e5a82c06e99e
（`cmp` 与证据 generation_identity.json / generation_install_ready.json 逐字节相同）
```

- `profiles_sha256` 复算：`sha256(tooling/build/profiles.json)` = `d0e8086571c8166ae34177d053d19893000694c4e07b1f971b3571b61212b747`，与 identity 两处记载一致（本片新增 `map_service` 键导致变化，属预期）。
- install.ready 三哈希逐项复算：`identity_sha256` 3f1789ec… ✓；`setup_sha256` 42e35f97… = `sha256(<gen>/install/setup.bash)` ✓；`python_inventory_sha256` 267125a3… = `sha256(<gen>/install/python_packages.sha256)` ✓。
- 安装字节 vs 源码：`<gen>/install/lib/python3/dist-packages/map_service.py` sha256 = `a0816acb…`（与源码一致）；`devel/lib/python3/dist-packages/map_service.py` 同值；`python_packages.sha256` 内 `a0816acb…  map_service.py` 在册。
- dist-info：`navigation_maps_service-0.1.0.dist-info/top_level.txt` 内容 `map_service`（键=顶层可导入名自洽）。
- 独立加载探针（本机复跑，/tmp，`env -u PYTHONPATH PYTHONPATH=<gen>/install/lib/python3/dist-packages`）：
  `import map_service` rc=0 且 `__file__` 落该代际 `dist-packages`；`import map_service, support_map, v8_grid` 三者同落 `dist-packages`，rc=0（与 `IMPORT_CHAIN_RC=0` 一致）。
- 持久构建日志 `workspaces/r303c_build.log` 末段实测含 `BUILD_SH_RC=0`、`VERIFY_RC=0`、`IMPORT_CHAIN_RC=0`、`R303C_BUILD_DONE`；`build_log_excerpt.txt` 与日志对应行一致。构建器产物断言代码接受单文件模块（`built/<name>.py`，`scripts/build/target_workspace.py:567-571`），本片 `built/map_service.py` 形态通过。

## 六、验收标准逐条核对（`.ai/tasks/T-20261205-12.md`，8 项）

| # | 验收标准 | 判定 | 复算读数/依据 |
|---|---|---|---|
| 1 | map_service.py 迁入新目录，实现体 sha256 与迁移前逐位一致 | PASS | R100 同 blob `72c10b0d…`；前后 sha256 均 `a0816acb…` |
| 2 | 两测试迁入新 tests/，仅文件头与 sys.path 前导段改写，测试体零变更 | PASS | 测试体哈希两侧相同（ef99cfba… / 25f54f2e…）；21 tests OK |
| 3 | 全部消费者路径同步；安装态探针 import rc=0 且解析到 dist-packages | PASS | 4 模块+回归+2 探针+catalog 已同步；探针 rc=0 落 `install/lib/python3/dist-packages`（证据+本机复跑） |
| 4 | 旧路径功能性引用 grep 0；非功能性注记逐条登记 | PASS | 功能性 0 处；interfaces/README、note 历史、representation/README:47 均已登记（§三） |
| 5 | 新发行注册键=顶层可导入名，构建产物断言通过 | PASS | `packages=[]`、`py-modules=["map_service"]`；profiles 键 `map_service`；top_level.txt=`map_service`；VERIFY_RC=0 |
| 6 | mapping 9 套件与 map_service 两测复跑入证据，与基线 5185790e 逐套件 DIFF: NONE | PASS | 8 PASS+1 FAIL rc=1；逐套件 rc/status 对证据与基线均 DIFF: NONE；21 OK |
| 7 | 新代际构建安装成功，记录 build_key 与 install.ready 三哈希，安装字节与源码一致 | PASS | build_key f8253936…；identity 3f1789ec…、setup 42e35f97…、inventory 267125a3… 全部复算一致；安装字节 a0816acb… |
| 8 | 独立 L1 复核绑定最终 HEAD，报告单独提交 | PASS（绑定）/待提交 | 报告绑定 `fa0517a6…` 并落盘本文件；按只读复核纪律本代理不 commit，「单独提交」为编排方收口动作，提交后本项闭合 |

## 七、发现与建议

低风险（文档/簿记，不构成 FAIL，不代改）：

- **D1（§五.2 措辞补全）**：`map_service.py:26` 的 geometry 源码树回退在新位置实测解析为 `/home/jack/navigation/algorithms/common/geometry`（不存在，防御式空操作）；无 geometry 路径直连 import 会 `ModuleNotFoundError: support_map`，当前全部在仓消费者（两测试自插入、catalog pythonpath、安装态 dist-packages）均已补足。README §五.2 已登记 E 切片，建议补一句「文件内注释仍为 R3-03A 旧语境（'回退指向新位置'），与新位置事实不符，E 切片一并订正」。
- **D2（§二 清单完整性）**：`migration_inventory.txt` 为提交前早期快照（自含 `??` 自身），实际提交另有 11 项未入快照：`test_delta_map.py`、`test_multi_map_node.py` 及 9 个后生成证据文件。与 R3-03B D2 同例；建议注明快照时点或 E 切片重生成。
- **D3（§一 行数精确化）**：6 个扩围文件中 `test_map_bundle.py` 仅新增 2 行 `sys.path` + 1 行注释，其余 5 个为 3 行 `sys.path` + 1 行注释；「新增三行」措辞可改为「2–3 行 sys.path 与一行注释」。
- **D4（检索式覆盖）**：`old_path_reference_grep.txt` 仅含 `representation/map_service` 与 `import map_service` 两式，未覆盖旧测试路径变体；`representation/README.md:47` 死链已在 §五.3 单独登记，结论不受影响；后续迁移可把 `test_*.py` 旧路径并入 grep 式。

加固（可选，均不阻塞本片）：

- **D5**：`mapping.map_service` 套件 pythonpath 仍只列 `navigation/interfaces`，geometry 依赖由测试文件自插入承担（本片已验证通过）；如希望套件声明自洽，可在 catalog 同步登记 geometry（保持与 `elevation_router` 风格一致）。

非本片新增（存量观察，仅记录，不作判据）：

- **D6**：`map_service.py:33` 契约包回退循环候选 `_p/'navigation'/'navigation'/'interfaces'` 疑为历史笔误，实际难以命中；因「实现体字节等价」约束原样保留，且所有在仓消费者/安装态均显式提供 interfaces 路径，当前无功能影响。可并入未来 E 切片审视。

## 总评

**PASS**

- 8 项验收标准全部满足（第 8 项「报告单独提交」为编排方收口动作，报告已按绑定要求落盘）；本代理实跑与提交证据、R3-03B 基线在 mapping 9 套件上 **DIFF: NONE**，无新增红态、无状态漂移、无 INVALID；map_service 两测 21 OK。
- `map_service.py` 迁移前后同 blob、sha256 `a0816acb…` 逐位一致；安装态（install/devel/dist-info 清单）与源码逐字节一致，独立加载解析到代际 `dist-packages`。
- 消费者与验证入口同步完整，旧路径功能性引用 0 处，非功能性注记均有登记；几何回退空操作与语义资产归属（`navigation/algorithms/perception/semantic/`，非 Maps）均按要求登记/纠正。
- 代际 f8253936 的 identity/install.ready/三哈希可从提交树与代际实物全部复算；构建日志三项 rc=0。
- 遗留仅 4 条低风险文档/簿记建议（D1–D4）与 1 条可选加固（D5），均不构成 FAIL。

---

复核收尾：本次唯一落盘为本报告（未跟踪），未 commit/push；工作树其余部分保持干净。
