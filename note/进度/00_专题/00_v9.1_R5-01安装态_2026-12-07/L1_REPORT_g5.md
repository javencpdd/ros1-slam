# L1 复核 · R5-01 G5 安装态地图注册表真实消费 · ac554282

- 被审提交：`ac55428208fa4f8303cbebdeabedfe4b139283a0`
  （test(R5-01): G5 安装态地图注册表真实消费）。
- 任务卡：`T-20261208-10`；安装代际 `ee805c1189edb19224090f6903dbff4b56559b289dbb1c85727a357b5c45a2ed`。
- 审验方式：独立 L1 子代理、只读复核；逐件读原件，并在 `ros1-slam-sim` 容器内
  对代际 `ee805c11…` 安装树独立复跑探针、复算注册表 sha，2026-12-08；
  主代理未参与判断。
- 结论：**PASS（11/11，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show --name-status ac554282` 共 5 件 —— 1 件脚本
   `scripts/verify/map_registry_probe.py`，其余 4 件全在
   `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/`（矩阵 1 处增量、
   `evidence_g5/` 的 md/json/err）；与任务卡作用域一致。无 `data/maps`、
   `registry.json`、`navigation/` 代码改动，`.ai/TASKS.md`/`HANDOFF.md`/`state.json`
   未动，工作树干净。
2. **安装代际 PASS**：`workspaces/navigation/x86_sim/x86_64/ee805c11…/`
   存在 `identity.json`、`install.ready.json`、`install/`；`identity.json`
   实算 sha256=`fb36267d…` 与 `install.ready.json` 的 `identity_sha256` 一致，
   `generation.build_key`=`ee805c11…`；`install/lib/python3/dist-packages/`
   含 `nav_platform/`、`nav_maps/`。安装件与源码同 sha：
   `nav_maps/registry.py`=`d7d90049…`、`nav_platform/assembly/app_config.py`=`7213075e…`。
3. **安装态导入 PASS**：在 `ros1-slam-sim` 容器 source 该代际
   `install/setup.bash` 后独立复跑，`nav_platform`、`nav_maps` 的 `__file__`
   均为 `…/ee805c11…/install/lib/python3/dist-packages/{nav_platform,nav_maps}/__init__.py`；
   复跑 stdout 与提交的 `probe.json` **逐字节相同**（`diff` 为空）。
4. **活动消费 PASS**：fixture `m2_far_est_r401c.yaml` 声明
   `map: {id: v8_m1_hdl, version: 2}`、`map_registry: data/maps/registry.json`、
   `task: data/maps/generated/m2_far_est_v1_task.json`；安装 `app_config.load_app`
   经 `map_registry.get_map` 解析出 `map_entry`=`v8_m1_hdl@2`、
   `map_path`=`data/maps/generated/v8_m1_hdl_v2.json`；task 文件 `map` 为
   `v8_m1_hdl`/`map_version` 2，加载器 `E_APP_TASK_MAP` 校验通过（app_config.py
   :73/:80-81），图文件存在于安装 share（:85 未触发）。
5. **sha 核对 PASS**：独立 `sha256sum data/maps/generated/v8_m1_hdl_v2.json`
   =`f0cfe4a904b08820ec07242b1d40de1a4aad39d8fcc8804b3d65116eadb2d745`，
   与 registry 条目、探针 `registry_sha256`/`actual_sha256` 三者一致，
   `sha_match=true`；task `map` 同版 v2。
6. **全表审计 PASS**：独立 Python 复算 `data/maps/registry.json` 全部 11 条：
   **9 OK / 2 FAIL**，与探针一致。两条实际/注册值确实不同：
   `v8_m1_hdl@1` 实物 `e92ccbae…` ≠ 注册 `a490d11a…`；
   `ramp_scan10@2` 实物 `0051380e…` ≠ 注册 `7f19f690…`；报错均为
   `E_MAP_SHA`（registry.py:90-92），两者均未被活动 app 消费。
7. **文档边界 PASS**：`G5_MAP_CONSUMPTION.md` §2 明列 11 条 9 OK/2 FAIL 与
   两条未消费偏差、登记数据债不擅改；§3 明写“本卡证明活动 app 的地图消费链；
   不等价于注册表 11 条全部有效”，并注明不构成真机许可。矩阵 G5 行
   `PASS（活动消费链）` 同步给出 9/11 与两条偏差（R5-01_RESULT_MATRIX.md:101）。
8. **无虚假 PASS/正式出口 PASS**：矩阵 §6 仍明判“R5-01 未达正式出口”
   （:94）；G5 的 PASS 限定为活动消费链，未把 2 条 FAIL 洗成全表有效，
   未改注册表或地图数据以凑 PASS。
9. **原始输出/退净 PASS**：`probe.err` 为 0 字节，容器复跑 stderr 0 字节；
   探针仅读文件与哈希、只 print，无写调用；其依赖链
   `app_config/execution/surface_resolver/config/registry` 亦无写调用。
   复核前后 `git status` 干净，安装树/数据面未新增 `__pycache__`、`*.pyc`
   或未跟踪生成件。
10. **可复跑 PASS**：宿主机（仓库内安装树）与容器两次独立复跑均成功；
    容器在 source `ee805c11…/install/setup.bash` 且清理陈旧
    `NAV_INSTALL_PREFIX` 后，输出与证据逐字节一致；将
    `NAV_INSTALL_PREFIX` 指向该代际 install 亦逐字节一致。
11. **任务卡验收对照 PASS**：安装包/app_config 解析活动地图且 sha 与注册表/
    实物一致（第 3–5 条）；全表 OK/FAIL 列出且偏差登记不擅改（第 6–7 条）；
    原始输出落盘（第 9 条）；无数据修改（第 1/9 条）。

## 非阻断

- 矩阵表头代际仍写 `10644a56…`（R5-01_RESULT_MATRIX.md:9），G5 行为
  `ee805c11…` 但行内未注代际；证据 md 已写明，建议下次矩阵更新时在 G5 行
  补“代际 `ee805c11…`”以消除歧义。
- 矩阵 §6 末句“后继工作包为 R5-01 运行门禁补齐（P4 HDL、Stage A/G5、多层场景）”
  （:107）在 G5 已 PASS 后措辞过期，未同步删去 G5。
- `MATRIX_INSTALL.md` §5 与 `RUNTIME_INSTALL.md` §3/§4 仍保留“G5 尚未实跑”
  的轮次性表述，未随本卡更新；不构成与证据冲突，但读者可能误读当前状态。
- G5 文档未记录复跑命令与环境；容器默认 env 残留旧代际
  `NAV_INSTALL_PREFIX=c2e0fac6…`，直接 `docker exec` 复跑会因该旧 install
  share 缺 `graph_3d_m2_lio_est_far_r401c.yaml` 而报 `E_APP_GRAPH`（本次已
  实测定位）。建议在证据 md 补一行可复跑命令。
- 探针输出字段 `registry` 固定拼 `repo/data/maps/registry.json`，未打印 app
  实际 `map_registry` 解析路径；本卡两者同文件，无影响。

**L1 判定：PASS。**