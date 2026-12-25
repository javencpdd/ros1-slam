**第二轮独立 L1 复核结论：FAIL，不予通过 T-20261221-04 全包验收。**

复核人：Codex，独立复核上下文。日期：2026-12-21。被审提交：`ecba0739fce6d03908cacdc09f7142689596ff08`。

本轮读取了协作契约、任务卡、架构规划、坑位预检、首轮 FAIL 报告、整改差异、实际源码、测试及运行证据；执行了不落盘的测试、原始 trace 复验和内存负控。**没有修改源码、测试、文档或 Bridge 状态；结束时 HEAD 未变，工作树干净。**

最终四组合×两轮的到达证据成立，首轮若干具体反例已修复；但仍可复现旧 Route 回退、任务身份混用、取消后非零输出、实时检查漏扫及缺格扫掠放行。实现 FAIL 不能由到达实验抵消。

下文将[施工证据目录](/home/jack/ysc-code/ros1-slam/note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md)简称为 **E**。

**F1—F9 逐项结论**

| 首轮项 | 第二轮判定 | 核验结果 |
|---|---|---|
| F1：全局反向边、连续路径复检 | **PASS（首轮反例范围）** | Support/PCT 已独立检查反向视图边，并在输出前调用 `verify_route_path`；反向禁行回归通过。 |
| F2：local_native 扫掠、远边、末端 | **FAIL，部分修复** | unknown 列和原远边反例已阻断；机体扫掠仍忽略不存在的 RLE 格，末端 checker 未直接接收同一评价视图。 |
| F3：SCAN Route 身份、版本、撤销、重放 | **FAIL** | 已消费完整 Route，但仍接受序号回退和不匹配的 goal_task；新 Route 可与旧任务目标混用。 |
| F4：SCAN 实际轨迹、扫掠、速度制动 | **FAIL，部分修复** | 实际速度制动门已生效；检查对象仍是参考路线，实际 B 样条未进入门控，实时点间 unknown 可漏检。 |
| F5：实时门装配、严格 gait 源、生产者 | **FAIL，部分修复** | runner 装配及 gait 严格源已补；直接启动仍能关闭必需实时门。生产者仅是静态几何夹具心跳。 |
| F6：过期、丢包、TF、锁存及新许可 | **FAIL，部分修复** | ROS 时间前进时的过期、静态有效期和实时边高差复算已补；源时间、TF、停钟丢包及取消并发仍有漏洞。 |
| F7：PCD 连续坡与运动学 | **FAIL，部分修复** | 原 3×3 理想 16° 平面和对应运动学反例已修；非平面的连续超限坡仍可被误判为台阶。 |
| F8：域、场景、模型、几何、策略绑定 | **FAIL，部分修复** | 域、场景、模型及缺 profile/policy 拒绝已补；passable 校验遗漏策略净空和侧向余量。 |
| F9：README、证据与 P8 | **FAIL，部分闭合** | 到达边界、z 口径、夹具性质和 NOT_RUN 披露已修正；完整实现表述仍超出代码，必要进程日志未入 Git。 |

F1 的修复位置见 [Support:425](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/global/spatial/support/support_planner.py#L425)、[PCT:405](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/global/spatial/pct/pct_planner.py#L405)。机体扫掠与实时执行问题分别列入 F2、F4、F6，未因 F1 的回归通过而忽略。

**问题清单与必须修复项**

1. **F2｜P1，高：local_native 扫掠范围内的 RLE 缺格仍被放过。**

   [planner_core.py:218](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/local_native/planner_core.py#L218)仅在 `row is not None` 时拒绝不可通行格；缺格直接跳过。第 209、213 行还跳过 footprint 外的采样。跨面分支第 227 行只检查入口及目标处扫掠，没有检查整个跨面线段。末端 [checker 调用:563](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/local_native/planner_core.py#L563)仍只接收原图。

   **内存复现：**构造分辨率 0.1 m、2×2 m 的平面，RLE 实格中删除 `(10,10)`，其余格观测完整。调用实际 `native.plan()`，从 `(0.55,0.85,0)` 到 `(1.45,0.85,0)`，返回 `ok=True`，轨迹包含：

   ```text
   (0.9,0.8,0) → (1.1,0.8,0)
   ```

   生效的机体外接半径为 `0.363593 m`；缺格区域距这段中心线约 0.2 m，处于机体扫掠内，却未阻断。

   **必须修复：**对扫掠所需的缺格、孔洞和域外区域执行拒绝；跨面线段也须完整检查。末端验证须落实同一视图约束，不能仅复用搜索中的同一遗漏。

2. **F3｜P1，高：SCAN 尚未形成原子任务绑定和单调 Route 防重放。**

   [scan_local_bridge.py:907](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L907)检查撤销线及 generation，但只有 `goal_seq` 相等时才比较完整 identity 和 revision，没有拒绝较小的未撤销序号。

   同文件第 829—859 行对 goal_task 主要使用 `goal_seq`，未核对完整任务身份；第 927—938 行接受新 Route 后直接清除停止状态，并沿用 `pending_task_goal`。

   **调用实际回调的内存负控：**

   ```text
   已接受 Route seq=2，再投递旧 Route seq=1：
       接受，发布 identity=r1，双速度出口均为 0.2 m/s

   goal_seq 相同，但 request_id/task_id/session_id/generation 不匹配：
       reason=track，双速度出口均为 0.2 m/s

   cancel seq=1 后，仅投递 Route seq=2，不投递新 goal_task：
       使用旧待执行目标恢复，reason=track，双出口均为 0.2 m/s
   ```

   **必须修复：**统一比较任务、会话、execution generation、goal sequence 和 revision；拒绝旧序号。Route、goal_task、目标及许可须绑定一致后才能恢复，不能由新 Route 携带旧任务目标解除停止。

3. **F4｜P1，高：SCAN 未检查实际 B 样条及完整实时扫掠。**

   [scan_local_bridge.py:499](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L499)检查的是裁剪参考切片；第 1052 行起的订阅没有实际 B 样条输入。控制器则在 [scan_local_graph.launch:94](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/robots/bringup/launch/scan_local_graph.launch#L94)消费 `/planning/bspline`。

   同时，[`_point_cells`:187](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L187)只转换传入路径点，没有生成点间及机体扫掠格。

   **内存复现：**静态平面全部允许，实时观测将 `ix=10` 整列标为 unknown；参考点为 `(0.45,0.85,0)` 和 `(1.45,0.85,0)`：

   ```text
   view_path_error() = None
   live_path_error() = None
   中间实时格 class = unknown
   ```

   **已修复部分：**向实际 `on_scan_cmd()` 输入 `1.0 m/s`，现在返回 `E_TRAV_BRAKE_BOUNDARY` 并输出零速，首轮速度反例已闭合。

   **必须修复：**门控实际执行轨迹，并覆盖连续路径、机体包络及实时占据。轨迹与速度须有可核验的身份和时间关联，参考路线通过不能替代实际重规划结果通过。

4. **F5｜P1，高：启用评价视图后，直接启动仍可绕过必需实时门。**

   runner 的 [装配参数:310](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/platform/nav_platform/framework/nodes/app_runner_prepare.py#L310)现已设置 gait 严格源及 `require_live_terrain=true`，这一修复成立。

   但 [SCAN 桥:273](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L273)及 [native 节点:541](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/local_native/ros_node.py#L541)仍允许视图启用而实时门关闭。

   **内存复现：**SCAN 配置 `require_traversability_view=True`、`require_live_terrain=False`，不提供任何实时观测，合法 Route/目标到达后仍输出 `0.2 m/s`。

   `apply_traversability_view()` 也未核实实时生产者；README“缺少生产者时 preflight 拒绝”的表述尚无对应完整实现。

   **必须修复：**在运行消费入口强制新策略所需实时门，覆盖直接启动路径；缺生产者或接线时落实预检拒绝。

   [app_runner_execute.py:482](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/platform/nav_platform/framework/nodes/app_runner_execute.py#L482)的生产者确为 `simulation_fixture_static_geometry_heartbeat`：复制静态 passable 几何并更新时间戳。**它证明夹具接线，不能证明传感器观测有效。**README 对这一边界的修正正确。

5. **F6｜P1，高：源时间、TF、停钟丢包和取消并发仍未闭合。**

   **源时间与 TF：**[SCAN 桥:611](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L611)将 pose 接收时刻记录为新鲜度依据；第 672 行对 cloud 同样处理，且发生在异步 TF 转换成功之前。第 639 行使用最新 TF，转换失败不会使已记录的新鲜度失效。

   实际回调收到 `stamp=1`、错误 frame 的 pose/cloud 后，当前时钟为 1000，仍输出 `reason=track`、双出口 `0.2 m/s`。

   **停钟与丢包：**[`live_route_check`:253](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/common/traversability/navigation_traversability/live.py#L253)仍仅使用 ROS 时间计算观测年龄，没有实时观测的墙钟接收期限。内存中将单调墙钟推进 30 秒、ROS 时钟保持不变，持续刷新 pose/cloud/localization，但不再提供 live，SCAN 仍输出 `0.2 m/s`。

   **取消并发：**[SCAN 桥:981](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L981)在门控后释放锁，第 1024 行才发布速度。于这两个合法执行点之间注入取消回调，实际结果为：

   ```text
   3D 出口尾两条：0.0 → 0.2
   raw 出口尾两条：0.0 → 0.2
   最终状态：stop=false，reason=track
   ```

   README 所称门控与状态转换原子化，尚未覆盖最终发布。

   **已修复部分：**ROS 时间前进导致的 live 过期、消费时静态 `max_age_s/valid_until`、实时跨面 `z_mean` 高差复算，以及串行的 hold/新 Route 恢复测试均通过。

   **必须修复：**同时校验源戳和墙钟租约；TF 失败、停钟、实时丢包须撤销并锁存。最终发布须与撤销代次一致，保证取消确认之后不能再发旧非零命令。

6. **F7｜P1，高：连续坡分型仍依赖“能拟合理想平面”，失败后回退台阶。**

   原 3×3、0.4 m 分辨率的理想 16° 平面回归现已通过；原运动学反例也已拒绝。

   但 [pcd_geometry.py:275](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/common/traversability/navigation_traversability/pcd_geometry.py#L275)在局部平面拟合失败后，仍按 `step_split_m` 分类，大于阈值的纵向坡度没有进入坡度判断。

   **内存复现：**3×3 格、分辨率 0.4 m，沿 x 方向连续坡度始终为 16°，横向中间一行增加 0.05 m 的连续曲面起伏，提供完整上方观测。中间三格被提取为：

   ```text
   step_kind=step
   step_height_m=0.114698
   slope_deg=7.125016
   编译结果：3 格 passable
   ```

   该曲面纵向仍超出 15° 上限。此负控证明静态分类错误，未将其冒充实际运行穿越证据。

   **必须修复：**不能把非平面或拟合不足等同于台阶证明；应保留连续方向坡度约束，无法可靠分型时保持 unknown，并补曲面、稀疏覆盖和多分辨率负控。

7. **F8｜P1，高：视图验证器与编译器采用不同的 passable 几何条件。**

   [map_v1.py:585](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/navigation/algorithms/common/traversability/navigation_traversability/map_v1.py#L585)只要求净空不小于机身高度、宽度不小于 footprint 最小宽度；编译器 `evaluate_cell()` 则要求加上 `min_clearance_m` 和两侧 `lateral_margin_m`。

   **内存复现：**将合法视图的 passable 格改为 `overhead_clearance_m=0.5`、`support_width_m=0.39`，合法重算内容摘要后：

   ```text
   validate_view(view, PROFILE, POLICY, scenario=...) = True
   evaluate_cell(同一几何, 同一 limits) = blocked
   原因：overhead_clearance_m、support_width_m
   ```

   **必须修复：**让消费验证与编译使用同一完整能力及条件规则；合法摘要不能替代语义一致性。

8. **F9｜P2，中：文档仍提前宣称完整实现，进程证据未完成版本化归档。**

   [README:9](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md#L9)、第 11、17—18 行，以及 [P8 补丁稿:16](https://github.com/javencpdd/ros1-slam/blob/ecba0739fce6d03908cacdc09f7142689596ff08/note/计划书v9.1/27_T-20261221-04_通行能力地图与仿真策略补丁稿.md#L16)，仍将原子身份、完整扫掠、源时间、失效锁存等写为已完成；上述负控不支持这些表述。

   README 第 53 行声称各 run 的 `.runtime/ros_logs` 原样归档。实际八跑日志共 **108 个**，本机均可读取，但 **Git 跟踪数为 0**，命中 `.gitignore:95` 的 `*.runtime/`。已提交的 `process_archive_summary.txt` 主要记录数量和 flags，没有保存足以重查全部进程参数的摘录及文件摘要。

   **必须修复：**随实现整改同步 README/P8；将必要进程、参数、代际证据保存为受版本控制的文件或可验证附件。安装清单计数应明确为“29 个不同源文件、30 个安装路径”。

**最终代际与运行证据核验**

目标代际为：

```text
8791125318b6e1c1b5feeb38c951c332ebd873f3bddda4bade5d50b423aca2d5
```

| 核验面 | 本轮结果 |
|---|---|
| 构建记录 | `build_x86_sim_final5.log` 指向上述代际，记录 `rc=0`。 |
| 哈希清单 | 实际包含 30 条 MATCH、29 个不同源文件；SCAN 桥有两个安装路径。当前源文件摘要全部与记录的 host/inst_sha 相符。 |
| 运行代际 | 本机八跑进程日志均引用上述代际；SCAN 启动参数含 `require_live_terrain:=true`，native 的 master.log 有对应参数设置。 |
| 现场安装副本复读 | **INVALID：本轮权限前置不足。**Docker socket 拒绝访问，宿主不存在对应 `/opt` 安装目录，未能独立重读容器内副本及 ready 三件。归档一致性不能冒充现场复读。 |
| 视图重建 | 本轮两项测试通过，同字节重建成立；`tm-ceab888e5f5f1869`，6000 格、236 有向边。 |
| 原件保留 | profile 和 two_floor `maps/open.json` 相对本任务前字节未变。 |

八份最终 trace 均已调用当前 `validation.validate_trace()` **重新校验通过**：

| 组合 | r1 | r2 |
|---|---|---|
| Support + local_native | PASS | PASS |
| Support + scan_planner | PASS | PASS |
| PCT + local_native | PASS，重跑 | PASS |
| PCT + scan_planner | PASS | PASS |

八跑均记录 `ok=true`、`app_rc=0`、`preflight_rc=0`，装配及到达检查通过。复算与归档结果的差异仅为约 `10⁻¹⁷` 量级的浮点末位。

r1 pct_local_native 的 trace-gap 尝试保留了 result/app/trace；本轮再次复现：

```text
Gazebo model observations do not cover the complete pose interval
app_rc=0，app_ok=true
```

因此，**最终有效矩阵为 8/8，包含一次重跑；首试 trace 校验失败没有被改写成通过。**

121 条 native 轨迹消息均带目标 view 绑定；10 条 SCAN 轨迹消息均带 `identity/traversability`。SCAN 发布的这些轨迹仍由 Route 点构成，不能据此证明实际 B 样条已受检查。

F9 指定的主要证据边界已正确披露：

- 八跑属于**到达实验 PASS**；`global_corridor_following=NOT_ESTABLISHED`。
- 导航 pose 终态 `z≈1.1`；Gazebo 模型 `z≈1.4`，与 `carrier_center_z=0.3` 一致。
- 实时心跳是静态几何夹具回放，不是传感器证据。
- `scan_nav` 旧路径 flat PASS、ramp 首试 FAIL／重试 PASS，原始 probe 与日志存在；新视图策略仍为 **NOT_RUN**。
- 真机、ARM 为 **NOT_RUN**；Console Web 控件未新增。
- `interfaces` 的 `v9.map/3` 红项确属既有摘要不符；当前 `v9.route/1` 摘要已同步。
- P8 补丁稿及 `note/00_README.md:213` 登记存在；“未落册、笔权在主理人”的边界清楚。

**测试数量与本轮执行范围**

| 套件 | 归档数量 | 本轮核验 |
|---|---:|---|
| traversability | 58 | 当前收集 58；其中 49 项补跑通过 |
| capability | 8 | 8 项补跑通过 |
| preflight + scan_local role | 10 | 当前收集 10，检查实现与归档 |
| kinematics | 4 | 4 项补跑通过 |
| registry | 2 | 当前收集 2，检查归档 |
| Console | 40 | 五文件测试定义与归档 40 项一致 |
| native 核心 | 206 | 按同样两个排除文件，当前收集 206 |
| two_floor view | 2 | 2 项补跑通过 |

本轮合计 **63 个原测试条目通过**；其中 SCAN 5 项和理想 16° 平面 1 项使用内存文件替身，保留实际校验逻辑，没有写夹具文件。额外负控不计入这 63 项。

`58` 是 pytest 收集数，其中包括辅助函数 `tested_profile`；不能直接等同于 58 个独立验收场景。独立 kinematics 的 4 项本身不含新增 16° 反例，该反例实际位于 traversability 集成套件。

受容器访问权限限制，本轮补跑为宿主纯 Python／mock ROS 检查，未冒充容器 ROS/Gazebo 全套重跑。其余通过数量按归档核验，未宣称本轮全部执行。

**放行前必须完成**

1. 修复 F2 的缺格、跨面连续扫掠和末端视图验证。
2. 修复 F3 的完整身份绑定、序号回退及旧目标混用；修复 F6 的取消与最终发布竞态。
3. 将实际 SCAN 轨迹、连续实时扫掠、源时间、TF 和墙钟失效纳入门控，补足必需实时门的直接启动约束。
4. 修复连续曲面坡分型，以及验证器遗漏能力条件的问题。
5. 将新增负控纳入回归，重建同字节代际后重跑矩阵；保持失败尝试原样归档。
6. 同步 README/P8，补齐版本化进程证据，并由有读取权限的独立单元完成现场安装副本与 ready 三件复核。