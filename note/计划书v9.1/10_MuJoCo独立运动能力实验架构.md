# 10｜MuJoCo 独立运动能力实验架构

> 最新更新时间：2026-11-30 CST · 正式设计基线 `ROS1-SLAM-v9.1-20261130`。主理人已签发重构路线并认可 R0-01。原文的待签发、未同步及现场状态均按原审查时点解读。R0-02 待明确施工授权，R0-05 仍按原五项裁定。
>
> [Notion 原页](https://app.notion.com/p/42780c1f0220817f8a83c522ded11bb0) · [逐页版本映射](版本映射.json) · [正式计划书](../../note/计划书v9.1/README.md)

**现行专项设计｜2026-11-29 统一基线（已整合，待主理人签发）**

现行跨域规则与实施前确认节点见 [13｜总体架构整合与冻结审查](13_总体架构整合与冻结审查.md)；总体及01～13为同一当前设计，正式签发及Git同步尚未完成。

上级：[ROS1-SLAM｜总体系统架构设计基线](总体系统架构设计基线.md)。以最新总体基线为唯一架构依据，承接01～09，固定源码审查基线：[main / 562ee3de](https://github.com/javencpdd/ros1-slam/commit/562ee3de3e24f01f98422482cacb2440bba87453)（完整树16,273项，未截断）。只维护现行设计，不保留废弃设计版本。本文是目标架构与实验设计，不代表模型、策略或真实能力已验收，不授权真机，不改冻结判据；CAP 在线按 2026-12-18 OPN-03 有限切片（仿真/测试任务，不接真机），暂不开展Isaac训练或多机器人协同。



## 1. 系统定位与职责

MuJoCo Locomotion Lab 是独立运动能力实验系统，研究指定机器人模型、控制策略与地形条件下的接触动力学、运动表现、稳定性及可重复通过概率。核心实验无ROS1、SLAM、BT、Gazebo及主系统源码依赖。Gazebo主要检验生产接口与导航集成；MuJoCo主要验证关节力矩、足地接触及本体运动。两者证据不互代，MuJoCo不替代真机。模型可由外部合法资产导入；不是RL训练平台，不要求在本项目重新训练策略。

```txt
Robot model + Policy manifest + Terrain + ExperimentSpec
                      ↓
              Experiment Runner
  Reference command → observation → policy → joint control
        ↑                        ↓           ↓
    controller                action    MuJoCo physics
        └── declared observation ←───────────┘
                                      │ read-only ground truth
                                      ▼
                         Independent Evaluator
                           raw traces + metrics
                                      ↓
                      Capability Evidence Bundle
                         (offline, simulated)
                                      ↓ reviewed import
                Navigation / Robots / Capability registry
                                      ↓ optional offline query
                 Terrain assessment → FAR / Support / Local / Gait
                                      ↓
                          Safety independent permit
```

轻量参考控制器只提供预定义路点/速度、跟踪及停止，不实现第二套全局导航、地图服务器或BT。策略/参考控制器允许实验特定观测；若使用MuJoCo world pose作闭环反馈，明确标注GT-aided，不声称是真实定位或纯本体策略效果。08可显示/回放；09可按正式接口选择授权实验；Lab自身实验及评价独立，06仅引用E2证据或组织可选跨系统集成方案。

## 2. 源码依据与现状

| 源码 | 已有能力/局限 | 目标设计 |
| --- | --- | --- |
| [dynamics/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/README.md) | 外部MJCF/mesh/ONNX路径，独立Python实验；区分台阶面起步与真实爬阶 | 统一资产注册、条件与证据索引 |
| [mj\_dreamwaq\_walk.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/mj_dreamwaq_walk.py) | 45当前观测+5帧历史=270输入、12动作、50Hz、PD、限矩；stand/walk/stairs、seed及GT heading hold | 复用策略适配，抽离观测/关节顺序/策略配置/地形生成，标注GT辅助 |
| [mj\_step\_baseline.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/mj_step_baseline.py) | 45维策略、不同默认姿态及PD参数、力矩/制动记录；XML hash不覆盖mesh | 独立策略manifest及完整资产hash，不与270维互换；统一采集 |
| [mj\_step\_obstacles.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/mj_step_obstacles.py) | clear/offset\_box/blocked\_box，编译后几何生成声明地图；四足在台面、碰撞/AABB/零命令负控；直接import平台 | 复用评价/地形；基础Lab不import生产规划器，原导航耦合用例移入可选集成 |
| [step\_criteria.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/step_criteria.py) / [stair\_pilot.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/stair_pilot.py) | 阶面/坡面、滑移判据及PD/force/mixed试验 | 保留各原判据及runner范围；扩展通用接触评价，不能用新判据覆盖原FAIL |
| [crawl\_gait.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/crawl_gait.py) / [support\_shift.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/support_shift.py) / [force\_crawl.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/force_crawl.py) | 几何爬行、支撑转移、实验力控制 | 独立策略类型与证据，不等同厂家步态 |
| [mj\_navigation\_stop.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/mj_navigation_stop.py) | 射线+全局/局部规划+策略力矩的in-process pilot，依赖主系统路径 | 可选跨系统集成适配，不成为Lab核心依赖 |
| [a5\_v8x1\_bridge.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/a5_v8x1_bridge.py) / [a5\_v8x1\_stop\_bridge45.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/a5_v8x1_stop_bridge45.py) / [a5\_kinematic\_stop\_bridge.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/lite3_gazebo_sim/dynamics/a5_kinematic_stop_bridge.py) | ROS桥、270/45策略或运动学载体、坐标/锁步、trace/replay，执行假设不同 | 集成桥显式区分运动学与接触动力学、恢复回放与新实验；不默认依赖ROS |
| [mujoco\_truth.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/simulation/ws/src/v8_simulation/scripts/mujoco_truth.py) | ROS真值探针，无命令输入，不证明四足接触 | 可选ROS测试适配，GT只用于评价 |
| [robot.v2](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/contracts/schema/robot.v2.json) / [enforcement.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/validator/enforcement.py) | 已有能力、制动、证据、查询拒绝接口；schema level仅declared/tested | 保留公共profile，实验条件统计独立bundle；修正授权审查缺口 |
| [offline\_capability\_cost.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/offline_capability_cost.py) / [route\_contract.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/route_contract.py) | CAP-04离线Support代价，CAP-05完整路线契约，不在线 | 复用离线评估，按最新Route/WaypointStream/Trajectory语义分型 |
| [能力资产盘点](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/%E6%9E%B6%E6%9E%84/%E6%9C%BA%E5%99%A8%E4%BA%BA%E8%83%BD%E5%8A%9B%E8%B5%84%E4%BA%A7%E7%9B%98%E7%82%B9_2026-11-27.md) | Lite3无项目真机tested报告、M20/M20 Pro未知、仓内未找到策略权重 | 只有现有适配/外部运行记录，不宣称ONNX权重已纳入仓库或授权复用 |

现有dynamics README记录R884/R885若干指定策略与楼梯/初始扰动试验，但不等于30次统计、四足接触验收或真机；台阶面障碍实验旧爬阶基线仍NOT\_PASSED，不把不同实验合并。当前树未见独立locomotion\_lab或ONNX/MJCF权重资产，外部实际文件和许可待核验。当前源码仅静态审查，不宣称本轮跑通策略。

## 3. 目标目录和独立运行

```txt
subprojects/locomotion_lab/
├── README.md
├── robots/              # 模型注册、关节/足/执行器映射
│   ├── lite3/
│   └── m20pro/          # 待资产及接口验收
├── assets/              # manifests / 外部MJCF、mesh、ONNX的合法索引
├── control/
│   ├── reference/       # 路点、速度、停止、模式请求
│   ├── policies/        # dreamwaq270、policy45、实验crawl等
│   └── actuators/       # PD、力矩限幅、控制周期
├── simulation/          # engine / reset / contact / sensor / recorder
├── terrains/            # flat / ramp / rough / step / stair / obstacle
├── experiments/         # catalog / specs / matrices / runner
├── evaluation/          # criteria / metrics / statistics
├── capability/          # evidence bundle schema / exporter / validator
├── adapters/            # 可选公共契约集成、ROS bridge（隔离依赖）
├── configs/
├── tests/
└── docs/
data/capabilities/       # 版本化能力数据和索引
data/evidence/           # 原始实验结果、可回取大资产或引用
```

逻辑目录，不规定Python包数量。核心使用Python、NumPy、MuJoCo及按需ONNX Runtime，锁定版本/依赖与CPU/执行provider/seed；无ROS机器可安装与运行，headless默认。可选渲染依赖与ROS桥依赖分别安装；生产导航和真机Catkin闭包不依赖Lab/MuJoCo/ONNX。外部模型、策略、mesh不得覆写，按许可证决定是否可分发；若不可提交则manifest记下载/获取依据、完整hash及本地定位。正式运行不依赖/tmp、旧ws/devel、固定容器或个人目录。Lab提供统一本地CLI（概念：list/validate/plan/run/evaluate/export），复用现有runner，非第二套导航验收CLI；06按公开命令和证据接口引用。Viewer通过08或Lab受控同进程入口；关闭显示不改变实验。

## 4. 机器人模型及策略

### 4.1 RobotModelManifest

每个机器人独立描述robot\_id、型号/硬件版本、model\_version、来源许可、完整MJCF include/mesh/texture及hash、编译参数、质量/惯量/质心、关节顺序/轴向/限位、驱动gear/扭矩及速度限值、foot geom及接触过滤、body/foot参考点、传感器及坐标约定。区分仿真模型参数、厂商标称和项目真机证据；不能直接把模拟质量或扭矩当实机。预检验证nq/nv/nu、关节/执行器/足端名字、一一映射、单位/符号、有限值、静态站立/接触和稳定初始状态；不只靠数组长度推断。资源hash需覆盖递归引用，不仅入口XML。

| 机器人 | 实验资产现状 | 接入规则 |
| --- | --- | --- |
| Lite3 | 现有脚本支持外部MJCF和45/270输入策略；外部资产及许可需核验 | 优先复用已知兼容模型/策略，建立独立manifest并验证真实输入输出 |
| M20 Pro | 仓内未证实独立模型、策略、关节及协议资产 | 保持unknown/unsupported；取得专属合法资产及模型校验后才能启动对应实验，不套Lite3配置 |

### 4.2 PolicyManifest 与控制链

| 策略/控制器 | 现有参数证据 | 约束 |
| --- | --- | --- |
| DreamWaQ270 | 45当前+5历史（newest first），12关节动作；默认pose\[0,-1,1.8\]×4，action\_scale\[.125,.25,.25\]×4，command\_scale\[2,2,.25\]，50Hz，Kp25/Kd.5，30Nm | 参数是特定适配默认，不是所有策略统一参数；实际ONNX输入/输出及历史初始化必须检查 |
| 45输入策略 | mj\_step\_baseline默认pose\[0,-.65,1.3\]×4，PD 30/1，30Nm；与DreamWaQ不同 | 单独manifest，核对观测坐标/归一化、控制频率及关节顺序 |
| 几何crawl / support shift / force | 现有试验性实现 | 单独标记控制算法、接触策略和范围；不等价厂家高踏步挡 |
| 后续M20策略 | 未核验 | 不可用默认或自动回退至Lite3 |

PolicyManifest记录policy\_id/version/hash、训练来源/合法使用、兼容model、input/output names/dtypes/shapes、观测顺序/坐标/归一化、history长度/顺序/初始化、动作映射/尺度、nominal pose、policy周期、PD增益、限矩/限速、随机性及运行provider。物理dt和策略周期分开、记录实际decimation/时间误差；所有非有限/维度错配明确失败，不猜测或静默回退。

参考控制器以固定路点或体坐标速度请求，输出vx/vy/yaw\_rate及明确策略模式，使用可声明观测（理想GT / 模拟传感器 / 估计器）。评估标准策略与GT heading hold辅助条件分别统计。运动执行必须策略→关节目标/力矩→物理步进；除初始化/明确回放或扰动协议外不得写base pose/qvel、瞬移或snap完成运动。历史trace恢复、运动学桥和接触动力学fresh rollout独立证据。步态实验可测试walk/crawl/high-step等真实存在的策略，不根据名字臆造厂家模式兼容。

## 5. 地形场景库

地形采用可参数化MJCF生成器，按编译后实际geom验证坡度/高差/边界/摩擦，场景版本与seed可回取，输出几何描述、入口/出口、支撑面ID、参考线及评价区域。Lab地形不是生产地图事实；若与导航集成，声明地图由同源几何生成，明示已知地图或感知来源，不用GT覆盖EST。

| 地形族 | 首批条件（实验建议） | 扩展因素与要求 |
| --- | --- | --- |
| Flat | 3–5m参考路段、起停/直行/转弯 | 速度/方向/横向偏差，平地制动 |
| Ramp | 10°、15°，上坡/下坡；横坡另测 | 坡长、朝向、入口/出口过渡，后续扩到更细角度而不把厂商极限当通过 |
| Step | 0.10/0.15m台阶，单阶上/下 | 可补0.06m基准；踏面深度、边缘、接近角、四足完成 |
| Stair | 多阶连续台阶，10/15cm级高起步候选 | 台阶深度/级数/平台/方向，记录每级接触和最后平台稳定 |
| Rough | 低/中/高可复现高度扰动等级 | RMS高度、相关长度、峰谷、分辨率/seed；等级具体数值经几何预检后冻结 |
| Obstacle | clear/offset/blocked及狭窄通道 | 区分在阶面起步绕障和跨阶；机器人包络/碰撞全过程 |
| Stop / gait transition | 平地/坡面停止、允许模式切换 | 指令取消/延迟、滑移、稳定时间；模拟故障与实际保护分开 |

几何、摩擦、接触参数按MuJoCo实际生效模型记录（接触组合参数并非只看geom标签）；路段长度区分完整任务路径、水平投影及地表路径，台阶不是所有场景硬套3–5m。起点在台阶前与已在台面必须独立scenario\_id；碰撞边界及支撑脚转移由独立评价取证。

## 6. 实验方案与参数矩阵

### 6.1 实验分层

- A 基础标定：模型/策略兼容、静止站立、平地起停/方向、控制及力矩检查。只用少量seed发现问题，不计正式概率。
- B 单因素筛选：每种地形、方向、速度；固定参考模型/策略、摩擦和负载，定位能力边界。先小批试运行确认场景，筛选与正式样本分开。
- C 固定确认矩阵：预登记组合、随机种子、停止及成功条件，每组合建议30次有效独立rollout（不是30个物理帧），明确目标样本与失败、无效、未跑分母；完整记录所有尝试。
- D 鲁棒性扩展：在边界和常用条件加摩擦、负载、起始扰动、方向、控制延迟、策略切换；不必一次全因子爆炸，分层/成对及关键交互有覆盖；新环境单独统计。
- E 可选集成：用独立接口连接真实Support/FAR/Local/BT或ROS桥，验证参考路径、命令、停止、版本/身份；06拥有正式导航判据。Lab无主系统也能执行A–D。

### 6.2 因素、候选水平与冻结

| 因素 | 初始水平建议 | 说明 |
| --- | --- | --- |
| robot/model | Lite3经核验版本 | M20待接入，不混合 |
| policy/mode | 45/270或实际可用策略，分别跑 | GT辅助、控制器参数、模式独立版本 |
| terrain | flat/ramp/step/stair/rough等 | 每种几何及方向固定ID |
| command speed | 0.15/0.30/0.45m/s候选 | 先做基础预检；只实验输入，不是实机限速或宣称均适用 |
| heading | 正向、反向、横向/斜向按地形适用 | 不把上坡与下坡/横坡合并 |
| friction | 标称/低/高，具体参数预检后确定 | 实际接触参数与地面材质来源；不凭空指定真实材质 |
| payload | 0及经核验的额外负载水平 | kg、质心与惯量记录；不预设M20负载 |
| initial perturbation | seed 0–29候选，每次独立reset；复用dx±.05m、dy±.10m、dyaw±5°、dz±.005m的已有扰动 | 扰动必须满足初始安全几何，种子映射可重现 |
| duration | 按路长/命令速度/地形设计固定超时及结束观察窗 | 不用无限重试或因结果差改超时 |
| engine | MuJoCo/ONNX Runtime版本、dt、solver、provider | 同cell固定，变更版本重新评估 |

例：坡道10°上坡 + 指定Lite3模型 + DreamWaQ270 + 0.30m/s + 指定摩擦/负载 + 固定参考控制器及判据，定义为一个cell；30个seed组成确认批次。15°、下坡、不同策略各自独立cell。每次独立reset包含历史、控制器状态、随机状态；随机因素和配对比较规则预登记。记录参数实际生效值；实验资产/配置/判据hash不可在批次中暗改。

ExperimentSpec包含实验/场景/robot/model/policy/control/criteria版本，地形参数、参考路段、坐标、速度/模式、负载/摩擦、seed、观测来源、dt及控制周期、停止规则、目标样本数和证据范围。Runner生成run\_id、cell\_id、attempt\_id；断点恢复按冻结清单只补未完成件，不抹除失败。硬件不可用、资产缺失时NOT\_RUN；无效数据按预定原因INVALID，不能把摔倒、卡滞、碰撞、失败接触划为INVALID。目标有效样本不足明确报告及缺口，补跑按预登记规则，禁止择优。

## 7. 独立能力评价

评价器读取原始物理trace，不使用策略自身“到达”作为唯一标准。记录qpos/qvel、body/foot pose、关节力矩/速度、动作/命令、足地接触、滑移、时间、碰撞、场景与几何、控制器和事件；明确GT用于评价或用于特定控制器。检测缺失/非有限、时间乱序、异常状态/重置、非法跳跃、指令生效、场景资产hash。评价器不可修改控制器或物理状态。

| 指标 | 定义与证据 |
| --- | --- |
| 通行成功 | 规定入口→目标出口、真实非零运动与进度、全部要求接触/支撑转移、无禁碰/摔倒、时限内并稳定结束，逐项记录 |
| 台阶/楼梯完成 | 前/后足均达到目标支撑面，机身及足端满足几何、无拖碰、末端稳定；crossed\_once / stable\_finish / four-foot contact各有独立字段 |
| 运动效率 | 实际用时、路径长度、沿参考进度、实际速度、跟踪横向/航向误差；区分水平/表面距离 |
| 稳定性 | roll/pitch峰值和分布、基座相对支撑高度、跌倒/滑移次数、接触与支撑转移、末端稳定时窗 |
| 滑移/碰撞 | 接触脚切向速度/位移、禁止机身及障碍接触、逐步真实包络检查；正常足地接触不是碰撞失败 |
| 执行器 | 力矩/关节速度峰值、饱和比例、机械功（绝对功率积分及正功定义分开），可按质量/距离归一；无电机效率模型不称电池能耗 |
| 制动 | 指令触发至响应延迟、停稳时间、最大过程位移/速度、反向/回弹、滑移与停稳；不只看最终位置 |
| 步态切换 | 真实策略/控制模式、切换条件、请求→实际生效、稳定时间、跌倒/滑移；不推断厂商SDK反馈 |
| 失败原因 | FALL / COLLISION / STALL / TIMEOUT / FOOT\_TRANSFER\_INCOMPLETE / UNSTABLE / LIMIT\_EXCEEDED等候选，按冻结criteria细化 |

初始实验门值由Lab专项criteria版本预登记，不替换M2/A5/#151既有判据；跨系统正式判据归06。保持现有正负控；比如阶面blocked要求原规划器no-route、全程零指令与最大漂移原门值，不以终点返回起点假通过。通过统计不等于安全认证。

### 7.1 成功概率与不确定性

同一cell有效成功S、有效失败F，n=S+F，原始成功率S/n；无样本时unknown（null）。基于Beta(1,1)先验的后验Beta(S+1,F+1)，后验均值(S+1)/(n+2)，建议报告95%可信区间及下分位，明确先验、区间算法、目标样本及实际n。30次只是首批实验样本，不是证明绝对通过或足够安全的统计门限；0失败也不能称100%可靠。不同条件不简单合并；配对seed用于比较但不当作额外独立样本。参数挑选/边界筛选与确认集分离，不能以选最优后验当泛化结果。

时间、速度、能耗等报告样本分布、均值/中位数/分位、失败及超时截尾；成功条件下均值明确条件，不丢失败样本美化。成功概率对应特定参考路段和暴露条件，不能当单米独立概率或任意路线概率。路线风险、时间/代价仅在可适用模型和证据下估计，相关段不默认独立、无证据保持null。置信门限/最小样本及可接受风险由后续评审确定，不编造真机能力门值。

## 8. 能力数据包与公共契约

分三层而非新造平行能力系统：Lab拥有原始实验及统计；Robots/Capability拥有导入、版本、适用性查询与审批状态；Safety拥有已验证运行限制和最终许可。公共契约由Interfaces维护。现有robot.v2只允许level=declared/tested（不是simulated），且capability必需坡度/台阶/净空，brake有必填项、additionalProperties=false。不能直接给robot.v2添加未经审定字段、用0假填unknown、把MuJoCo标成真机tested。实验bundle作为独立可选证据资产，保留robot.v2/CAP映射，不替代profile。

CapabilityEvidenceBundle概念字段（schema候选，非当前已实现）：

```json
{
  "schema": "locomotion_evidence/v1",
  "bundle_id": "example_only",
  "evidence_domain": "E2",
  "source": "mujoco_simulated",
  "hardware": false,
  "robot_id": "lite3",
  "model_version": "required",
  "policy_version": "required",
  "control_version": "required",
  "criteria_version": "required",
  "composition_use": "prohibited",
  "scope": {
    "terrain": "ramp",
    "direction": "uphill",
    "slope_deg": 10,
    "command_speed_mps": 0.30,
    "reference_length_m": 4,
    "contact_profile": "required",
    "payload_profile": "required",
    "observation_source": "required"
  },
  "statistics": {
    "planned_trials": 30,
    "valid_success": null,
    "valid_failure": null,
    "invalid": null,
    "not_run": null,
    "success_rate": null,
    "posterior": null,
    "duration_s": null,
    "actual_speed_mps": null,
    "braking": null
  },
  "evidence": {
    "run_ids": [],
    "manifest_digest": null,
    "report_uri": null
  }
}
```

仅字段示意，不是已生成可导入能力；required占位及空证据必须拒绝作为有效交付。真实包按cell包含完整模型/策略/环境/seed/判据/输入输出hash、每次结果及原始记录引用、统计定义、适用范围、失败分布、版本与限制。大文件可存可回取地址，清单可验hash。数据不可变，生成新版本/废止标记，不覆盖原证据。Lab不写生产robot.v2、安全配置或地图。离线导入必须核验schema、来源、资产hash、样本/报告完整性、数据域及重复run；仿真证据只可研究/离线评估，未知与未经验证不进入授权。真机tested需项目独立实测报告、适用边界和明确审批；如未来扩展robot.v2证据域由Interfaces另审，不借旧枚举绕过。

### 8.1 CAP-03/04/05复用及缺口

[enforcement.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/validator/enforcement.py#L39-L131) 当前 \_usable 仅明确拒绝declared+prohibited；[validate.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/contracts/validate.py#L280-L305) 强制declared禁止及tested证据/样本，但tested+prohibited是否一律拒用、报告域是否真实、单位/工况是否匹配不能靠字符串保证。另query对latency未按safety上限收紧；制动延迟是保守上界（越大越保守），可保证减速度是保守下界（越小越保守）。应在在线接入前用正反控审查权限、有限数值、方向/单位、适用工况及延迟合并，不在本专项直接改代码或冻结阈值。保留原CAP查询及schema，生产usable要求tested+allowed并具备域、版本及适用证据；仿真离线查询单独显式选择研究域，结果不进入生产许可。

CAP-04 [offline\_capability\_cost.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/offline_capability_cost.py) 现为坡度/台阶硬过滤、原Support A\*及距离/时间/期望风险分解（风险未知null，已有水平距离×(1-success\_rate)是离线代理量，不是实测风险距离或碰撞概率）；新条件数据先做离线对比与校准，不改在线核心。CAP-05 [route\_contract.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/route_contract.py) 明确完整路线≥2点、Support surface\_id、transition及地图/能力版本；目前未在线。沿总基线02的Route/WaypointStream/Trajectory区分：FAR滚动航点绝不伪造完整Route，既有CAP05完整路线验收出口需另行审定语义适配及对应证据，不能自行降低或宣布通过。

## 9. 如何服务 FAR、Support、局部规划与步态

统一按机器人、能力版本、模式、地形特征、方向、速度、摩擦/负载、证据域查询，公共地形计算提供测得或估计的坡度、台阶、粗糙度、净空、支撑面和不确定性。地图记录环境几何，不把robot-specific passable写成全局事实。公共通行评估（Algorithms/common/traversability）是Navigation目标能力，组合几何与条件能力，区分能力证据适用性（applicable / unsupported / unknown）和通行评价（可行/不可行/未知），返回理由、约束/代价、适用条件、限值/统计及证据引用；按真实消费者采用纯库、离线派生视图或按需服务，不启动MuJoCo、不做运动授权。运行配置绑定map/view/version/digest、robot/profile/capability version、任务身份及安全策略。下表为经批准的消费方向；OPN-03 2026-12-18 已裁定有限在线切片（仿真/测试任务，不接真机，超时/旧数据/丢包 hold）。

| 消费者 | 数据用途 | 边界 |
| --- | --- | --- |
| FAR | terrain/visibility graph候选段的坡度/跨阶/未知工况、可选建议速度及风险，辅助候选过滤与比较 | [far\_node.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/far_node.py#L693-L726) 为滚动两点路径及gait前视；须建立实际地形/支撑关联，不能直接全局改FREE\_Z或把两点变完整Route |
| Support | 显式support transition的方向/级高/坡角，硬过滤不适用边，离线比较通过概率、时间及风险代理 | [support\_planner.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/support_planner.py) 保留支撑面、净空、包络及A\*；不因高成功率而生成不存在的边或放宽净空 |
| Local Native / TEB等 | 适用速度/坡阶/制动包络、轨迹可行性及停止距离约束；2D只消费适用字段 | [local\_native.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/local_planner/local_native.py#L278-L378) 已有局部约束及可选profile读取；不等于CAP统计接入。局部碰撞、实时地形和安全约束始终优先 |
| Gait / Robot Adapter | 条件适配的策略/步态候选、进入/退出条件、建议速度及切换settle证据 | [gait\_switch.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/local_planner/gait_switch.py) 等待实际模式新鲜反馈；仿真策略名不是厂商模式，不自动切真实步态 |
| Safety | 审核后的保守限制证据引用 | 不接受Lab直接发permit，未知/过期/超域拒绝所需能力，限制只收紧 |
| Assembly / Mission | Assembly核版本及能力兼容性；Mission消费公共拒绝/恢复理由 | 不计算统计、不开MuJoCo、不写速度、不识别算法私有码 |

例：10°坡道的实验数据仅对已登记模型、策略、方向、速度、摩擦、负载及路段有效。Support可离线对照坡道与台阶路线；FAR可离线对滚动段做地形匹配；局部规划可比较保守速度/制动约束；步态系统可研究候选模式，但不生成运动许可。工况未知时保持unknown，不按较易地形外推；插值/外推须独立验证，首版采用明确条件匹配及拒绝。

接入顺序：独立Lab数据→离线资产校验/查询→冻结回放对比→集成仿真（单独域、无GT补偿）→真实证据/授权审查后才可能在线。硬约束先于成本；当前在线防火墙保持，[test\_capability\_online\_firewall.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/80_algorithm/v8_algorithm/planner/tests/test_capability_online_firewall.py) 不删除、不绕过。CAP05现有门禁及M2/A3/Stage A/Task/Action/Topic/路线语义等必须在原技术债流程闭合或由授权裁决，不能以10专项替代。

## 10. 数据、证据与系统接口

RunRecord记录run\_id/cell/attempt、源码SHA/dirty、安装版本/运行环境、model/policy/场景/criteria/seed及完整资产digest、物理dt/控制实际周期、初始状态、参考命令/观测来源、接触/轨迹/关节/扭矩等原始trace、停止事件、日志、指标、判决、输出hash与持久路径。原始与派生分离，保留失败/未运行/无效、资源占用、重跑原因；报告与统计可从原始记录重算。回放只读，不修改原trace；新rollout必须分配新run\_id。

- 04 Robots：接收离线证据包，审核能力数据，不依赖MuJoCo运行；静态profile、条件能力、运行授权分离。[04｜机器人适配与传感器接口架构](04_机器人适配与传感器接口架构.md)。
- 06 Verification：Lab拥有自身运动实验和E2评价；正式导航方案由06引用E2证据或组织集成测试，沿用RunRecord语义，不创建重复正式验收。[06｜主系统测试方案与评价架构](06_主系统测试方案与评价架构.md)。
- 07 Gazebo：不共享物理进程；同一场景可有已对齐几何版本，不混淆刚体载体与真实足地接触。
- 08 Visualization：使用记录、已注册模型/只读viewer接口；渲染不执行策略，不用GIF判PASS。[08｜Visualization 独立可视化系统架构](08_Visualization独立可视化系统架构.md)。
- 09 Console：可选提交经授权的Lab实验及查询结果，Lab CLI独立可用；无真机授权/实时控制。
- 11 Website：发布经过审查的实验摘要、能力适用范围及视频/图表；不公开许可受限资产或冒充真机验收。

## 11. 验证及冻结条件

| ID | 核验范围 | 证据 |
| --- | --- | --- |
| LAB-T01 | 独立运行 | 无ROS/Gazebo/主系统源码的安装、模型预检和headless实际rollout；导航无MuJoCo运行 |
| LAB-T02 | 模型资产 | 递归hash、joint/foot/actuator/单位、模型和策略错配、缺失资产与许可证拒绝 |
| LAB-T03 | 策略控制 | 45/270维、历史顺序/初始状态、关节映射、dt/decimation、有限及限矩、无base teleport负控 |
| LAB-T04 | 地形与接触 | 实际编译几何、上/下坡、跨阶四足与台面起步区分、禁止碰撞、滑移、稳定完成 |
| LAB-T05 | 实验矩阵 | 固定cell/seed/配置、全部预登记尝试、独立reset、失败/无效/未跑与分母、可重现 |
| LAB-T06 | 评价和统计 | 反控摔倒/后足未上/超时/NaN/碰撞/回弹、统计重算、unknown非零风险、样本不足 |
| LAB-T07 | 能力交付 | schema/hash/version/工况/证据域，拒绝伪造tested、tested+prohibited及资产错配，真实授权隔离 |
| LAB-T08 | 离线消费者 | Support/FAR语义差异、地形/地图版本、局部制动/净空和步态候选；不接在线、不放宽原限 |
| LAB-T09 | 可选集成 | ROS桥与核心隔离，GT评价/控制来源标注、真实接触vs运动学、任务/取消/停稳 |
| LAB-T10 | 资源及回放 | 原始trace、可回取证据、固定配置复现、viewer关闭无影响、不用动画作正式判据 |

现有纯负控不能代替MuJoCo实际目标环境rollout。能力统计必须有独立物理记录、样本及适用条件；没有模型/权重或实际运行证据不宣称可用。待审具体矩阵值、最小样本/置信阈值、模型与策略许可、schema扩展、真实模式对应及制动合并语义。

## 12. 技术债与当前设计决策

[CAP05设计](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/%E6%9E%B6%E6%9E%84/%E7%BB%9F%E4%B8%80%E6%9C%BA%E5%99%A8%E4%BA%BA%E8%83%BD%E5%8A%9B%E6%A8%A1%E5%9E%8B_CAP05%E5%9C%A8%E7%BA%BF%E6%8E%A5%E5%85%A5%E8%AE%BE%E8%AE%A1_2026-11-28.md) / [技术债台账](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md#L157-L177)：CAP-01～05数据/查询/离线/route设计已落件，在线未接，债E OPEN，Stage C FAIL+DEFERRED\_TO\_G8，M2四例未完成；A–Q后续状态以台账为准。保留B/C任务身份、D路线语义、E能力、G实载指纹、H安全、I测试、J跨机器人、M未收口、N坡道来源。formal support\_tol\_m=1e-6不动；support\_assoc\_tol\_m=.01仅原三张M2 scoped图，.08未批准；不修改碰撞/净空/制动/到达及GT隔离判据，不启动真机。实验新门值与原正式验收不互替。

| ID | 现行设计规则 |
| --- | --- |
| LAB-01 | 独立Python/MuJoCo Lab，无ROS/SLAM/BT/Gazebo核心依赖，桥可选 |
| LAB-02 | 机器人模型/策略资产完整版本、来源与许可，未知M20不套用Lite3 |
| LAB-03 | 45/270策略与控制参数独立manifest，真实接触动力学不冒充运动学 |
| LAB-04 | 参考轻量跟踪，明确GT辅助/纯观测及评价来源 |
| LAB-05 | 参数地形、方向/模式/速度/负载/摩擦独立工况 |
| LAB-06 | 预登记参数矩阵及seed，首批确认30次候选，记录全部尝试 |
| LAB-07 | 独立Evaluator与统计不确定性，区分台面起步与四足跨阶 |
| LAB-08 | 版本化E2证据包，仿真数据不伪装真机tested或直接写生产profile |
| LAB-09 | 统一CAP离线消费；FAR滚动航点、Support完整路线、局部轨迹及步态权限分离 |
| LAB-10 | Safety唯一运行许可，保持CAP在线防火墙及冻结判据 |
| LAB-11 | 独立证据与可选主系统集成，06正式导航判定，08只读渲染 |
| LAB-12 | 保持可审计、可复现、可选导入，设计不销债 |

本次仅静态审查关键源码、契约及台账，未取得外部MJCF/ONNX权重、未运行MuJoCo、未验证真机模型、未跑30次矩阵，未改GitHub或验收。参数水平、schema、目录及统计区间是设计候选，待冻结/验证；不声称已有实验结果或上线许可。
