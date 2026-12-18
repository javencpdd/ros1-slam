# T-20261218-13 · 修复 BT profile 基线红与 CMake GLOB 增量漏装风险

> 最新更新时间：2026-12-18；负责人：qoder；边界：本地配置/CMake/Console 门禁与新代际构建；真机/ARM **NOT_RUN**；只 commit 不 push；不改阈值/判据/旧证据。

## 1. BT profile 基线红修复

- `navigation/platform/nav_bt/config/bt_console_demo.yaml` 与 `bt_console_real.yaml.template`：
  - 删除已不被 `bt_console.cpp` 读取的旧键 `stop_topic`；
  - 按 C++ 默认语义补齐代码读取但 profile/launch 未提供的 11 个键：
    `stop_request_topic=/nav/safety/stop`、`goal_meta_topic=/nav/bt/goal_meta`、`goal_task_topic=/nav/bt/goal_task`、
    `robot_id=robot`、`session_id=""`、`map_id=""`、`map_version=0`、`capability_version=""`、`reference_type=""`、
    `transient_plan_reasons=""`、`task_enforce=true`（值保持代码默认语义，不改 BT 行为）。
- `subprojects/console/console/test_bt_config.py`：`STRUCTURAL` 增补 `map_version`（身份结构版本，非物理数值），
  使真实模板“无数值物理量”检查保持严格。
- 验证：`python3 -B subprojects/console/console/test_bt_config.py` **ALL PASS**（37 param keys，键集/launch/real 模板全过）；
  `bash subprojects/console/console/check_console.sh` **ALL PASS**（含 BT config profile keys，原唯一 FAIL 消除）。

## 2. CMake GLOB `CONFIGURE_DEPENDS`

- 为全部 6 处无 `CONFIGURE_DEPENDS` 的 GLOB 增加该参数：
  - `navigation/platform/nav_platform/CMakeLists.txt`：`scripts/*.py`、`framework/nodes/*.py`；
  - `navigation/algorithms/mapping/super_lio/src/super_lio/CMakeLists.txt`：`src/lio/*.cpp` + `src/ros/*.cpp`、`include/lio/*.hpp` + `*.h`；
  - `navigation/algorithms/mapping/super_lio/src/basic/CMakeLists.txt`：`src/*.cpp`、`include/*.h` + `*.hpp`。
- 仓库内 `file(GLOB` 无 `CONFIGURE_DEPENDS` 命中 0；重建 x86_sim 新代际并做安装态校验，见 §3。

## 3. 新代际构建与安装态验证

- 新 x86_sim 代际：`553e41ce76d1c4e8ee32adc007bdc7a50cbf4111b21a0dc88ab978fbf9bd192b`；
  `BUILD_RC=0`，容器内 `verify_install.py` rc=0；`install.ready.json` identity `88bd70f2…`。
- 安装物与源码逐文件一致：`bt_console_demo.yaml`（sha256 `3a026f7f…`）、`bt_console_real.yaml.template`
  （`a2ee5a5f…`）源与 `install/share/nav_bt/config/` 相同；`install.ready.json` setup/inventory 哈希保持；
  `build/CMakeFiles/VerifyGlobs.cmake` 已生成并列出 nav_platform scripts/nodes、basic 与 super_lio 的 glob 校验项
  （`CONFIGURE_DEPENDS` 生效证据）。旧代际 f252 等保留；仓库临时 `workspaces` 挂载空目录已清理。

## 4. 测试/门禁/边界

- Console 宿主 11 模块 **66 tests OK**；`test_bt_config.py` ALL PASS；`check_console.sh` ALL PASS（含 8780 agent health/stacks/whoami）；
  文档门禁见 `docs_gates.txt`。
- 真机/ARM NOT_RUN；未改算法/阈值/旧证据；只 commit 不 push；证据：`t13_bt_config.txt`、`t13_check_console.txt`、
  `t13_console_all.txt`、`generation_*`、`docs_gates.txt`、L1 报告（后置归档）。
