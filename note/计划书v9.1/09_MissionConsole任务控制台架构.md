# 09｜Mission Console 任务控制台架构

> 最新更新时间：2026-11-30 CST · 正式设计基线 `ROS1-SLAM-v9.1-20261130`。主理人已签发重构路线并认可 R0-01。原文的待签发、未同步及现场状态均按原审查时点解读。R0-02 待明确施工授权，R0-05 仍按原五项裁定。
>
> [Notion 原页](https://app.notion.com/p/42780c1f0220814283d8cfd7085a7783) · [逐页版本映射](版本映射.json) · [正式计划书](../../note/计划书v9.1/README.md)

**现行专项设计｜2026-11-29 统一基线（已整合，待主理人签发）**

现行跨域规则与实施前确认节点见 [13｜总体架构整合与冻结审查](13_总体架构整合与冻结审查.md)；总体及01～13为同一当前设计，正式签发及Git同步尚未完成。

上级：[ROS1-SLAM｜总体系统架构设计基线](总体系统架构设计基线.md)。以最新总体基线为唯一架构依据，继承01～08约束；审查固定源码 [main / 562ee3de](https://github.com/javencpdd/ros1-slam/commit/562ee3de3e24f01f98422482cacb2440bba87453)（完整递归树16,273项，未截断）。只保留现行设计，不保留废弃方案。本文不是实施或验收声明，不安排具体迁移，不授权真机、不放宽判据、多机器人协同暂缓。



## 1. 总体定位与架构边界

Mission Console 是统一人机交互和受控任务操作入口。允许选择设备、地图、组件组合、导航任务、测试方案，提交/取消请求、监控、查看报告；不持有导航执行状态机、算法计算、安全授权、进程所有权或正式测试判据。保留现有独立子项目，不重新建设平行网页或第二套任务/装配框架。

```txt
Operator / Observer / Test operator
                  ↓
Console UI: 工作区 / 任务草稿 / 测试选择 / 监控 / 报告
                  ⇅ 认证、受限、版本化请求与状态
Console Agent: 身份/权限 / request validation / adapters / audit
    ├→ Platform Assembly / Runtime : validate/start/stop session
    ├→ Mission/BT : submit/query/cancel mission
    ├→ Maps : asset query / controlled versioned import/edit
    ├→ Verification : plan / submit / cancel / report
    ├→ Safety : stop request / permitted manual-session request
    └← Read-only status/event/report snapshots
Visualization ← 只读观察数据及布局
Console UI ← 嵌入只读视图/打开客户端、纯本地目标草稿

Algorithms ⇄ ROS 高频生产数据 → Safety → Robot / Simulation
（不经过浏览器或 Console Agent）
```

Agent 是确定性服务及受控协议适配层，不默认引入AI Agent，不代替操作者、BT或Safety。主系统无Console可独立运行；Console断开后已接受自主任务由Mission按自身任务及安全策略处理，不因网页关闭自动取消或重新提交。人工遥控例外：独立有时效授权会话，失联由Safety独立停止。没有连接时仍可浏览已发布的方案/记录和编辑本地草稿，不宣称在线。

## 2. 当前源码事实、复用及缺口

| 证据 | 已有能力及缺口 | 目标方向 |
| --- | --- | --- |
| [外层README](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/README.md) 与 [内层README](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/README.md) | 外层称无ROS写入；内层列直接2D/3D目标、initialpose、遥控、急停。以源码行为为准 | 浏览器不接可写生产ROS；正式请求经Agent受控入口 |
| [agent.py 114–320](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/agent.py#L114-L320) | 白名单、world依赖、3D goal owner、PID/命令匹配、docker exec、固定master/devel；进程存在不等于业务就绪 | 保留白名单及审计思想，运行所有权交Runtime/Runner；按会话/资源锁/实载身份判断 |
| [agent.py 346–419](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/agent.py#L346-L419) | 依赖逆序INT/TERM/KILL；状态读取错误及删除pidfile后再查可能掩盖真实存活 | 正式停止先撤销许可、取消/停稳、再按所有权清理；退净独立验证，不把杀进程当停车 |
| [agent.py 468–758](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/agent.py#L468-L758) / [start\_agent.sh](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/start_agent.sh) | ThreadingHTTPServer，CORS \*，IP分类/local\_only；Python默认127.0.0.1但包装默认0.0.0.0；无完整认证；地图POST先于local\_only分支；同步长操作 | 统一认证授权中间层、同源/CORS限制、输入校验、异步操作记录、持久审计 |
| [stacks.json](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/stacks.json) | 12个白名单栈的已有说明；配置包含demo、SCAN、map save、bag以及scan\_real local\_only（实际清单按文件解析，不以文档数量作验收） | 复用已验证demo入口，归部署/试验配置；local\_only不等于真机授权。正式场景只消费统一Catalog |
| [console.js 148–205](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ui/assets/console/console.js#L148-L205) / [rosbridge.js](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ui/assets/console/rosbridge.js) | WebSocket连接后advertise，通用publish/callService，自动重连 | 观察桥仅订阅；命令走受认证语义API，重连先核验会话不重发 |
| [console.js 1320–1575](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ui/assets/console/console.js#L1320-L1575) | 2D直接/move\_base\_simple/goal和/initialpose；3D写/v8/bt/goal及/global/start；浏览器队列、超时、continueOnFail、2D按显示XY距离判到点；stopMission清本地状态且只在2D调用cancel2d | Mission持有完整任务/进度/终态；不以浏览器计时、绘图位姿或publish成功判任务成功，3D也要正式cancel/ACK |
| [mission\_events.js](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ui/assets/console/mission_events.js) / [test\_mission\_events.js](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/test_mission_events.js) | 对current\_seq/outcome\_seq去重和持久outcome解析，有单测；缺全局任务/会话关联 | 复用解析和测试思路，匹配原子任务身份、版本、事件游标，旧事件不推进执行 |
| [console.js 1940–2030](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ui/assets/console/console.js#L1940-L2030) | 浏览器按键/按住发送候选Twist、500ms本地deadman、急停本地estopLatched并持续零速；关闭断开不证明实际急停锁存 | 浏览器仅表达意图，独立服务器/设备侧watchdog、Safety许可与锁存反馈；不默认开放真机遥控 |
| [goal\_gate.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/lite3_bt/scripts/goal_gate.py) | 单调时间租约与callerid白名单，注释明确callerid可伪造、demo用途 | 保留租约/单写者，不以ROS callerid当身份认证 |
| [mission.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/mission.py) / [bt\_console.cpp](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/lite3_bt/src/bt_console.cpp) | 已有有序goals和goal\_wire，BT持有取消结果/执行代次、队列 | 复用平台能力，统一完整MissionSpec及受控协议，不另建Agent状态机 |
| [world\_registry.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ops/world_registry.py) / [world\_registry.json](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/world_registry.json) | world hash、地图/栈绑定、生成索引 | 场景权威归Simulation，地图权威归Maps；Console消费索引 |
| [agent.py 地图接口](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/agent.py#L583-L696) | edit直接改PGM，regrid执行脚本，refresh生成页面索引 | Maps受控资产服务生成新版本，原图只读；路径/版本/操作权限及事务校验 |
| [voxel\_stream.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/voxel_stream.py) 与 [console.html](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/subprojects/console/console/ui/console.html) | 体素流、内嵌3D、Foxglove切换、监控与交互混合 | 08复用显示及转换模块；09保留目标草稿、业务状态、面板入口 |
| [dev.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/dev/dev.py) / [runtime.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/ws/src/90_platform/v8_platform/framework/runtime.py) | 已有命令入口、装配计划及进程管理基础，但未证明完整远程任务/测试API | 复用真实能力，补公共服务适配，不新建第二套Runner |

本次静态审查不证明已发生权限绕过、误动作或事故；现有demo保护不能直接当真机安全认证。现有API、UI和路径配置是可复用实现基础，不是未来接口权威。

## 3. 目标目录与独立部署

```txt
subprojects/console/
├── README.md
├── ui/
│   ├── workspace/      # 目标环境、机器人、地图与运行会话
│   ├── mission/        # 草稿、提交、取消、结果
│   ├── test_catalog/   # 方案/版本/参数、预检、提交
│   ├── monitoring/     # 业务状态、连接、事件
│   ├── reports/        # 任务历史、测试证据索引
│   └── shared/        # UI组件、API client、可选08嵌入
├── agent/
│   ├── api/
│   ├── auth/          # 身份、操作权限、会话范围
│   ├── validation/
│   ├── operations/    # 请求关联、幂等、操作记录
│   └── audit/
├── adapters/
│   ├── platform/
│   ├── mission/
│   ├── verification/
│   ├── maps/
│   ├── safety/
│   └── visualization/
├── configs/           # 服务地址、权限策略、UI偏好、可用部署引用
├── tests/             # unit / contract / integration / security
├── scripts/           # 启停Agent及发布，不启动生产任务
└── docs/
```

逻辑目录不强制拆独立微服务；优先在既有Python Agent和Web UI基础模块化，保留已验证交互；框架选型（原生JS或适用组件化框架、HTTP服务库）待实现设计，不预设重写。Console不需要P1/P2源码import或本地catkin工作区，依赖独立公开契约/服务与必要客户端库。部署默认本机loopback，远程需明确授权网络与身份。Agent本身启动不要求Docker存在、ROS master运行或启动其他系统。复用独立Makefile/VERSION/release manifest，生成资产、日志、会话数据不入源码，路径由配置/安装资源发现而非硬编码。

## 4. 页面交互与运行工作区

| 页面 | 交互内容 | 权威来源 |
| --- | --- | --- |
| 工作区 | 当前target/domain、机器人、地图、部署及会话；只读/操作权限提示 | Platform/Maps/Robots |
| 任务 | 单目标/有序多目标草稿、2D/3D选择、姿态/支撑面、提交、取消、逐目标结果 | Mission/BT |
| 组件/运行 | 可用部署、算法组合兼容性、参数有效值、预检、启动/停止、运行状态 | Assembly/Runtime |
| 测试 | 七类正式测试计划、版本、场景、参数矩阵、环境、预检、运行/取消 | Verification Catalog/Runner |
| 监控 | 进程/连接、定位、规划、BT、安全授权、设备实际反馈、测试进度 | 各域状态 |
| 地图 | 资产列表/版本/视图、预览、受控导入/派生/编辑草稿 | Maps |
| 报告 | 任务结果、正式RunRecord、指标、原始证据链接、运行指纹、失败原因 | Mission / Verification |
| 可视化 | 只读嵌入、RViz/Foxglove等观察入口、回放 | 08 |

工作区绑定 deployment\_id/session\_id、target/domain、robot\_id、map\_id/version/view/digest、resolved\_config\_digest，显示实际运行身份、数据时效及授权状态。切换UI工作区只是选择观察/操作目标，不隐式切换生产部署、不取消既有任务、不修改地图；主动切换运行由Runtime受控执行。禁止同名运行图误关联、模拟/真机不清楚、自动回落到另一个master；真机工作区显著标识，当前无授权则只读。

算法组合从Manifest/Assembly API查询，按维度、地图、规划输出、设备及构建目标校验；不在UI写死所有组合。显示参数来源、允许的覆盖、影响及配置digest；高风险或运行中不可改的参数禁用并由服务端再校验。预检返回结构化原因，未通过不可提交；不以复选框人工确认代替版本/hash及坐标核验。

## 5. 任务交互与生命周期

### 5.1 MissionSpec 与原子提交

MissionSpec为公共契约的概念级请求，而非已实现ROS schema：request\_id（幂等）、target/session\_id、robot\_id、deployment/config digest、map/view/version/digest、按任务类型提供相应参数（导航任务为goal列表：目标ID、frame、xyz/yaw或姿态、3D surface\_id/明确消歧），任务类型及所需公共能力、允许的超时/恢复/失败策略、请求主体/时效。身份/权限由Agent从可信会话获得，不信任客户端自报。Mission拥有mission\_id与execution\_generation，服务端产生或校验；按参考类型关联path\_revision、waypoint\_index或stream sample sequence，非路径任务不要求伪造路径字段；不以浏览器时间、header.seq或本地数组下标作执行权威。

目标草稿可在2D地图/3D只读预览中编辑、排序、删除、导入；点击只是本地草稿，不直接触发ROS goal。校验frame、地图版本、目标边界、支撑面、机器人能力及部署兼容；同XY不同层必须显式选择高度/支撑面，不猜测。生产起点来自定位；初始化定位是独立受权操作（实际定位器校验时效、协方差、许可和当前任务状态）；离线规划/测试的人工start不覆盖真实定位。规划预览可选择经授权的无运动请求，不获得运动许可。

```txt
本地草稿 → 服务端预检 → 操作者确认 → SubmitMission(request_id)
     → Mission Accepted(mission_id) / Rejected(reason)
     → 执行/恢复/逐目标进度 → 权威终态与证据
取消：CancelMission(目标mission_id,scope,request_id)
     → 请求已接受 → cancel_pending → 后端ACK/许可撤销
     → cancelled 或失败/未确认 + 独立停稳状态
```

UI仅拥有草稿与显示状态。HTTP接受/WS发送成功不等于Mission接受，Accepted不等于获得运动授权，执行完成不等于正式测试PASS。多目标队列、每目标timeout/dwell/retry/continueOnFail由Mission掌握，策略受平台及Safety限制；浏览器不能因本地超时直接发下一目标。失败继续仅限允许的恢复条件、安全保护和新执行代次确认；取消与严重故障优先，不跳过必要停稳、转层及约束。保留原有冻结到达、碰撞、制动、支撑关联判据。

### 5.2 幂等、并发、断线与取消

- 同一主体/会话/request\_id+同一请求摘要返回同一操作/任务；相同ID不同请求拒绝。超时响应不代表未执行，先查询operation\_id/request\_id；不自动重发非幂等命令。
- 服务端原子仲裁并发提交、资源与运行会话、任务权限；默认一个机器人只有一个有效执行权；允许明确队列策略而非覆盖正在运行任务。旧会话/旧代次/乱序/过期消息拒绝。
- 事件含session/mission/generation/revision/sequence、源戳、原因及终态。页面重连先查权威快照再补事件，去重/检测缺口；不从localStorage复活任务/遥控。
- Cancel current/all按Mission定义，UI分别显示“请求发送/已接受”“后端取消确认”“运动抑制”“实际停稳”“无法确认”。取消请求失败或超时明确提示，允许按权限请求Safety保护；不能直接写本地成功或标记物理停止。
- 网页/Agent崩溃：自主任务按Mission和Safety独立运行，禁止自动授予新许可；重新打开可查看原任务。远程人工会话则因独立租约到期停止；断线显示UNKNOWN/STALE而非stopped。

与 [01｜多组件运行平台与 BT 编排架构](01_多组件运行平台与BT编排架构.md) 一致；现有goal\_mission字符串、PoseStamped、Action兼容通过平台适配，不把旧话题暴露为Console通用操作接口。

## 6. 权限、遥控与安全

### 6.1 认证与操作权限

权限由服务端按主体、角色、target/domain、机器人、会话、动作、有效期、审批及实际运行状态共同判定；IP/local\_only只是网络限制。默认拒绝；UI按钮只提供可用性提示，不是安全边界。

| 权限能力（可组合角色，不代表已建账号系统） | 允许 | 不允许 |
| --- | --- | --- |
| Observer | 查询允许的运行/状态/报告/只读视图 | 修改状态 |
| Demo Operator | 授权隔离demo部署与任务启停、目标草稿提交 | 正式或真实机器人授权、任意脚本 |
| Test Operator | 选择获准的计划版本及环境，提交/取消测试 | 编辑冻结判据、宣告PASS、真机自动授权 |
| Map Maintainer | 受控导入/派生/编辑生成新资产版本 | 原地改写冻结地图、无声切换运行图 |
| Deployment Operator | 合法部署预检/启动/停止、经授权配置覆盖 | 直接驱动设备、跳过Safety/真实审批 |
| Safety/现场授权人员 | 请求保护停止，按既有流程批准受限操作/复位 | 通过UI自行扩大能力、绕过硬件急停 |

权限矩阵是目标概念，具体身份系统、账号角色配置及审计保留期待实施；不强制引入企业级IAM。默认本机绑定127.0.0.1、同源UI/API；远程经认证、受控网络/TLS或适用隧道，禁止开放未授权生产ROS及可写rosbridge。限制CORS、Origin/CSRF、请求大小/频率、会话超时、输出转义、日志路径、资产读取及令牌作用域；不在URL、日志或客户端保存长期密钥。机器间适配使用最小权限；Agent无通用shell/任意docker exec/任意ROS service、参数和topic接口；若需要进程权限由Runtime受限服务/部署适配提供，不因主机docker CLI可用就给Web服务宿主控制权。

2026-12-18 主理人 OPN-06 补充裁定：Console 远程认证暂不实施，开放权限＋黑名单模式（未列默认开放）；`/api/tasks`、`/api/scenarios/dispatch`、`/api/capability` 写接口默认对远程开放；显式黑名单保留 `local_only` 栈、浏览器直写 ROS/遥操作禁用及跨源/Content-Type 校验。本补充条款覆盖实验阶段远程认证实施要求；真机默认只读与 Safety 边界不变。

真机模式默认只读。现有scan\_real local\_only和L2说明并非真实认证或运动许可。仅经原项目作业单/现场签核、具体设备及环境预检、实际Safety授权后才允许特定操作；本稿不授权现有真机入口、不启用远程真实遥控。正式试验同样受Runner权限及冻结判据约束。

### 6.2 人工遥控、停止与恢复

遥控是可选能力，默认禁止真实设备远程遥控。若未来获批，独立ManualSession由服务端申请，绑定操作者、robot/session、允许的运动方式、坐标系、序列、租约及有界心跳；按住/释放只表达意图，不直接从浏览器发布Twist。服务端验证新鲜意图、权限、死手开关，向Safety提交候选MotionRequest；禁止直接控制最终cmd\_vel。速度/加速度限制与模式切换由Safety决定；浏览器输入仅请求且不可扩大上限。导航与人工模式互斥或经明确撤权/停稳/新代次切换。

浏览器visibility、blur、release、断连只能尽力停止请求，非安全保护。Agent/Safety独立单调时钟监视租约，浏览器冻结/后台节流/网络断开/Agent死机均须由Safety及设备watchdog保护，重连不自动恢复遥控。禁止重复旧请求。具体频率、超时及速度门限沿用已冻结政策或按适用证据另审，不照搬demo 0.5s/1.0m/s。

停止请求与任务取消不同：Console可请求停止/保护及查询反馈，Safety持有锁存、许可撤销、停稳证据，物理急停及设备侧保护独立；远程Web按钮不冒充硬件急停。确认停止状态来自Safety/设备，不能依靠持续发送零速或页面变量。复位需符合原授权、故障消除、现场确认及新代次，不因网页解锁自动恢复旧任务。参见 [05｜安全与运行监督架构](05_安全与运行监督架构.md)。

## 7. Test Catalog 与运行管理

Console只作为 [06｜主系统测试方案与评价架构](06_主系统测试方案与评价架构.md) 的交互客户端，CLI/CI/Console使用同一Catalog、Plan、Scenario、Criteria、RunSpec、Runner、Evaluator、RunRecord。不得把stacks.json演化为独立正式测试计划库。

- 七类功能入口：mapping/localization/global\_planning/local\_planning/navigation/safety/integration；按目标、算法能力、场景、证据域、适用判据、可运行环境过滤。
- 选择test\_id+plan/scenario/criteria/evaluator版本、环境/载体/地图/机器人、seed及允许的参数矩阵。显示预计测试件集合、所需资源、权限和原判据；冻结参数不可由Web编辑。实验请求及正式运行在身份和证据域上明确区分。
- Preview/Preflight 返回RunSpec/ResolvedConfiguration摘要、真实依赖和失败原因；提交由Runner登记run\_id，锁定资源和版本。长作业返回operation\_id供查询，不能让HTTP连接承担运行生命周期。
- Runner控制仿真/装配、任务/事件、取证、停止清理；Console观察、按权限请求取消，不启动另套ROS图或故障注入器。运行状态统一为 queued/preflight/running/cleanup/completed，取消请求及中止原因单独记录；正式verdict PASS/FAIL/INVALID/NOT\_RUN与处置DEFERRED独立，缺结果不判绿。
- 批次报告按run\_id/预登记矩阵展示预期与实际分母、失败/无效/未运行、实际环境及指纹；不把重复选集相加，不覆盖历史尝试。查看独立Evaluator指标、原始证据和限制，支持按权限下载/打开08回放。
- demo快速入口引用已登记部署或开发计划，标签“非正式”；现有白名单栈可作为受限适配而非任意命令。跨目标资源锁归Runtime/Runner，关停仅本会话拥有资源，需先安全停止/退净再释放，不级联其他作业。

## 8. Console Agent 服务接口

版本化HTTP/JSON请求及只读事件通道（SSE/WebSocket或轮询按实现选择）；下表为概念API，不是当前已实现端点，也不规定ROS wire。权威业务状态从域服务读取，Agent仅保留操作记录、权限和查询缓存。采用结构化请求/应答，适配现有ROS Action/Service/Topic或CLI时必须证明语义和权限，不能通用透传。

| 逻辑接口 | 功能 | 权威服务 |
| --- | --- | --- |
| GET /api/v1/session | 主体、权限、target/domain、会话及接口版本 | Agent + Runtime |
| GET /api/v1/deployments, POST …/preflight | 组件组合及有效配置预检 | Assembly |
| POST /api/v1/sessions, POST …/stop | 创建/停止授权运行会话 | Runtime |
| GET /api/v1/maps, POST …/derive | 版本化地图查询/受控派生 | Maps |
| POST /api/v1/missions/preflight, POST /api/v1/missions | 校验及提交完整任务 | Mission |
| GET /api/v1/missions/\{id\}, POST …/cancel | 权威进度、结果、取消 | Mission |
| GET /api/v1/test-plans, POST /api/v1/test-runs/preflight | 计划目录及RunSpec预检 | Verification |
| POST /api/v1/test-runs, GET …/\{id\}, POST …/cancel | 提交、查询、取消测试 | Runner |
| GET /api/v1/reports/\{run\_id\} | 正式结果及证据引用 | Verification |
| POST /api/v1/stop-requests, GET …/\{id\} | 受控保护停止请求及实际状态 | Safety |
| GET /api/v1/operations/\{id\}, GET /api/v1/events | 请求结果、状态快照及事件 | Agent与各域 |
| GET /api/v1/visualization | 只读连接描述、布局及回放引用 | Visualization |

初始化定位、人工会话及复位接口只在获批能力启用，服务端按权限和时效检查，非通用ROS写入。服务端支持结构化错误（例如PERMISSION\_DENIED、SESSION\_MISMATCH、MAP\_VERSION\_MISMATCH、STALE\_REQUEST、BUSY、NOT\_READY、OUTCOME\_UNKNOWN等候选码），返回操作ID、源身份、状态及原因；与既有错误码映射而非另造业务错误权威。长操作202仅表示接受处理，完成状态由域服务查询，超时不重复提交。认证失败、参数越界、未知接口、非法状态和域不匹配应拒绝；写操作记录审计主体、时间、目标、request\_id、摘要、授权决策及实际结果，持久可回取；敏感数据最小化。重大操作审计失败应拒绝或安全降级，不静默吞异常。

## 9. 运行监控与可视化分工

运行监控按业务事实与显示分开：Console负责部署/任务/测试状态聚合、状态表、事件列表、告警、日志和报告链接；08负责实时3D/点云/地图图元、TF/轨迹绘制、布局、显示适配、回放及诊断渲染。两者通过只读连接描述/公共状态契约关联同一session/run。Console可以嵌入08共享视图，无须再开发一套Web三维引擎；关闭内嵌显示不会改变任务，不自动启停生产栈。RViz/Foxglove/Gazebo Client/MuJoCo Viewer独立使用。

| 功能 | 归属 |
| --- | --- |
| 任务草稿选点、排序、目标表及提交/取消 | Console |
| 3D/2D地图渲染、点云/体素、可视化相机、图元转换 | Visualization（可嵌入） |
| 地图资产、场景关联、版本、编辑后保存 | Maps / Simulation |
| 任务、控制许可、设备反馈与故障权威 | Mission / Safety / Robots |
| 运行进程、真实接线/就绪、配置指纹 | Runtime |
| 测试状态、独立判定及证据 | Verification |
| 录像/显示导出 | Visualization；正式原始取证归Verification |

08只读面板可回传本地选择坐标作为草稿，不触发生产写入。Console不能以页面渲染位姿、缓存或可视化marker作为到达/物理停止的依据；只读数据面与命令API分离，无生产master或任意写桥的浏览器访问。状态展示至少含来源、session/run、时间、健康、有效性、缺失/STALE/UNKNOWN标识；页面断线不得显示全绿或stopped。监控聚合与重载点云分频，有界队列，告警不等于Safety命令，资源开销同08验收。完整接口见 [08｜Visualization 独立可视化系统架构](08_Visualization独立可视化系统架构.md)。

## 10. 地图与场景交互

Maps拥有地图资产及派生视图，Simulation拥有world/model/场景资产，Verification拥有测试场景定义。Console只读查询资产列表、地图预览、world绑定及有效版本。world\_registry现有hash校验和映射可复用，但其事实源按07归场景域，页面只生成索引；不复制另一套正式地图或场景库。地图编辑只允许草稿/派生副本，提交Maps服务生成新map/version/digest及来源记录；冻结地图不可原地改写，活动任务保持快照，版本切换由受控部署/任务规则验证。上传、重栅格化、保存建图产物由对应资产工具完成，服务端检查路径、类型、尺寸、数值、权限、版本和并发，发布完成后更新索引。地图UI隐藏不等于删除正式资产。

## 11. 验证、技术债与冻结条件

Console自身单元/契约/安全测试就近维护；跨系统正式测试由06统一登记，以下为设计场景，不改原冻结门值。

| ID | 场景 | 必须核验 |
| --- | --- | --- |
| CON-T01 | 独立性 | 无ROS/Docker可启动Agent浏览可用离线记录；主系统无Console运行，关闭网页/Agent不改变自主任务 |
| CON-T02 | 身份与权限 | 未认证/越权/伪造身份/跨域/CSRF/CORS/过期令牌/任意命令拒绝；demo不获真机权 |
| CON-T03 | 任务提交 | 原子完整任务、地图/高度/支撑面、非法组合、重复请求、并发与旧代次负控 |
| CON-T04 | 任务生命周期 | 多目标由Mission推进、重连快照/乱序/迟到结果、超时不自动重发、任务取消ACK与物理停止分离 |
| CON-T05 | 安全与人工会话 | 在隔离仿真或替身域验证释放/失联/停钟/浏览器冻结/Agent死亡、独立许可与锁存；不向真机发负控命令 |
| CON-T06 | 部署管理 | 资源冲突、错误master/实际接线、进程存在非ready、停止前撤权、独立退净、不误伤其它作业 |
| CON-T07 | 测试方案 | CLI/CI/Console同计划同版本同digest，冻结条件不可编辑，run取消/失败/无效/少跑及分母正确 |
| CON-T08 | 资产操作 | 地图派生新版本、错误hash/路径/并发、原冻结地图不变，活动任务不静默换图 |
| CON-T09 | 状态与显示 | STALE/UNKNOWN、身份一致、只读嵌入/重载/断连，08关闭不影响任务 |
| CON-T10 | 审计与报告 | 请求幂等、主体/授权/结果可追溯；日志权限、原证据链接、缺报告不判绿 |

复用test\_agent\_contract.py、test\_mission\_events.js、test\_world\_registry.py、test\_voxel\_stream.py等已有测试，按新职责归域；现有单测不代表权限安全、物理停稳或正式测试通过。与[技术债台账](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md) A–Q承接：B/C任务身份与生命周期；F/G/L/P真实装配与依赖；H安全/换选；I/M统一测试与未收口验收；K观察/回放；O资产治理。台账为后续状态权威，不自动销债。

## 12. 现行设计决策

| ID | 设计规则 |
| --- | --- |
| CON-01 | Console统一网页人机任务入口，与CLI共享正式服务；不成为执行权威 |
| CON-02 | Agent是受控服务适配及审计，不做第二套Runtime、BT或Runner，不默认引入AI |
| CON-03 | 浏览器不直写生产ROS，观察数据面和命令API隔离 |
| CON-04 | 权限服务端校验，local\_only/按钮/ROS callerid均非认证；真机默认只读 |
| CON-05 | 任务整体原子提交，Mission拥有队列、恢复、超时、结果 |
| CON-06 | 自主任务与UI断线解耦；人工持续会话由Safety独立失效保护 |
| CON-07 | 取消、停止、实际停稳、正式测试结果分开显示；急停锁存不归页面 |
| CON-08 | 测试目录、版本、Runner与证据唯一归06 |
| CON-09 | 地图/场景权威归Maps/Simulation，Console不原地改冻结资产 |
| CON-10 | 08共享只读显示、09负责交互与业务监控，无重复渲染体系 |
| CON-11 | 复用现有独立Console，采用轻量模块化与公开契约，物理服务边界待验证 |
| CON-12 | 操作记录、运行身份、权限与审计可追溯，不把设计更新当作验收 |

本轮只读审查关键Python、JS、JSON、README、现有测试、平台接口及BT片段；未执行UI、HTTP安全测试、ROS、真机、构建或测试；未完整审计全部路由依赖及浏览器/部署安全、未证明现有取消/遥控链的物理结果。API名称、权限模型、具体认证实现、持久操作存储、UI框架及只读嵌入形式为设计建议，待冻结及实测。未修改GitHub、技术债或冻结验收条件，不授权真机。
