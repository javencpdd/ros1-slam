# L1 独立复核（Delta）· R5-01I — GAZEBO 顺序断言去 vacuous

- 被复核提交：`77e625a3`（full SHA `77e625a344b1757e8f9890af6e1bc930adda275b`），父提交 `4ed02b07`。
- 改动面：仅 `docker/test_build_entrypoints.py`（+8/−7，单 hunk）。复核身份 qoder：除本报告外未写仓库文件。

## 1. 修复核对：成立
- 断言改为按 `:` 拆分取整条目：sim 条目 `endswith("/sim_ws/devel/lib")`，ws 条目 `endswith("/ws/devel/lib")` 且排除含 `sim_ws` 者；均 assertIsNotNone 后 assertLess(sim_idx, ws_idx)。
- 旧 `find/rfind` 偏移索引（4ed02b07 复核实测 sim_idx 恒 45、ws_idx=49 恒真、fallback 死代码）已消除；同一测试的 Dockerfile/sim.sh/viz 转发壳断言未动，diff 无其他 hunk，无新增弱化。

## 2. 负向有效性（内联 python 实测）
- 真实 `docker/runtime_env.sh` L78 行（sim_ws 在前）→ True（通过）。
- 合成反序行 → False；缺条目行 → False（断言可失败，约束恢复）。

## 3. 测试读数
- `python3 -B docker/test_build_entrypoints.py` → Ran 11 tests, OK（11/11）。
- 复跑：`PYTHONPATH=navigation/verification python3 -B -m verification verify integration --quick`
```
  "run_spec": {
    "criteria_ids": [
      "criteria:integration.interfaces",
      "criteria:integration.capability",
      "criteria:integration.trajectory_validation",
      "criteria:integration.contracts",
      "criteria:integration.build_entrypoints",
      "criteria:integration.target_workspace",
      "criteria:integration.framework"
    ],
    "environment": "host",
    "plan_id": "integration",
    "scenario_id": "host_quick",
    "scenario_title": "Host quick (E0, no known red)",
    "selection": "quick",
    "spec_id": "integration:host_quick:7f476b564f03",
    "suite_ids": [
      "integration.interfaces",
      "integration.capability",
      "integration.trajectory_validation",
      "integration.contracts",
      "integration.build_entrypoints",
      "integration.target_workspace",
      "integration.framework"
    ],
    "timeout_s": 600.0
  },
  "title": "Integration",
  "verdict": "PASS"
}
```

## 4. 计数同步（53/44/9）
- 断言 test_framework.py:278 `(53, 44, 9)`，旁注：52→55→53 / 43→46→44，R3-06F 退役 2D 栈删 manifest_nav2d_dwa/nav2d_teb，计数同步回落、非判据放宽。
- 实物复算：磁盘 manifest 53 枚，`test_double: true` 9 枚 ⇒ real=44，一致；8f575c06 实见两 nav2d manifest 各 −91 行。本提交未触碰该断言。

## 结论：PASS

- integration quick：exit 0，verdict PASS，7 个 suite_ids（interfaces/capability/trajectory_validation/contracts/build_entrypoints/target_workspace/framework）全绿；build_entrypoints 11/11 OK；负向反序行可失败；计数 53/44/9 与实物及 R3-06F 归因一致。
