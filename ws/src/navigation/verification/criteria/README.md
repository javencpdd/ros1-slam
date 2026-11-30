# 判定口径

- 期望集来自 Catalog 选择结果（`--quick`/`--only` 只改变选择，不改变判据）。
- 实际记录必须与期望集 1:1：空集→INVALID；缺项、多项、重复→FAIL。
- 任一状态 FAIL→总体 FAIL；无 FAIL 但有 INVALID/NOT_RUN→总体 INVALID；全部 PASS→PASS。
- `known_red=True` 的套件以原期望 rc 记录（四处均为 1），仍计 FAIL，只附红样本标注：
  - `local.execution_known_red`：原 27 项 6 FAIL/3 ERROR；
  - `local.pose_mux`：234 项基线第 7 个失败（80 项中 79 PASS + 1 FAIL）；
  - `navigation.bt_swap`：fixture `package_index.json` 缺 `run_start_relay.py`（R2-01 对齐）；
  - `integration.framework`：31 项 2 FAIL/5 ERROR，与 `bt_swap` 同根因（R2-01 对齐）。
- PASS/FAIL/INVALID/NOT_RUN 四态不入串；INVALID 不吸收 FAIL。
- 退出码：PASS=0、FAIL=1、INVALID=9、用法=2；CLI 与 CI 使用同一入口。
