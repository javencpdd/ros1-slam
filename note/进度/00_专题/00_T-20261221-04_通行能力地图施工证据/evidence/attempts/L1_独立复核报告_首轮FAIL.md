**独立 L1 复核结论：FAIL，不予通过 T-20261221-04 全包验收。**

复核人：Codex，独立复核上下文。被审 HEAD：`31a32a5c774e3c7fe6f8c04744b25ee2976aaf16`，包含最终代码修复 `08d9371c`、`a5add99e` 等。复核日期：2026-12-21。

本次依据任务卡、架构规划、施工证据及实际代码执行只读检查，补跑不写文件的测试，并使用内存负控验证关键门控。未修改源码、测试、文档或 Bridge 状态；复核结束时 HEAD 未变、工作树干净。

**最终代际及 8/8 到达证据可以确认，但存在可复现的禁行边绕过、unknown 穿越、路线身份缺失、实时失效不停车及制动门遗漏。**这些属于实现 FAIL，不能由已通过的到达实验抵消。

以下将[施工证据目录](/home/jack/ysc-code/ros1-slam/note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md)简称为 `E`。涉及修改视图内容的负控均只在内存中进行，并重新生成合法的 `content_sha256/view_id`，以检验语义校验。

逐项判定如下。

| 任务 | 判定 | 核验结果 |
|---|---|---|
| T1 策略、契约、能力来源 | **FAIL** | profile 单源、声明能力隔离、基础摘要机制成立；视图域、场景及 passable 语义校验不完整，见 F8。 |
| T2 PCD、静态评价 | **FAIL** | 原始统计保留、缺测生成 unknown、同字节重建成立；连续坡存在被误判台阶后放行的反例，见 F7。 |
| T3 装配、身份、安装态 | **FAIL** | Console 精确视图及最终安装副本核验通过；SCAN 路线身份和必要实时门未闭合，见 F3、F5。 |
| T4 全局规划 | **FAIL** | Support/PCT 均存在借原图双向属性绕过视图反向禁行的问题，见 F1。 |
| T5 局部规划、实时与停止 | **FAIL** | 缺路径拒绝、native Route 消费等正例成立；仍存在 F2—F6 的执行漏洞。 |
| T6 消费点收口 | **FAIL** | 实时门可以默认关闭，gait 严格模式未随策略装配，能力旁路未收口。 |
| T7 回归、证据、收口 | **INVALID（完整出口）** | 最终代际四组合×两轮到达实验为 PASS；新 scan_nav 策略及关键动态负控覆盖不足，不能据此签全项通过。 |

这里的 T7 INVALID 不吸收其他任务中已经复现的 FAIL。

1. **F1｜P1，高：Support 和 PCT 未独立校验反向视图边。**

   [support_planner.py:411](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/global/spatial/support/support_planner.py#L411)检查正向视图边后，在第 425—426 行依原图 `bidirectional` 直接加入反向连接；[pct_planner.py:387](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/global/spatial/pct/pct_planner.py#L387)及第 405—407 行存在同样逻辑。

   **复现：**两层夹具保留 `low→high` 可通行，将所有 `high→low` 评价边设为 blocked。两个规划器仍均返回：

   ```text
   high(0.05, 0.05, 0.11) → low(0.05, 0.05, 0.0)
   ```

   **必须修复：**正反方向分别通过视图授权；输出前复检实际经过的有向入口和连续路径。补充“原图双向、评价视图单向禁止”的反向规划负控。

2. **F2｜P1，高：local_native 能跨过静态 unknown，包围盒匹配也不能证明经过合法入口。**

   [planner_core.py:364](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/local_native/planner_core.py#L364)主要检查候选落点，末端 checker 未接收评价视图。[view_edge_ok:52](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/local_native/planner_core.py#L52)则允许用包围盒内任意开放边证明跨面过渡。

   **复现一：**地图分辨率 `0.1 m`，将整列 `x∈[0.1,0.2)` 设为 unknown。默认局部配置仍返回 `ok=True`，轨迹直接从 `x=0.0` 到 `x=0.2`，穿越该列。

   **复现二：**实际线段从格 `(0,0)` 到 `(2,2)`，唯一开放入口为偏离线段的 `(0,2)→(1,2)`，`view_edge_ok()` 仍返回 True。

   静态 unknown 的标签虽然没有改变，执行路径却能穿过它，因此“unknown 永不开放”的完整执行要求未满足。

   **必须修复：**对完整线段及机器人扫掠范围检查所涉格、孔洞和有向入口；末端验证使用同一视图。不能以包围盒中存在开放边替代实际过渡证明。

3. **F3｜P1，高：SCAN 执行端仍使用裸 Path，缺少 Route 身份、版本、有效期与撤销约束。**

   [scan_local_bridge.py:465](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L465)直接缓存 `nav_msgs/Path`；第 568—569 行订阅裸 Path 和 PoseStamped。桥没有订阅完整 Route 或原子任务身份。第 473—477 行收到目标时直接清除 cancelled 状态。

   **使用模拟 ROS 消息接口调用实际回调得到：**

   ```text
   Route / goal_task 身份订阅：无
   旧 Path，无 Route 身份：接受并输出非零速度
   cancel 后：输出 0
   重放旧目标，仍使用原旧 Path：恢复非零速度
   无新 pose/cloud，时钟推进至 99999：仍可输出非零速度
   ```

   缺少全局路径时拒绝的正例成立，但已有旧路径、取消后迟到目标、旧版本和失效输入未得到同等保护。

   **必须修复：**SCAN 消费并校验完整、原子绑定的 Route；绑定任务代次、修订、地图、视图、能力及有效期。取消和失效必须保留撤销线，旧目标或旧路径不得解除停止。

4. **F4｜P1，高：SCAN 校验参考点，未闭合实际轨迹扫掠与实际速度制动门。**

   [scan_local_bridge.py:303](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L303)检查位姿、目标及保存的参考路径点；[verify_path_points:639](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/common/traversability/navigation_traversability/map_v1.py#L639)不检查点间经过的格及静态有向边。桥也没有以实际重规划 B 样条作为此处门控输入。

   **复现：**

   - 两端格可通行、跨面边 blocked：`view_path_error()` 返回 None。
   - 两端格可通行、中间格 unknown：`view_path_error()` 返回 None。
   - 配置 `max_vel=0.4`，向实际 `on_scan_cmd` 回调输入 `1.0 m/s`：两路速度出口仍输出 `1.0 m/s`。

   第 235 行的制动检查只核启动参数；[on_scan_cmd:512](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py#L512)未对收到的实际速度再次调用。按当前 profile，`v=1.0` 的停车距离为 `0.6 m`，超过策略 `brake_margin_m=0.3`；独立调用制动检查会报 `E_TRAV_BRAKE_BOUNDARY`，实际出口却未拒绝。

   **必须修复：**实际执行轨迹、机体扫掠及两路速度出口均受同一视图和实时门约束；在输出前检查实际速度、源时间、身份及停止距离。当前包络参数派生正确，不能替代这些检查。

5. **F5｜P1，高：启用视图没有同时启用必需实时门，gait 严格模式也未随策略装配。**

   [app_runner_prepare.py:305](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/platform/nav_platform/framework/nodes/app_runner_prepare.py#L305)设置 `require_traversability_view=True`，没有设置 `require_live_terrain=True`。[native ros_node.py:541](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/local_native/ros_node.py#L541)及 SCAN 桥均默认关闭实时地形检查。

   最终矩阵的 SCAN 实际启动日志明确包含：

   ```text
   require_traversability_view:=true
   require_live_terrain:=false
   ```

   源码中查到实时观测订阅与离线构建器，没有查到为这条执行链发布所需实时评价观测的生产接线。

   此外，[stair_gait_guard_node.py:92](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/platform/nav_platform/framework/nodes/stair_gait_guard_node.py#L92)的 `strict_gate_source` 默认 False；生产装配未查到设置该参数的调用，严格模式目前主要由单元测试覆盖。

   **必须修复：**要求新策略的执行组合必须具备并启用实时观测门；缺少生产者或接线时 preflight 拒绝。涉及 gait_guard 的装配必须禁止 declared 回退。不能仅因新增了可选参数就判消费点完成。

6. **F6｜P1，高：实时评价缓存不会自然过期，跨面几何没有实时复判，SCAN hold 也未形成许可锁存。**

   [live.py:40](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/common/traversability/navigation_traversability/live.py#L40)仅在评价时判断新鲜度；第 221 行 `live_route_check()` 没有当前时间输入。[route_execution.py:91](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/local/spatial/local_native/route_execution.py#L91)持续复用该评价。

   **实际 Route 执行函数复现：**

   ```text
   观测 stamp=49，max_age_s=10
   t=50 接受路线
   t=70 调用 check_active_route()
   返回 None，reference.state 仍为 running，没有停止锁存
   ```

   [live.py:157](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/common/traversability/navigation_traversability/live.py#L157)对边主要检查静态边和实时端点是否 passable，没有重新计算跨面高差。将两端实时 `z_mean` 差改为 `0.30 m`、两格自身保持平整时，`live_route_check()` 仍返回 `ok=True`。

   静态视图有效期也只检查 `valid_until`，忽略 `max_age_s`；具有 10 秒有效期的视图在 `now=2000` 仍可通过校验。SCAN 的动态错误主要影响当次速度输出，后续新鲜数据可恢复旧任务，没有所要求的新许可解除流程。

   **必须修复：**消费时重新判断有效期，并使用单调墙钟处理停钟、丢包和看门狗；实时逐边重算几何；失效撤销在途结果并锁存 hold，经有效评价、新鲜观测和新许可共同解除。

7. **F7｜P1，高：PCD 与运动学校验以高差阈值代替地形分型，16° 连续坡可被放行。**

   [pcd_geometry.py:219](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/common/traversability/navigation_traversability/pcd_geometry.py#L219)使用 `step_split_m=0.06` 判断相邻高差；超过阈值的变化不再计入连续坡度。[kinematics.py:48](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/common/trajectory_validation/trajectory_validation/kinematics.py#L48)也对 `|dz|>0.06` 跳过坡度检查。

   **复现：**构造 3×3 连续平面采样，分辨率 `0.4 m`，真实坡度 16°，相邻高差约 `0.114698 m`。提取器输出 `step_height_m=0.114698、slope_deg=0`，编译结果为 **9 格全部 passable**。同坡度轨迹调用 `check_kinematics_limits(..., max_step=.12, max_slope=15)` 返回空违例列表。

   原始 z 统计确实保留，但几何判定仍错误。避免把楼梯误判为坡道，不能同时把超限坡道当作楼梯放行。

   **必须修复：**依据连续几何及过渡类型区分台阶和坡面；覆盖多个分辨率下的坡度边界、台阶边界及去趋势粗糙度负控。

8. **F8｜P1，高：`traversability_map/v1` 校验不足以落实适用域和静态 passable 语义。**

   [map_v1.py:524](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/common/traversability/navigation_traversability/map_v1.py#L524)未完整核对视图自身的域、目标、场景及模型绑定；对格状态主要检查“非 passable 类不能置 passable=True”，没有验证 passable 所需几何。

   **内存负控结果：**

   ```text
   视图 execution_domain=real_robot、target=arm：
       在指定合法仿真 profile/policy 后，validate_view() 仍返回 True

   x86_sim_fixture 视图：
       按 two_floor_nav 场景校验仍返回 True

   无测量 geometry 的 unknown 格改成 class=passable、passable=True：
       合法重算摘要后仍返回 True
   ```

   另外，[Support 直启入口:64](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/navigation/algorithms/planning/global/spatial/support/topic_node.py#L64)等允许 profile/policy 同时缺省，从而跳过重新解析能力策略的校验。

   **必须修复：**运行消费统一执行完整结构、域、场景、模型绑定及能力语义校验；必需 profile/policy 不得缺省。passable 必须具备可核验的必要几何，并满足所绑定的能力及条件。

9. **F9｜P2，中：文档“完成”表述超出当前实现和运行证据。**

   [证据 README:10](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/note/进度/00_专题/00_T-20261221-04_通行能力地图施工证据/README.md#L10)、第 16 行和第 35 行，以及[P8 补丁稿:13](https://github.com/javencpdd/ros1-slam/blob/31a32a5c774e3c7fe6f8c04744b25ee2976aaf16/note/计划书v9.1/27_T-20261221-04_通行能力地图与仿真策略补丁稿.md#L13)，把实时复判、失效锁存和消费点处理写成已完成；F1—F8 已证明这些表述不成立。

   还有两处证据口径需要纠正：

   - 最终 8 跑的验证结果仍注明 `global_corridor_following=NOT_ESTABLISHED`。这些是到达实验 PASS，不能扩展成完整走廊、实时失效及停止链验收 PASS。
   - README 第 48 行把终态 `z≈1.1` 称为载体重心。trace 中该值是导航 pose；`gazebo_model.xyz.z≈1.4`，与 `carrier_center_z=0.3` 一致。

   **必须修复：**按实际能力拆分结论，并补充本报告负控的回归证据。部分证明进程参数和代际的 `.runtime/ros_logs` 当前可读，但未纳入 Git；应归档必要的可追溯摘要。

安装和既有证据核验结果保留如下，不能因代码 FAIL 而抹去。

| 核验面 | 本次结果 |
|---|---|
| profile、原图保留 | `lite3_robot_v2.json` 和 two_floor `maps/open.json` 相对本任务前未改；策略引用 profile 摘要，并记录 generic_sim/Lite3 仿真假设绑定。 |
| 视图重建 | two_floor 视图在内存中重建为同字节；`tm-920a0ec5c5ca85aa`，6000 格、236 有向边。 |
| Console / views.json | 精确 view_id、地图版本及场景解析正例成立；未支持场景明确拒绝。归档 Console 40 项测试通过。 |
| 最终安装代际 | 确认为 `75d222cb22d002385aca7bbf7fee0196c465b526f3a87f48d3867c33b78de373`。 |
| 17 安装副本 | **现场只读核验通过。**从容器 `19aade9f01b5` 直接读取 17 个安装副本的 SHA-256，与当前源码及归档记录比较，17/17 相符。 |
| install.ready | 实际 `install.ready.json` 可读；实际 `identity.json`、`install/setup.bash` 摘要与 ready 记录一致。 |
| 构建 | `E/evidence/build_x86_sim_final_08d9.log` 记录 rc=0。 |
| 尝试归档 | d391、3b0b、3ba0、d253 的失败摘要、结果和日志存在；未发现其被改写成最终通过。 |

最终矩阵的 `result.json`、`result.app.json`、trace 和可用运行日志已逐组核对：

| 组合 | r1 | r2 |
|---|---|---|
| Support + local_native | PASS | PASS |
| Support + scan_planner | PASS | PASS |
| PCT + local_native | PASS | PASS |
| PCT + scan_planner | PASS | PASS |

8 次均记录 `app_rc=0`、`preflight_rc=0`、到达及装配检查通过。native 的 99 条局部轨迹消息均含 traversability 信息；SCAN 的 8 条轨迹消息仅含地图版本、原因和轨迹，没有对应身份绑定。**矩阵到达结果真实，但其覆盖范围有限。**

`scan_nav` 的披露基本真实：c928 旧路径 flat PASS；ramp 首试 FAIL、重试 PASS，首试失败目录仍保留。新视图策略由于 `scan_internal` 缺适配器而拒绝，维持 NOT_RUN，不能算新策略通过。真机、ARM 同样保持 NOT_RUN。T-20261221-01 的 far_scan FAIL 及安装差异旧记录没有被本卡替代。

`interfaces` 的 `v9.map/3` 摘要红项确属既有问题：本任务前后的 schema 实际摘要均为 `f2fa6177…`，registry 均记录 `8af376d7…`。本任务修改的 route schema 摘要已同步。因此这条红项应继续登记，不归因于本次变更，也不能把整个接口套件报为全绿。

本次独立补跑 **30 项通过**：planner 集成 14、capability 8、SCAN 桥基础测试 5、two_floor 视图重建 2、仓库视图登记正例 1。其余测试结果按归档日志核验，未冒充本次重跑。新增内存负控复现了上述实现问题；例如既有实时失效测试通过手工注入 `status=hold` 检查停链，未覆盖真实时间流逝导致的缓存过期。

P8 补丁稿及 note 入口登记均存在，“未落册、笔权在主理人”的边界清楚，本身不构成误报；需要修正的是稿内已完成能力的表述。Console Web 控件未新增、scan_nav 新策略未运行、真机/ARM 未运行等残余均有披露，但登记残余不能替代必需验收通过。

**放行前必须完成 F1—F8 的实现整改、F9 的口径修正，并在新同字节代际上补齐方向禁行、unknown 扫掠、旧任务重放、实时过期/丢包/TF、实际制动及坡面分型负控，再重跑四组合矩阵并交独立复审。当前结论保持 FAIL。**