# 07｜Gazebo 仿真与桥接架构

> 最新更新时间：2026-11-30 CST · 正式设计基线 `ROS1-SLAM-v9.1-20261130`。主理人已签发重构路线并认可 R0-01。原文的待签发、未同步及现场状态均按原审查时点解读。R0-02 待明确施工授权，R0-05 仍按原五项裁定。
>
> [Notion 原页](https://app.notion.com/p/42780c1f022081f2a973d9c59c9f8267) · [逐页版本映射](版本映射.json) · [正式计划书](../../note/计划书v9.1/README.md)

**现行专项设计｜2026-11-29 统一基线（已整合，待主理人签发）**

现行跨域规则与实施前确认节点见 [13｜总体架构整合与冻结审查](13_总体架构整合与冻结审查.md)；总体及01～13为同一当前设计，正式签发及Git同步尚未完成。

基线：[562ee3de](https://github.com/javencpdd/ros1-slam/commit/562ee3de3e24f01f98422482cacb2440bba87453)。继承总体设计与01～06：真机接口优先、算法组件化、同源异视图、独立安全、测试方案集中管理、可视化只读。保留现有仿真子项目，不新建平行导航系统。不设计详细迁移步骤，不启动真机，不调整冻结判据，多机器人协同暂缓。



## 1. 目标与独立边界

Gazebo 子项目负责虚拟环境、设备、载体、仿真运行、生产接口桥、故障注入与独立观测。主系统拥有算法、BT、装配、安全和正式测试方案/判定。可视化仅启动显示客户端、连接数据源、回放，不启动物理或导航。MuJoCo 独立实验室负责接触运动策略、能力实验及证据导出，不成为 Gazebo 或导航主系统的必选依赖。

```txt
主系统 Verification / Runtime（选择并启动仿真实例）
                         ↓
Gazebo Server → World / Robot Model / Sensors / Carrier
                 │                   ↑
          虚拟传感与遥测        授权运动命令
                 ↓                   │
          Simulation Bridge ↔ 生产接口
                 ↓                   ↑
          SLAM/Localization → Planning/Tracking → Safety
          （同一生产算法，BT 任务编排）
Gazebo GT / 事件观测 ──────→ 独立 Evaluator
Visualization ← 只读 ROS/Gazebo 数据 / 记录
```

桥是逻辑契约边界，不要求全部数据经过一个节点。已符合生产消息及语义的插件可以直接接线。虚拟模型、插件、桥不调用业务规划器，不为具体全局算法各复制一套仿真器。测试需要的 GT 直入定位仅限显式 GT 隔离实验，禁止在 EST 生产链中作为回退。桥只依赖独立公共安装契约（Interfaces 等必要包），不 import Platform/Algorithms 内部源码；仿真专属适配归 Simulation，主系统按部署配置装配生产算法。命令必须来自 Safety 唯一授权出口，载体专有运动语义明示。

## 2. 当前真实实现及限制

| 实现 | 源码观察与架构判断 |
| --- | --- |
| [simulation README](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/README.md) / [Makefile](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/Makefile) | 独立 ws、7个Catkin包、独立 build/install/release/test；编译需发现P1消息等，运行有P1 exec\_depend；并非零依赖 |
| [lite3\_gazebo\_sim package](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/package.xml) | Gazebo、xacro、机器人状态、虚拟雷达、lite3\_drivers/faster\_lio/lite3\_slam 的运行依赖；保留现有包边界，生产算法装配移交主平台是目标职责，不是已实现 |
| [m2\_gazebo.launch](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_gazebo.launch) | world、spawn、xacro、use\_sim\_time；固定容器插件路径；调用真机壳包 sim\_adapter --input custommsg --no-imu；GT frame 历史默认 odom/base\_link，隔离需显式参数 |
| [app\_world.launch](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/launch/app_world.launch) | 已有 world-only 入口，不创建机器人/桥，由外部图创建载体；可复用为独立环境启动 |
| [lite3\_planar.xacro](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/urdf/lite3_planar.urdf.xacro) | fixed关节刚体盒、Mid360 ray 10Hz、IMU 200Hz、15°配置及传感安装；cmdTimeout=10.0 是当前配置，不是建议真机阈值 |
| [lite3\_planar\_drive.cpp](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/src/lite3_planar_drive.cpp#L71-L105) | dynamic 用 SetLinearVel/SetAngularVel，保留z及roll/pitch响应；kinematic 用SetWorldPose；ROS时间超时，只能证明简化载体，不是四足驱动或真实制动 |
| [gazebo\_carrier3d\_node.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/v8_simulation/scripts/gazebo_carrier3d_node.py#L81-L174) / [carrier\_kinematics](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/v8_simulation/scripts/carrier_kinematics.py) | map-frame xyz、monotonic积分/0.5s lease、支撑边界截断与snap、SetModelState；直接发pose及localization\_ok=true，服务异常可被吞掉。仅适用GT运动学隔离实验，不能作为EST定位、真实支撑/接触或物理停稳证据 |
| [Livox plugin](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/Mid360_simulation_plugin/livox_laser_simulation/src/livox_points_plugin.cpp#L540-L595) | 使用扫描模式与ray range，CustomMsg timebase取CLOCK\_REALTIME的tv\_nsec，header使用ROS now；模拟逐点时间的时域/运动一致性不能由消息类型保证 |
| [sim\_adapter](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/00_drivers/lite3_drivers/scripts/sim_adapter.py#L114-L145) / [转换入口](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/00_drivers/lite3_drivers/scripts/sim_adapter.py#L174-L226) | CustomMsg→XYZI→PointCloud2，time=0（整帧瞬时）、ring=i%32，保留原戳，固定rslidar；可按匹配位姿滤地下点。可合成IMU，但M2明确--no-imu。须声明有损及合成，不声称真机扫描时序 |
| [m2\_cmd\_relay](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/scripts/m2_cmd_relay.py) | 历史仿真 Twist relay；IMU旋转用TF，已有frame校验/防重复旋转/monotonic等待。不能用无安全仲裁的直通relay代表正式链 |
| [sim\_pose\_source](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/scripts/sim_pose_source.py) / [gazebo\_truth](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/v8_simulation/scripts/gazebo_truth.py) | 位姿中继/仿真真值输出；应按GT/EST用途分别声明、唯一发布者与时效，不能用话题名判定来源 |
| [sim\_scene](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/scripts/sim_scene.py) | 热插拔spawn/delete模型，默认/tmp状态文件；不更新静态导航地图，需会话隔离；正式静态场景固定 |
| [two\_floor scene.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/scenarios/two_floor_nav/scene.py) | 同一几何生成world、support map、task/app/registry；通过sys.path及V8\_PLATFORM\_ROOT引用主平台源码与graph；不是完全独立，需分开环境资产和测试装配职责 |

现有7包：lite3\_gazebo\_sim、lite3\_description、livox\_laser\_simulation、v8\_simulation、local\_sensing\_node（目录local\_sensing）、map\_generator、mockamap。完整目录树确认这些package.xml。v8\_simulation 另含 MuJoCo drop\_world 探针，不是四足能力实验；dynamics/含策略与接触实验，目标归独立 locomotion\_lab。第三方插件按功能维护来源、许可证与锁定版本，不假定当前README的“原样复制”已由本轮逐字节核验。

## 3. 独立工作区与依赖

保留 simulation 子项目及独立 Catkin 构建/测试/发布能力；共享生产接口（ROS标准消息、项目自定义消息/契约）由主项目唯一维护并安装供消费。独立开发不等于完全无依赖：依赖已安装接口和必要库可以接受，不应必须取得主平台内部Python源码、业务Graph或启动所有算法才能启动Gazebo。

```txt
ROS1 Noetic / Gazebo Classic 11 / 必要基础依赖
            ├── 主系统生产接口安装产物
            │       ├── Navigation 源码与目标构建
            │       └── Simulation 独立源码与构建
            └── x86_sim 集成运行（装配两个已匹配的产物）
真机目标：原生ROS1 + 主系统 + 真实设备适配，不含Gazebo
```

当前 [target\_workspace.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/build/target_workspace.py) 支持x86\_sim额外源码根，[profiles.json](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/tooling/build/profiles.json) x86\_sim根集合包含主系统和7个仿真包，lite3根不包含这些包；m20 unsupported。现有独立Makefile与x86组合构建共存；目标以独立安装产物作为正式交付和集成方式，合并源码构建仅用于显式开发兼容，禁止同名包的两份不同产物被source顺序静默覆盖。实际安装闭包、插件路径、build/devel/install指纹、CPU/ABI和外部依赖必须预检。当前 [compose](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/docker/docker-compose.yml) 有sim/sim-viz、sim\_ws别名及固定master端口，不能称已支持任意并发仿真实例。目标通过会话配置注入路径、端口、ROS\_HOME、日志和产物目录，不写死主仓绝对路径；独立headless运行，GUI客户端可选附着。构建细节在12专项。

## 4. 逻辑目录

```txt
subprojects/simulation/
├── README.md / Makefile
├── ws/
│   ├── src/                     # Catkin包的唯一源码根
│   │   ├── sensors/              # 虚拟LiDAR/IMU/Camera/Range插件或配置
│   │   ├── models/               # 机器人模型、URDF/Xacro、载体
│   │   ├── environment/          # World加载、场景生成、动态对象
│   │   ├── bridges/              # 生产传感/状态/运动协议适配
│   │   ├── runtime/              # 仿真实例启动、就绪、停止、重置
│   │   ├── faults/               # 可控故障执行端
│   │   └── truth/                # 独立GT观测
├── assets/                        # world、环境模型、mesh、场景声明
├── configs/                       # 仿真配置、传感器与载体模式
└── tests/                         # 仿真自身跨包测试（包内单测就近）
navigation/verification/           # 主系统正式测试方案、执行及评价
navigation/interfaces/             # 生产与测试端口契约
workspaces/simulation/             # 按target/ABI/build-key生成build/devel/install
subprojects/visualization/         # 只读客户端、布局、回放
subprojects/locomotion_lab/        # MuJoCo运动能力实验
```

目标职责不是强制每目录一个ROS包；现有包可保留原始内部布局。资产只存一份，包通过安装资源或配置引用；可继续放在所属包的worlds/models/urdf内，不另复制到assets。真实robot description由robots维护真机几何/标定，Gazebo专属碰撞、惯量、插件与简化模型在此处维护，按版本引用实机profile；不因外观相同认为物理等价。

## 5. 模型与运动载体

| 模式 | 现有/目标 | 可验证范围 | 不可推导 |
| --- | --- | --- | --- |
| Planar rigid-body | lite3\_planar dynamic | 平面命令、转向、传感器闭环、简化碰撞响应 | 四足步态、真实刹车/爬阶 |
| Planar kinematic | 同插件kinematic | 隔离运动学及故障诊断 | 接触/碰撞物理 |
| Spatial kinematic | gazebo\_carrier3d | 多层路径几何、局部执行、命令驱动及声明支撑近似 | 真实传感估计、腿接触、防坠或真机能力 |
| Articulated quadruped | 未来有真实关节模型与控制器才声明 | 指定模型/控制器接触运动 | 未验证真机性能 |
| MuJoCo Lab | 独立项目 | 指定策略/物理参数的能力实验E2 | Gazebo传感导航等价、真机许可 |

在 Gazebo 里显示 Lite3/M20 Pro 外观不表示底层使用相同关节控制。载体模式、模型、碰撞几何、支持输入自由度、坐标参考、时基、是否读声明地图/真值、允许范围纳入仿真profile与运行记录。M20 Pro尚无已核实生产适配及本轮验证的Gazebo模型，不复制Lite3结果。

生产接口主路径为机器人机体系vx/vy/wz及适用运动模式；Gazebo桥把Safety授权命令转为虚拟设备命令。历史map-frame xyz载体保留为专用实验模式，不强制通过生产平面速度接口伪造真实台阶运动。真机等价导航测试应使用对应运动模型与生产接口；若不能物理执行该地形则保留限制/NOT\_RUN或转独立E2验证。不得按规划轨迹瞬移或通过载体snap掩盖错误路径；现有支撑截断/snap仅在明确声明范围内评价，另记录实际命令积分与独立世界位姿。

## 6. 虚拟传感器及桥

| 数据 | 仿真来源 | 生产接口与质量 |
| --- | --- | --- |
| LiDAR | Mid360 ray/CSV扫描插件，或简化depth/render | PointCloud2/原生格式；保留真实模拟源戳、frame及字段；time/ring等合成明确标注 |
| IMU | Gazebo IMU插件；历史差分合成可作限定fixture | Imu、单位轴向、比力/重力、协方差、采样时序；禁止合成与插件双写 |
| Camera/Depth | 相机插件 | Image/CameraInfo/点云，光学frame、内外参、曝光/采样 |
| Range | 模拟测距插件或明示fixture | 探头身份、有效范围/无回波；不能无数据时伪造安全距离 |
| Telemetry | 模拟载体/关节状态 | Odometry/JointState/RobotState/Health，注明估计/模拟反馈及可用项 |
| Motion/Gait | 已授权运动请求 | 按载体转换，模拟设备确认不能充当真机ACK |

桥承担消息布局、单位、坐标转换、时间、能力/健康及命令映射；不负责通用点云分割、地形提取、定位或规划。插件直接输出合规数据时不额外中继。禁止把GT机身位姿注入生产定位或利用未声明GT过滤传感数据；虚拟传感器由模拟世界计算观测属于仿真本身，但额外使用GT后处理须明示范围，不能当真机预处理。仿真传感器noise、FOV、遮挡、扫描模式、延迟、频率等按profile版本记录及独立验证；不虚构物理逼真度。

时间分离：Gazebo /clock和仿真采样时间用于消息及TF对齐；monotonic用于运行超时、租约与清理。停钟、reset、回跳、低RTF分别判定；旧数据不能靠now重打戳变新鲜，恢复时清除失效命令/缓存并重新就绪。当前planar xacro cmdTimeout=10s及插件ROS时间检查属于既有载体配置，需保留原验收范围，不能据此代替05的独立wall watchdog；本篇不调门值。

GT隔离：EST链只使用模拟传感器→生产SLAM/Localization→生产TF；GT独立topic和gt\_odom→gt\_base，绝不连生产TF。当前M2需显式GT frame参数，目标EST默认隔离且启动审计。GT模式则显式标注允许直接位姿用于孤立算法实验，不混用证据。[M2 FAR Graph](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/fixtures/graphs/graph_3d_m2_lio_bt_far.yaml#L170-L221) 已有 LIO估计、pose\_plan、FAR/Local Native/BT/Mux连接，GT仅诊断的目标接线；保留实际已验证范围。

## 7. 场景资产与同源地图

场景负责环境实体和可控变量，不拥有业务验收门槛。建议分为基本平地/走廊、静态障碍与死胡同、坡道/楼梯/多层、复杂建筑、动态对象；随机场景记录seed及最终几何。场景声明包含world/model资产、版本与hash、坐标对齐、出生位置、物理配置、障碍实体、允许事件与资源。测试方案另外引用任务起终点、组合、触发和Criteria；同一个world可用于建图、定位、全局、局部和完整导航，无需复制五份world。

已有 [two\_floor README](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/scenarios/two_floor_nav/README.md) 是同一几何生成world与声明support map的示例；声明地图适合隔离规划实验，不能当SLAM实测。场景可提供三类来源：仅世界（从传感器实际建图）；已知几何声明图（隔离规划）；此前独立建图资产（定位/导航）。真实/声明/GT与地图hash及map↔world变换分开；静态视图按03统一资产注册。生成器使用公共地图接口/转换，不依赖主平台私有Graph；任务与app配置由主系统方案/装配生成。历史 world、判据载体与hash保持。

热插拔适用于受控动态障碍、感知扫描、演示；静态导航场景变化时重新加载匹配地图/显式版本更新并重规划，不能沿用旧静态图判定为同一条件。现有sim\_scene不更新地图；正式场景冻结，运行中变化必须为预登记事件。生成物world/地图/visual/collision一致性独立检查。

## 8. 故障注入与环境控制

主系统TestPlan定义故障类型、触发条件、预算、预期和评价；Runner按运行权限调度；Gazebo Fault Adapter执行虚拟设备/世界可控动作并回报实际事件，不负责判定PASS。建议故障类别：

| 类别 | 仿真侧能力 | 观察要点 |
| --- | --- | --- |
| 传感器 | 断流、降频、延迟、丢帧、冻结源戳、异常值 | 故障实际发生，生产链健康/停机 |
| TF/时间 | 受控停止指定发布者、停钟、回跳、外参错配 | 单写者、不用第二个Bool发布者假装失效 |
| 环境 | spawn/move/delete指定障碍、遮挡 | 注入时间、实体、感知确认与重规划 |
| 设备/命令 | 模拟反馈失联、延迟、命令超时、模式失败 | 授权撤销、命令抑制、独立停稳 |
| 进程 | 通过Runner注入真实节点退出/重启 | 只操作本次拥有的进程，退净 |

复用既有 [m2\_negctl\_tf\_runner](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/verify/m2_negctl_tf_runner.sh) 及主系统TF/定位/障碍探针，按06保留负控判据。故障注入端仅存在隔离模拟运行域，真机目标不构建/不启动，不可由通用Console任意绕过。清理应按会话拥有资源，避免广泛pkill或全局/tmp状态碰撞；运行结束收集事件回执、真实话题/源戳、世界状态及清理结果。

## 9. 与06测试库和可视化的接口

Simulation Runtime 逻辑能力：启动指定world/model/sensor/bridge profile、就绪及健康、执行白名单仿真事件、获取独立观测与资产指纹、停止与清理。具体ROS service/CLI协议另审，不增加不必要常驻服务。主系统Catalog选择TestPlan及Scenario引用，Runner启动或连接经验证的仿真实例，装配生产组件、下发任务或独立测试输入，采集生产/GT证据，Evaluator使用冻结判据。运行记录绑定唯一 ResolvedConfiguration、独立 workspace/install 的构建与实载插件指纹、世界/模型/桥/地图版本、真实端口、时钟及事件回执。Simulation自身tests只测插件加载、虚拟传感数据、模型/场景、桥、GT、时钟及故障执行；正式导航结果由主系统。M1/M2/P4既有入口及证据可被引用，不另起07专属导航验收体系。

E0/E1/E2/E3继承06，Gazebo简化刚体即使有接触响应也不能证明四足E2能力；GT/EST、声明/实测地图、载体代际、seed、运行产物和判据版本独立记录。可视化仅经08受限只读观察接口/隔离镜像或记录附着，不启动世界或任务、不改变证据；原生GUI可修改世界时仅限隔离非正式开发；GUI关闭不影响headless正式实验。ROS/Gazebo master、时钟及模型资源会话隔离是测试工程隔离，不展开多机器人架构。

## 10. 待评审决策与限制

| 编号 | 建议 |
| --- | --- |
| SIM-01 | 保留独立仿真工作区及发布能力，依赖公共安装接口，不依赖平台内部源码 |
| SIM-02 | 虚拟设备/场景/载体/桥/故障/GT归仿真，算法BT及正式判据归主系统 |
| SIM-03 | 生产契约优先，已兼容插件直接接入，必要时桥接 |
| SIM-04 | 区分平面刚体、运动学载体、真实关节接触模型，禁止证据互代 |
| SIM-05 | EST默认GT隔离，历史GT实验明确独立 |
| SIM-06 | 统一源时钟语义及独立wall保护，合成字段和模型限制明示 |
| SIM-07 | 场景资产独立，world/声明图同源可追溯，建图成果另分 |
| SIM-08 | 受控故障注入，主系统定义条件与判据，仿真执行并回执 |
| SIM-09 | 统一主系统测试入口；仿真自身组件测试独立 |
| SIM-10 | headless独立运行，客户端只读附着；MuJoCo能力实验为独立子项目 |

[技术债台账](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md) 仍为权威：M2五条0/5、四组0 PASS，local\_planner 234项7F+3E为记录、面归属修复尚未现场复验；Stage C FAIL+DEFERRED\_TO\_G8，CAP在线未授权。冻结支撑关联、碰撞、净空、制动、到达约束不改。本次只读取固定源码树及主要仿真入口、插件、模型、桥、场景、构建、Graph与文档，未运行Gazebo、构建或真实设备，未检查全部17世界/所有传感器模型及外部依赖许可证，未修改GitHub。目录、接口和默认模式是建议，不宣称已实现或通过。
