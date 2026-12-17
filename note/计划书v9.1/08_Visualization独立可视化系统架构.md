# 08｜Visualization 独立可视化系统架构

> 最新更新时间：2026-11-30 CST · 正式设计基线 `ROS1-SLAM-v9.1-20261130`。主理人已签发重构路线并认可 R0-01。原文的待签发、未同步及现场状态均按原审查时点解读。R0-02 待明确施工授权，R0-05 仍按原五项裁定。
>
> [Notion 原页](https://app.notion.com/p/42780c1f0220811481dbc9c768918e7a) · [逐页版本映射](版本映射.json) · [正式计划书](../../note/计划书v9.1/README.md)

**现行专项设计｜2026-11-29 统一基线（已整合，待主理人签发）**

现行跨域规则与实施前确认节点见 [13｜总体架构整合与冻结审查](13_总体架构整合与冻结审查.md)；总体及01～13为同一当前设计，正式签发及Git同步尚未完成。

上级：[ROS1-SLAM｜总体系统架构设计基线](总体系统架构设计基线.md)。以该最新总体基线为唯一架构依据，固定源码审查基线：[562ee3de](https://github.com/javencpdd/ros1-slam/commit/562ee3de3e24f01f98422482cacb2440bba87453)（main，完整递归树16,273项，未截断）。本文只维护现行设计，不保留废弃方案；源码事实和技术债不等同于设计版本。未实施迁移，不修改冻结判据，不授权真机。



## 1. 定位与独立性

Visualization 是六大系统之一，负责显示客户端、数据连接、布局、只读显示适配、回放和诊断，不负责运行导航、物理仿真、控制机器人、正式测试判决。可以独立打开离线资产，无 ROS master 时不自动启动生产图。关闭、崩溃、断连不得改变生产任务、运动许可或被观察系统生命周期。订阅可能影响 lazy publisher、CPU/网络/RTF，必须测量而非假定零影响。

```txt
Navigation ──生产只读数据、状态、地图、TF──┐
Gazebo ──场景/观测/显式GT评价数据──────────┤
MuJoCo Lab ──只读显示接口/实验记录─────────┤
Evidence / Maps ──bag/trace/资产及索引──────┤
                                         ▼
       Visualization: connection / layout / display adapter / replay
          ├ RViz         机器人、点云、路径、TF
          ├ Foxglove     远程3D、消息、曲线、诊断
          ├ Gazebo Client   场景、模型、传感器观察
          └ MuJoCo Viewer   关节、接触、运动记录
                         │
               截图/视频/只读诊断
                         ▼
            Console（嵌入/链接） / Website（发布）

任务请求：Console → Mission/BT → Algorithms → Safety → Device
实验控制：Verification Runner → Runtime/Simulation
可视化不在上述命令链路内。
```

独立不等于所有客户端同一进程、同一工具链或所有场景使用一个 viewer。Gazebo server 属07；MuJoCo动力学、控制循环及同进程原生viewer入口属Lab；08只管理展示入口、观察配置、回放，支持可选集成，不启动实验。Console 拥有任务权限，Verification 拥有证据/判据，Website 静态发布。

## 2. 现有实现及源码审查

| 源码 | 已有能力及实际缺口 | 现行设计要求 |
| --- | --- | --- |
| [docker/viz.sh](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/docker/viz.sh#L111-L161) | X/GL自检、gzclient、RViz；无master会启动m2\_gazebo，缺cloud\_registered会启动m2\_mapping；第三方布局回落不等价 | 仅附着客户端，缺数据提示/有界等待，不启动生产服务；移除隐式回落 |
| [sim\_viz.sh](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/sim_viz.sh#L64-L103) | 启停容器、gzserver与gzclient、X授权；按进程名停止 | 仿真服务归07，08仅清理本会话拥有客户端/桥/显示资源，不杀共享服务 |
| [app\_runner\_execute.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/nodes/app_runner_execute.py#L200-L267) | 启动marker/picker/RViz，补world→map、写robot\_description、默认关节及pose\_tf（z\_offset=.18），还订阅markers | Runtime/Runner拥有业务及正式取证；08不能补生产TF或改变图；显示依赖不得进入正式验收必要条件 |
| [nav3d.rviz](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/fixtures/rviz/nav3d.rviz) / [operator\_surface\_picker.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/nodes/operator_surface_picker.py) | RViz PublishPoint/SetInitialPose；picker从clicked\_point解析支撑面后发布latched PoseStamped规划目标 | 只读布局移除写操作；目标选择交09，身份/地图/支撑面绑定任务请求，不能直接发goal |
| [nav3d\_viz\_node.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/nodes/nav3d_viz_node.py#L70-L170) | SupportMap、Path、trajectory String、pose、goal→MarkerArray/采样Path；统一frame/新stamp、latched local\_path，回调重画静态面 | 保留转换能力，显式源时间、坐标、任务身份、空路径/取消清理、静动态分频；采样Path仅显示 |
| [bt\_stage\_marker.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/lite3_bt/scripts/bt_stage_marker.py) | 只读BT状态及pose生成阶段文字 | 通用展示adapter复用，BT状态仍由Mission拥有 |
| [mapping\_viz.launch](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/70_bringup/lite3_bringup/launch/mapping_viz.launch) / [map\_snapshot\_pub.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/70_bringup/lite3_bringup/scripts/map_snapshot_pub.py) | 累积点云、latched快照、固定camera\_init、体素降采样；写生产参数、默认关节和body→TORSO | 正式地图归Maps；有损展示快照标注来源/粒度；模型资源来自Robots，合成姿态仅隔离显示域 |
| [docker/foxglove/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/docker/foxglove/README.md) / [gen\_foxglove\_layouts.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/gen_foxglove_layouts.py) | ROS1 rosbridge、定位/导航/任务三布局、生成JSON；布局含固定话题、定位含GT、String轨迹误配3D的风险 | 按实际图绑定逻辑端口、真实消息类型；GT默认关闭且独立标签，客户端导入导出实验 |
| [foxglove\_ws\_check.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/verify/foxglove_ws_check.py) | 握手、M2三关键话题、数据帧、local TF与WS收到边集；固定域/固定frame，边集未严格验证时间/多父/环路 | 复用为可参数化连接探针，主系统TF审计与独立客户端验收补齐，不能以握手或边集连通替代实际渲染 |
| [console/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/README.md) | agent白名单启停、只读订阅、网页3D及voxel\_stream | 观察/渲染/体素衍生视图能力可复用；任务及操作权限保留Console |
| [mujoco\_replay\_gif.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/mujoco_replay_gif.py) / [mujoco\_snapshot.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/mujoco_snapshot.py) | 依据qpos trace渲染GIF，按模型生成PNG；依赖旧sim dynamics及/tmp MJCF路径 | 以Lab公开版本化模型、场景、trace为输入；渲染不重新运行策略或冒充验收 |

目前不存在独立 subprojects/visualization 目录；可视化资产分散在docker、scripts、算法/设备包、平台和Console。第三方自带调试RViz及插件继续随组件，不复制成新算法。以上是静态审查，不是已重现事故或已验证独立性。

## 3. 目标结构与构建

```txt
subprojects/visualization/
├── README.md
├── launchers/            # attach / doctor / status / detach
│   ├── rviz/
│   ├── foxglove/
│   ├── gazebo_client/
│   └── mujoco_viewer/
├── connections/          # connection profile / discovery / preflight
├── layouts/
│   ├── rviz/
│   ├── foxglove/
│   └── common/           # 语义视图目录、生成与校验
├── adapters/             # display-only projections
│   ├── ros/
│   ├── geometry/
│   └── diagnostics/
├── replay/               # rosbag / trace / asset viewer / render
├── configs/              # client profiles / QoS-like display budgets / access
├── tests/                # unit / connection / layout / isolation / replay
└── docs/
```

逻辑结构，非迁移清单，不要求全部目录独立ROS包。RViz插件若需Catkin独立构建则在08维护轻量可选包；ROS1观察仅依赖已安装公共消息、必要插件及客户端；Gazebo client只需兼容客户端与模型资源；离线MuJoCo渲染可选Python/MuJoCo依赖；Foxglove远端客户端可无ROS。主系统和真机目标构建闭包不得依赖08、X、浏览器、GUI或渲染库。Docker依赖、X/GL/GPU软件降级由08 profile及tooling提供，不写死/opt/ros1-slam/ws/devel、sim\_ws、用户目录或IP。允许同网络命名空间运行观察桥，逻辑所有权独立，不强求独立容器。

独立运行入口建议统一为 visualization launcher 的 doctor/attach/status/detach/replay/render 子命令；实现可复用现有脚本并由统一 dev.py转发，命令名待接口冻结。不得提供默认一键起导航、起世界、建图、改场景、急停的观察命令。

## 4. 四类客户端职责

| 客户端 | 核心使用场景 | 不承担 |
| --- | --- | --- |
| RViz | 本地实时传感器、TF、地图、位姿、规划/轨迹、robot model、markers | 生产goal、initialpose、clicked\_point触发任务、改安全状态 |
| Foxglove | 跨机、浏览器/桌面ROS观察，3D/Raw/Plot/时间轴，记录回放（具体兼容版本需核验） | 直接发布任务/速度、写参数、生产服务调用 |
| Gazebo Client | 已运行世界的外观、模型、传感器可视观察 | gzserver生命周期、pause/reset/spawn/delete、物理编辑及teleop |
| MuJoCo Viewer | Lab显式只读观察入口，或版本化trace渲染/回放 | 策略推理、动力学实验启动、改变控制量/扰动、正式成功判定 |

Gazebo Classic原生GUI可修改世界；RViz默认Tools及Foxglove客户端可能具备发布/调用能力。不能将“只读配置”或隐藏按钮当权限边界。可核验的受限观察模式才符合目标；否则原生GUI仅允许隔离、非正式开发实验，由Simulation/Lab拥有其交互运行域，不得连接真机或正式只读验收域；严格观察使用隔离镜像/只读帧流/记录回放。MuJoCo原生viewer可能与仿真同进程且提供扰动、暂停等；由Lab显式选择受控模式或离线回放，08不另起动力学进程。

## 5. 连接与权限架构

### 5.1 ConnectionProfile / ViewProfile

ConnectionProfile 是08权威配置：source\_id/run\_id（或实时部署身份）、target/domain、ROS master URI、节点网络可达性/advertised address、Gazebo master URI、桥协议及endpoint、可选认证/隧道、源时钟、接口与部署digest、证据域、允许观察范围。端点是部署动态解析值，不把11312/11313/11537或9090当作业务固定值。ViewProfile 描述逻辑数据槽、允许类型、fixed frame规则、所需/可选显示、预算、布局及兼容版本；通过主系统ResolvedConfiguration提供的实际接线解析，不复制算法/安全参数。运行身份、连接地址和布局版本分开，避免选错同名图。

ROS1跨机不仅需要master可达，还需节点通告地址及XMLRPC/TCPROS数据面可达；容器通告127.0.0.1时，另一个容器即便能连master也可能收不到数据。[docker-compose.yml](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/docker/docker-compose.yml#L451-L499) 的rosbridge默认连开发roscore，端口默认loopback；现有Foxglove文档记录仿真同容器桥通过，不证明任意跨机或真机连接。选择Rosbridge (ROS1) 协议，不把rosbridge当成Foxglove WebSocket，不默认安装另一桥。另协议可选，须单独证明ROS1、消息和客户端版本兼容。

连接状态：DISCONNECTED → CONNECTING → SOURCE\_VERIFIED → DATA\_READY/DEGRADED → DISCONNECTED/ERROR；有界等待，断线标明最后数据/时间，禁止自动切换到其他图、回放或GT，明确重连和身份验证。没有生产源时可独立打开本地记录/地图；缺数据不拉起主系统。

### 5.2 权限与隔离

- ROS1本身没有可靠逐topic写入ACL。真机/正式观察域不向不可信客户端暴露原始master或可写rosbridge；建议单向观察中继/只读协议网关与隔离观察图，源端仅订阅白名单，消费端只得到镜像数据。网关允许订阅/取消订阅及必要只读元数据查询，拒绝advertise/publish、改参、任意service、action、控制消息；客户端不具备绕过访问生产图的网络路径。
- 本地可信开发域可直接订阅，但只读工具布局只是行为约束，不能宣称硬安全隔离；原生交互能力另属受控开发，不满足严格只读的正式域要求。网关/隔离模式为目标设计，当前未验证实现。
- 不开放未经许可的公网或LAN桥；默认loopback、按部署选择受控SSH隧道、认证/TLS及ACL；安全授权独立于显示连接。X11以最小用户权限、可撤销会话、受限socket/设备权限管理，不全局关闭X认证，不要求特权容器。
- 2026-12-18 主理人 OPN-06 补充裁定：实验阶段远程观察网关认证暂不实施，开放权限＋黑名单模式（未列默认开放）；默认监听 `0.0.0.0`，话题默认开放但保留显式黑名单 `/cmd_vel`，写操作/非 rosapi service/参数/未知 op 仍拒；真机与正式安全授权不变。
- 允许发布的派生显示消息仅在隔离 viz namespace/观察图，不写生产路径、/tf、/tf\_static、/clock、robot\_description、任务/速度/步态/安全/定位入口。模型与TF的生产权威仍为Robots/Localization等职责域。
- 若操作人员需要选择目标、初始化定位、提交/取消任务或启动测试，通过Console正式接口，使用原子身份、frame、map/version/surface\_id及权限校验。08可提供纯本地点击坐标或只读目标预览，不直接触发生产请求；Console所有任务操作及授权逻辑见09。

## 6. 布局与数据契约

不按每个算法复制一整套工具；维护共用语义视图目录，各客户端布局绑定实际端口/消息类型/插件，不兼容则明确缺失，不回退到另一套算法话题。默认视图可独立打开，导航面板并列显示来源与实际任务身份。

| View | 主要内容 | 固定帧/数据约束 |
| --- | --- | --- |
| Sensor | LiDAR原始云、IMU曲线、图像、采样时间、频率 | 传感器frame；CustomMsg需明确适配，不能直接宣称PointCloud2 |
| Mapping | 注册云、轨迹、地图快照、map版本、建图状态 | 实际LIO frame如camera\_init；展示体素快照不等于正式地图 |
| Localization | EST位姿、TF、协方差/质量、源戳、失效原因 | 实际map/odom链；GT仅评价视图显式独立显示 |
| Navigation 2D | Occupancy/Costmap、Route、局部路径、footprint | map及真实Costmap frame，按兼容端口 |
| Navigation 3D | 支撑面ID/转层、坡度/地形、障碍、FAR航点、局部轨迹、姿态 | map/version/surface\_id；Route与WaypointStream区分；Trajectory采样标记有损 |
| Mission/BT | 阶段、任务ID、revision/index/generation、终态、cancel ACK、恢复 | 状态及时间轴；BT树调试观察不提供修改执行权 |
| Safety/Robot | 健康、许可、lease/age、候选/授权命令、实际模式和停稳反馈 | 真实反馈与请求分列；不能以屏幕静止判断物理停稳 |
| Simulation | 世界、虚拟设备、RTF、故障事件/回执、显式GT | 场景/模型/载体版本及证据域，EST默认不显示GT |
| Locomotion Lab | qpos、接触、姿态、动作/关节/速度/力等实际可用记录 | 记录模型版本、策略/地形/seed/时间；显示不计算正式判决 |

ROS原生消息优先直接订阅；String(JSON)状态使用Raw/经验证只读字段解析与Plot；不能直接当PointCloud2/Path。需要转换时用 display adapter 生成MarkerArray、采样Path、显示点云、字段序列或图元，源字段/类型/frame/source\_stamp/接收时间/派生标志/版本/身份可追溯。若原消息缺必要字段标unknown，不生成虚假身份或给陈旧观测盖新时间假装有效。

### 6.1 时间、坐标、可视化模型

默认遵守总基线横切契约。生产TF只读；不能为RViz补world→map、改生产robot\_description、用假关节/位姿z补偿修复业务TF。需要在界面中用合成机器人模型、偏移或坐标对齐时，只在本地渲染坐标或隔离观察图执行，显著标明visual-only、模型版本、假定与来源，不能被生产链订阅。固定帧由ViewProfile按实际数据验证；缺链或超龄显示不可用，不无声置零或改frame。业务命令坐标不由显示系统解释替换。

区分源ROS时间、接收单调时钟、播放时间；停钟、回跳、未来戳、断线及缓存状态明确。取消/新代次/地图切换清空旧路径、目标/marker；latched静态资产按版本显示，动态数据显示有效性。GT和EST分面板/独立图层，来源常显，GT不能驱动生产或补偿定位。

### 6.2 资源及性能

静态面/点云缓存按资产digest更新，动态marker限频、队列有界、过载优先丢显示帧而非积压；记录降采样粒度、截断、实际频率/延迟/丢帧。点云/体素可按需显示和限频，避免因订阅激活lazy publisher或重复转换。远程多客户端尽量共用只读中继，设置连接与带宽预算；不占用实时控制资源。正式证据采集独立于界面，不因显示降采样丢失必须证据。资源预算数值由适用目标环境和测试测定，不在本稿编造阈值。观察前后测CPU/GPU/内存/网络/RTF/传感器频率、控制周期及正式指标，覆盖关闭、连接、重载布局、多个观察者及断连；不放宽原判据。

## 7. 回放与可复现诊断

Replay 是08对既有证据的只读消费，不重跑控制器或修改正式记录；正式采集及证据生命周期由06。支持 ROS bag、现有trace JSON/JSONL、地图/PCD/SupportMap、MuJoCo qpos及渲染资产；具体客户端支持格式验证后确定，不假设所有格式可以直接导入Foxglove。

ReplaySpec：run\_id、源证据路径/hash、schema、时间范围、录制时钟/回放倍率、frame/map/robot/模型/策略版本、客户端及布局版本、可选显示转换。rosbag ROS回放必须在独立master/网络/namespace隔离域，排除命令、目标、授权及实际设备输入等可能影响生产的topic；/clock及use\_sim\_time仅在回放图设置，不能污染生产。每次回放明确REPLAY标签，不连接真机、不发旧任务，不把记录中的GT当实时定位。暂停、seek、倍率只影响播放，回跳清缓存，原始数据只读。保留原时间与事件身份，不平滑/插值后冒充实测。

导出：截图/视频/GIF/只读诊断摘要附源run\_id、证据hash、配置/布局版本、时间范围、模型、显示损失及GT/EST标记；Website只发布经批准副本，图片不替代正式指标或原始证据。重现同一记录使用相同场景模型、相机/布局及时间范围；不以像素完全一致作为所有渲染平台的验收标准。

## 8. 系统接口及权限表

| 系统 | 交付给08 | 08输出/边界 |
| --- | --- | --- |
| Platform / Interfaces | 实际装配端口、类型、会话、配置digest与公共契约 | 连接诊断；无装配/任务控制 |
| Algorithms / Maps | 真实计算输出、地图视图及来源 | 可选显示派生；不回写算法输入 |
| Robots / Safety | 权威模型/状态、授权及健康事实 | 模型显示与状态诊断；无运动控制 |
| 06 Verification | RunRecord、证据索引、授权的评价视图 | 观察开销及诊断辅助数据；不写PASS/FAIL |
| 07 Gazebo | 现有场景观察接口、模型资产、显式GT | 客户端附着/断开；无服务器及事件控制 |
| 09 Console | 只读显示嵌入/连接描述、正式任务接口 | 可选只读panel或链接；任务提交属Console |
| 10 MuJoCo Lab | 可选viewer入口、版本化场景/模型/trace | 只读显示/渲染，不运行策略 |
| 11 Website | 已批准文档及成果展示需求 | 发布副本/素材；不暴露生产网络 |

## 9. 测试与验收方向

08组件自测随模块；跨系统正式测试由06 Catalog/Runner/Evaluator登记，复用原脚本及证据规范，不建第二套验收框架。以下为设计验收场景，具体门值按既有判据及目标环境审定。

| ID | 验收场景 | 正反控及证据 |
| --- | --- | --- |
| VIS-T01 | 独立启动、缺源与关闭 | 无master启动只提示；离线可打开；不启动roscore/gzserver/算法；关闭后业务存活 |
| VIS-T02 | 正确连接域 | 握手、运行身份、实际类型/数据/源时效及可达性；错误master/同名图/端口监听无数据应拒绝 |
| VIS-T03 | 真实客户端渲染 | RViz/Foxglove实际版本导入/导出，逐面板PointCloud2/Path/Marker/TF/Raw/Plot与类型；空面板、错frame、String误当轨迹负控 |
| VIS-T04 | TF、模型、身份 | 客户端实收/tf与/tf\_static，时间有效的链、双父/环路/旧数据、模型标记、任务取消/新代次清除；不新增生产TF |
| VIS-T05 | 只读权限 | 隔离测试域从客户端尝试goal/initialpose/速度/改参/service/action/Gazebo世界控制，网关/隔离拒绝；前后生产图/配置一致；不向真机发送负控命令 |
| VIS-T06 | 资源及退净 | headless对照、观察开销、传感器激活与正式指标；断连/关闭仅清理自有进程和桥；不杀其他作业 |
| VIS-T07 | 回放复现 | 同一bag/trace+版本配置可复查时间轴、TF、路径及状态；回跳清缓存、坏hash/缺版本提示；无跨域发布 |
| VIS-T08 | 客户端及部署兼容 | X/GL自检、软件渲染、远端/同域桥、错误协议/网络失败；不自动启动被观察系统 |
| VIS-T09 | 交付及证据边界 | 截图/视频/布局附可回取源证据、显示损失；不得替代独立判据；观察者有/无的正式结果按原门限独立验证 |

复用 foxglove\_ws\_check.py，扩展参数化实际部署、run\_id、topic/type、帧及时间。源代码当前WS TF检查仅将收到的父子边放入集合后建parent字典、未完整排除多父/环路/超龄；与01/05 TF审计结合但保留客户端实收验证。连接PASS、布局导入PASS、真实渲染PASS、回放PASS和观察开销是不同测试件，不能合并一个端口探针通过就销债。08组件测试范围和E0～E3证据域与06一致。

## 10. 技术债承接及现行决策

[技术债台账](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md#L143-L147) 债K（V81-10）要求可连接、可观察、可回放，量化观察开销且不影响判据；[台账后续记录](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md#L173) 已记录独立链Foxglove 64话题/3帧/TF7边PASS及rosbag回放Odometry 10.043Hz、TF60.120Hz；[债M余项](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md#L241) 仍包含客户端导入导出与rosbag回放负载。不能以早期缺口描述忽略后续证据，也不能以部分探针PASS宣称K/M全清。依赖债A/G（TF/实际产物）、K/M（观察/回放）、L/P（端口/接线）、O（资产治理）；后续状态以台账为准。

| ID | 现行设计规则 |
| --- | --- |
| VIS-01 | 08独立可选；headless业务不依赖08 |
| VIS-02 | 仅连接显示/回放，不自动起生产图、物理或运动实验 |
| VIS-03 | RViz/Foxglove/Gazebo Client/MuJoCo Viewer按用途共存，不强制统一渲染引擎 |
| VIS-04 | 公共安装契约与实际部署绑定，逻辑数据槽驱动布局 |
| VIS-05 | 只读由受控数据面与隔离验证，隐藏UI按钮不是权限证明 |
| VIS-06 | 生产TF/模型/时钟/任务控制权不归08，显示派生隔离且标注 |
| VIS-07 | Route/WaypointStream/Trajectory与EST/GT明确区分 |
| VIS-08 | 有界缓存及限频，观察开销可测，不修改正式判据 |
| VIS-09 | 回放独立运行域，源证据只读，记录身份/版本/时间 |
| VIS-10 | 正式测试统一归06，UI与诊断不作导航成功权威 |

本专项仅审查固定源码树及上述关键脚本/配置/文档，未逐一检查全部RViz插件、上游客户端实时版本、所有ROS launch、硬件/X/网络权限实况；未运行客户端、导入布局、回放、构建或真实设备。只读中继实现、Gazebo受限观察模式、客户端版本、实际资源预算、目录及wire仍须验证/冻结，不宣称已实现。不改GitHub或原判据，不授权真机。
