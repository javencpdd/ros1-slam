# 时间域与新鲜度契约（R2-06）

> 适用：Motion Adapter、permit_keeper、Safety、局部规划器、BT 任务身份。
> 目的：把「源时间 / ROS 时间 / 接收时间 / 本地单调时间 / watchdog」分开，
> 禁止用没有共同基准的跨主机单调值做安全判断。

## 1. 五个时间域

| 名称 | 来源 | 谁产生 | 能用来判什么 | **不能**用来判什么 |
|---|---|---|---|---|
| 源时间 `source_stamp` | 传感器/算法数据自带（LIO/雷达 stamp） | 源组件 | 数据本身的时序、源侧过期 | 跨进程“现在”，除非同 `/clock` |
| ROS 时间 | `/clock`（仿真）或系统时间（真机） | ROS | 同一 master 内的话题年龄、TF 查询 | 跨主机、跨 master 比较 |
| 接收时间 `received_wall` | 接收方 `time.monotonic()` | Safety / 订阅方 | 本进程内的 TTL、超时、watchdog | 与别的进程的 monotonic 相减 |
| 本地单调时间 | `time.monotonic()` | 各节点 | 本进程循环、超时、去抖 | 跨进程/跨主机 |
| watchdog 节拍 | 本进程 monotonic + 周期 beat | Safety / keeper | “本进程多久没收到某类事实” | 证明对端时钟正确 |

## 2. 具体判据归属

- **Safety 候选新鲜度**：`Arbiter._fresh()` 只用 `now - candidate.received_wall`，两者都是
  Safety 进程自己的 `time.monotonic()`；**不读**候选的 `source_stamp` 来判“现在是否新鲜”。
  候选 `source_stamp` 只作为来源侧事实随包携带，供诊断与后续组件原生契约使用。
- **候选有效期**：`ttl_s = min(发布方声明, 源表上限)`；过期即 `E_SAFETY_SOURCE_STALE`。
- **许可有效期**：permit TTL 由 Safety 单调时钟计时；keeper 只申请，不续期旧许可。
- **执行代次**：整数，只由 Safety 增；候选必须带**当前**代次，否则 `E_SAFETY_GEN_MISMATCH`。
  换代时候选适配器必须丢弃缓存源（见 `motion_adapter.set_generation`）。
- **请求序号**：每个来源独立单调；重复或回退即 `E_SAFETY_SEQ_REPLAY`。
- **watchdog**：`source` 0.5 s、`output` 0.2 s，beat 在本进程内；只回答“本进程多久没收到
  该类事实”，不回答“对端时钟是否同步”。

## 3. Motion Adapter 的临时限制（必须显式承认）

裸 `Twist` 没有任务身份、没有源时间戳、没有执行代次。适配器当前能做的是：

- `source_stamp` = **ROS 接收时刻**，不是上游算法产生时刻；因此它只能支撑“本进程内的
  新鲜度”，不能冒充原始数据时间；
- `mission_id`/`task_id`/`goal_seq` 一律留 `None`，不编造；
- `execution_generation` 只从 Safety 的权威状态读取，不自增；
- 源超时先有限帧零候选，随后**停发**并锁存，不用零候选维持虚假健康。

退出条件：局部规划器改为原生发布 `v9.motion_request/1`（携带真实任务身份与源时戳）后，
适配器退出。该退出属 R3-02。

## 4. 跨主机边界

当前实现只支持**单主机、同一 ROS master**：

- 不做跨主机 `time.monotonic()` 相减；
- 不把真机侧 stamp 与仿真 `/clock` 混用；
- 装配若声明跨主机执行域（未来能力），必须先把各节点的时间源与偏移显式建模，
  在此之前应拒绝该装配，而不是“先跑起来再说”。

## 5. 已知待办（R3）

- 支撑关联容差与 LIO 高度误差的正式定标（R3-02/R3-05）；
- 局部规划器原生 MotionRequest 契约，移除本适配器；
- 若引入跨主机部署，补时钟偏移与不确定度，不在本轮提前建设。
