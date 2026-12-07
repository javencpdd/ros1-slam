# navigation/safety —— v9.1 安全核心（R2-02）

目标树位置：`navigation/platform/navigation_safety`，对应 [05 安全与运行监督架构](../../../../note/计划书v9.1/05_安全与运行监督架构.md) §7 的
`safety/{authorization,arbiter,limits,guards,stop,supervisor}`。

## 结构

| 模块 | 职责 |
|---|---|
| `safety_core/contracts.py` | 六类公共契约的 Python 视图（纯 stdlib），与 `docs/contracts/safety_runtime.md` 对齐 |
| `safety_core/authorization.py` | 状态机与许可生命周期：启动 DISARMED、显式 enable、代次单调、失效即 HOLD、急停锁存 |
| `safety_core/arbiter.py` | 源注册、单候选选择、代次/seq/重放/双源拒绝（切片 C） |
| `safety_core/limits.py` | finite-first 校验 → 模长限幅 → 动态 cap（只收紧）（切片 C） |
| `safety_core/guards.py` | 源数据时效、定位质量、步态状态（切片 D） |
| `safety_core/stop.py` | StopRequest/StopStatus 四段分证、急停锁存（切片 E） |
| `safety_core/watchdog.py` | 独立 `time.monotonic` 线程，多链超时（切片 D） |
| `nodes/safety_core_node.py` | 唯一 ROS 出入口：`/cmd_vel` 唯一写者（切片 F） |
| `tools/bypass_audit.py` | 运行时发布者审计探针（切片 E） |

## 约束

1. **纯策略不 import ROS**：核心模块只接受调用方传入的本地单调时间与契约对象，保证可脱离 ROS 独立验证。
2. **不读 ROS 时间判断安全超时**：ROS 时间只用于数据对应；时钟停走/回跳不得延长许可。
3. **唯一授权面**：本包是 v9.1 唯一最终运动授权实现；旧 safety 适配包与 supervisor 包已退役（R3-06C 并入本包，不并存第二套授权）。
4. **不改设备桥**：`ros2qnx.cpp` 本轮只读；`cmd_vel_corrected`/`simple_cmd`/`complex_cmd`/`kick_ball` 的隔离在装配与审计层完成。

## 独立验证

```bash
cd navigation/platform/navigation_safety && PYTHONPATH=.:../../../../navigation/interfaces python3 -m unittest discover -s tests -p 'test_*.py'
```

或走统一入口：`python3 scripts/dev/dev.py verify safety`（切片 F 起纳入 catalog）。
