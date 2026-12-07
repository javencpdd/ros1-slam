# L1 独立复核 · R5-01I（T-20261207-49）

- 被复核提交：`4ed02b07`（full SHA `4ed02b07719e43aa2ffc43927fa750547e19e4dc`）
- 复核方式：host 只读复核 + 复跑；2026-12-07
- 结论：**FAIL**

## 复核项与读数

1. 差异范围：仅 3 个代码面（`docker/test_build_entrypoints.py`、
   `navigation/platform/nav_platform/framework/tests/test_framework.py`、
   `navigation/verification/verification/catalog.py`）+ 证据 3 件（README_FIX7、
   evidence_fix/build_entrypoints_after_fix.out、integration_after_fix.json），与任务卡一致。

2. 计数同步合法性（55/46→53/44、cli 46→44）：**成立**。
   - 磁盘 `framework/fixtures/manifests/manifest_*.json` = 53 个；
     `"test_double": true` = 9 个（config.py:128 / launch.py:96-97 口径）⇒ real = 44；
     断言 `(53, 44, 9)` 与实物一致。
   - `git log 8f575c06..4ed02b07 -- …/fixtures/manifests/` = 0 次改动；
     55−2=53 全部归因 R3-06F（8f575c06）删 `manifest_nav2d_dwa/nav2d_teb`
     （2 个真实组件，同提交 `expected_components.txt` −2 佐证）；无其他组件损失。

3. catalog `integration.framework` pythonpath：**合法**。runner.py:17 仅把
   解析后的路径并入 PYTHONPATH；suite 选择器/argv 未变，未放宽判据。

4. 复跑：`PYTHONPATH=navigation/verification python3 -B -m verification verify
   integration --quick` → **PASS**（verdict PASS，7 个 suite_ids 全绿）；
   `python3 -B docker/test_build_entrypoints.py` → **Ran 11 tests OK**。工作区 clean。
   转发壳同步属实：739ff89d 引入 runtime_env，sim.sh 与
   `subprojects/visualization/launchers/viz.sh` 各有 3 处 runtime_env 引用。

## FAIL 依据（断言被弱化）

GAZEBO_PLUGIN_PATH 顺序断言已失去约束力（负向断言弱化）：
- runtime_env.sh 开发模式行实测 sim_idx=45；测试算得 ws_idx=49=sim_idx+4，
  即落在 `"sim_ws/devel/lib"` 内部（`"ws/devel/lib"` 是其子串），真正 ws 条目在 62。
  `assertLess(45, 49)` 恒真，`ws_idx == -1` 的 fallback 为死代码。
- 将行反序（ws 在 sim 前）实测仍通过（sim2=73 < ws2=77）。
- 即 2026-11-16「零数据」缺陷的排序回归现不再被任何测试守护；与被删旧注释
  警告的 endswith 陷阱同因复发。提交声称「原缺陷语义不变」与实物不符。

## 整改建议

按 `:` 切分条目后做整条目匹配（`…/sim_ws/devel/lib` vs `…/ws/devel/lib`，
排除含 sim_ws 前缀的条目）再断言下标顺序；改动面仍限 `docker/test_build_entrypoints.py`。