# L1 独立复核报告 · R4-03H（T-20261207-23）

- 被审提交：`d4bb6787f0400e834569e3de7290354fcf954214`（feat(R4-03H): 活动任务禁换图、regrid 源 hash 校验（负控 2/2））
- 复核结论：**PASS**
- 复核环境：容器 r4c-run，部署树 `/opt/ros1-slam`，HEAD = d4bb6787（一致）
- 日期：2026-12-07

## 1. 范围核对（git show --stat）

7 文件 +177/−0，全部在授权面（console + note）：

- `subprojects/console/console/agent.py`：新增 `sha256_file()`、`active_task_guard()`；`do_POST` 顶部对 `['api','maps']` 前缀一律先过护栏（accepted/running → 409，audit `map_write/reject`）；regrid 分支在源码存在性校验之后、`run_script(regrid_map.py)` 之前校验 `source_sha256`，不符 → 409 并回传实际 sha256；成功响应 200 回传实际 `source_sha256`。
- `subprojects/console/console/test_maps_guard.py`：负控 2 例（hash 不符拒、活动任务禁写）。
- `note/.../00_v9.1_R4-03_MissionConsole_2026-12-07/README.md` §11；`evidence_h/` 四个 .out。

## 2. 新鲜复跑（容器内，非 evidence 拷贝）

```
cd /opt/ros1-slam
python3 subprojects/console/console/test_maps_guard.py   → Ran 2 tests  OK  RC=0
python3 subprojects/console/console/test_tasks_api.py    → Ran 10 tests OK  RC=0
python3 subprojects/console/console/test_deploy_guard.py → Ran 3 tests  OK  RC=0
python3 subprojects/console/console/test_runs_api.py     → Ran 4 tests  OK  RC=0
```

与 `evidence_h/` 四份 .out（2/2、10/10、3/3、4/4，RC=0）逐项一致。

## 3. 语义核对（源码顺序）

- `cancel_requested` 为独立状态（agent.py :914），护栏仅拦 `('accepted','running')`，故停稳中不阻塞换图——与 README §11 声明一致，属有意语义。
- hash 不符路径：`self._json(409, {'error':'source_sha256 mismatch','source_sha256': actual_hash})` 位于 `run_script(['python3','scripts/ops/regrid_map.py', ...])`（:1034）之前，确认不执行派生脚本；无期望值时跳过比对但 200 回传实际值供登记。地图写只有 POST 通道（无 do_PUT/do_DELETE），护栏覆盖完整。

## 4. 边界（仅记录，不计缺陷）

README §11 明示未做：并发派生互斥（LOCK 未覆盖脚本执行时段）、派生版本目录与冻结原图 hash 全链路（需真实 PCD / build_maps_index.py 环境），留 H 余 / R4-06。

## 5. 观察项（不影响判定）

- 护栏先于 hash 校验：任务活动期 hash 不符分支不可达（先 409 活动任务），符合设计；测试按 `test_a`（无任务态验 hash）→`test_b`（建任务验护栏）排序，覆盖两条路径。
- `test_maps_guard.py` test_a 中 404 cancel 探针属防御性冗余，读感略噪，非缺陷。
- 被审提交（全）：`d4bb6787f0400e834569e3de7290354fcf954214`（qoder 补记，供 Bridge 绑定核验）
