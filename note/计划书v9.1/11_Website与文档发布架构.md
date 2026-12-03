# 11｜Website 与文档发布架构

> 最新更新时间：2026-11-30 CST · 正式设计基线 `ROS1-SLAM-v9.1-20261130`。主理人已签发重构路线并认可 R0-01。原文的待签发、未同步及现场状态均按原审查时点解读。R0-02 待明确施工授权，R0-05 仍按原五项裁定。
>
> [Notion 原页](https://app.notion.com/p/42780c1f022081fe9fe9d99603ee962f) · [逐页版本映射](版本映射.json) · [正式计划书](../../note/计划书v9.1/README.md)

**现行专项设计｜2026-11-29 统一基线（已整合，待主理人签发）**

现行跨域规则与实施前确认节点见 [13｜总体架构整合与冻结审查](13_总体架构整合与冻结审查.md)；总体及01～13为同一当前设计，正式签发及Git同步尚未完成。

上级：[ROS1-SLAM｜总体系统架构设计基线](总体系统架构设计基线.md)。以该最新总体基线为唯一架构依据，承接01～10。固定源码审查基线：[main / 562ee3de](https://github.com/javencpdd/ros1-slam/commit/562ee3de3e24f01f98422482cacb2440bba87453)（完整树16,273项，未截断）。只维护最新现行设计，不在Notion及现行文档入口累积废弃设计；真实实验、失败、裁决、冻结依据与证据记录依法/按项目纪律保留，可由Git提交或证据索引追溯。本文为目标设计，不声称站点已重构、部署、公开或正式测试已通过，不授权真机。



## 1. 定位、独立性与范围

Website 是六大系统之一，负责项目介绍、现行技术文档、算法介绍、使用说明、里程碑及经批准的实验成果/报告静态发布。不是Console、Visualization、Verification、运行平台或证据仓。Website可完全离线构建/浏览已打包产物，运行不依赖ROS、Gazebo、MuJoCo、ONNX、Catkin、Console Agent、机器人或生产网络。页面不存在操作机器人、启动测试、写入ROS、直接读生产运行图、查询现场agent的功能；控制台链接仅为经批准的文档/导航链接，不探测运行状态、不向控制域发请求。站点停止不影响任何业务运行。

```txt
Notion：唯一现行设计（冻结前）/ 评审与裁决
     │  经确认的单向同步，版本、内容hash、确认记录
     ▼
GitHub：
   docs/ —— 冻结技术设计、接口与使用指南
   navigation/、subprojects/、configs/ —— 实际实现及配置事实
   note/、data/、证据索引 —— 过程、运行结果、技术债与验收
     │
     ├─ 组件Manifest/公开契约 + docs（说明与实际接线）
     ├─ 06 RunRecord + Evaluator报告（正式结果）
     └─ 08渲染媒体 / 10 E2实验能力证据（明确范围）
     ▼
发布清单 → 离线提取/脱敏/生成 → 校验与审批 → 不可变静态产物
     ▼
Website：项目/架构/算法/文档/实验/报告/进度
```

不建立第二套业务数据库、Notion实时同步后台或站点运行服务。官网仅消费发布白名单；CI生成报告不启动机器人/仿真、不改测试结果。用户访问官网不要求连接Notion或GitHub API（外部参考链接可能需要访问权限）。

## 2. 源码依据及现有缺口

| 源码证据 | 现状/缺口 | 目标设计 |
| --- | --- | --- |
| [web/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/web/README.md) | 已分离任务台、静态站点、生成数据忽略；多个时点更新叙述；说明note不对外服务 | 保留独立静态发布；现行说明与内部证据分开 |
| [web/index.html](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/web/index.html) | 2052行单页、hash路由、本地图片；硬编码架构、版本/数字（4/4、A2 PASS\*等）；部分仍是旧拓扑；末段主动访问host:8780/api/whoami | 保留可用页面视觉及深链，模块/数据驱动；取消运行接口探测，旧成果按真实scope展示，不当最新全系统状态 |
| [web/serve.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/web/serve.py) | 仓库根为HTTP根，web/docker/tooling前缀及部分md放行，路径授权未基于最终规范化文件与精确清单；SimpleHTTPRequestHandler可能列目录；docs/不在允许列表 | 只服务独立审查产物，构建时逐文件白名单及路径/符号链接检查；禁目录索引，404未列文件；无需暴露源码树。不宣称已实测越权 |
| [web/publish.sh](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/web/publish.sh) | 默认ROS仿真镜像、整个仓库只读挂载；默认端口80，直接删同名容器；未生成固定发布快照 | 独立轻量静态环境、仅挂载版本化产物、归属检查/原子部署/回滚；网络暴露需授权 |
| [collect\_3d\_runs.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/collect_3d_runs.py#L379-L472) | 按指定历史批次收集、分类计数、固定CURRENT\_3D、短HEAD、generated\_at；部分结果由collector判断、缺文件/解析错误返回None；重复uid加序号；证据链接可能指向不允许服务的note | 迁接统一证据索引及权威Evaluator结论，预期集合/唯一run/attempt标识/完整hash/缺失原因/发布版证据链接；不把采集器推算作为新验收 |
| [collect\_3d\_runs.py:43–79](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/collect_3d_runs.py#L43-L79) | 存在性过滤及数字格式化，缺项不显式说明来源 | 报告构建拒绝非有限值、显式缺失原因、保持全分母；未授权证据不公开 |
| [compile\_notes.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/compile_notes.py#L415-L523) | 确定性索引、只读--check、链接及人写文件保护；当前plan/固定计数维护 | 复用生成/核验思想，派生索引以实际源和冻结清单为准；不手改生成物、不覆盖事实 |
| [lint\_notes.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/ops/lint_notes.py) / [dev.py](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/scripts/dev/dev.py#L158-L170) | 现有docs/lint统一入口，主要note当前域，历史/append-only豁免 | 复用dev.py，新增docs及发布产物校验范围，不建平行入口；豁免不扩到正式现行文档 |
| [docs/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/docs/README.md) / [docs/architecture/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/docs/architecture/README.md) | 正式导读与时点附录，当前指针/实际结构在note，旧文档多个current文件名；DOT/SVG/PNG三种资产 | 最新正式设计单入口；图源唯一，渲染自动派生；历史时点只可追溯，不作现行设计 |
| [note/开发维护入口.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/%E5%BC%80%E5%8F%91%E7%BB%B4%E6%8A%A4%E5%85%A5%E5%8F%A3.md) / [note/进度/00\_总览.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/%E8%BF%9B%E5%BA%A6/00_%E6%80%BB%E8%A7%88.md) | 日常入口、append-only台账及版本成果已区分；后者读数截至11-12，更新日期11-23仅改指针 | 事实截止时间、文档修改时间、站点生成时间分开；当前进度以权威任务/证据/台账生成 |
| [web/assets/demo/README.md](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/web/assets/demo/README.md) | 宿主演示启动器、外部策略资产、可交互控制；属Lab演示而非官网运行职责 | 启动器归10 Lab；官网保留经许可使用说明与静态媒体，不提供启动接口或自动下载/执行 |
| [.github/workflows/ci.yml](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/.github/workflows/ci.yml) | 现仅无ROS静态与部分单测、Docker配置；未见独立站点发布workflow | 增加文档/发布校验及可选受审批发布；绝不把CI绿标当真机/正式导航通过 |

审查范围为固定提交、关键脚本/文档和完整路径树；未启动站点、执行安全探针、核验当前部署端口/域名或重建全部报告。源码事实和设计目标分开。

## 3. 文档事实源和所有权

唯一事实源是按事实类型分工，而非所有内容强行存在一个工具。严禁Notion/GitHub/Website三处人工编辑同一份正式正文。

| 内容类型 | 唯一权威及维护者 | 其它位置的角色 |
| --- | --- | --- |
| 未冻结现行架构设计 | Notion 总体基线及当前专项，架构评审/负责人确认 | Git可有明确标为草稿的审查同步件，不作第二套现行方案 |
| 已冻结架构、ADR、正式接口指南 | Git docs/ 对应冻结提交；公共接口实际schema/消息/validator在Interfaces | Notion显示当前冻结映射/评审下一变更；Website生成批准副本 |
| 真实实现、依赖、装配、默认参数 | Git源码、Manifest/schema、配置和实载指纹；各组件维护者 | 文档解释而非覆盖实现；目标态≠已实现 |
| 地图/机器人/能力/场景资产 | Maps/Robots/Lab/Simulation的版本化注册与证据 | 文档仅引用资产ID、版本和范围 |
| 实验执行/任务运行事实 | Runner/RunRecord及原始记录，正式结论由独立Evaluator/验收记录 | Notion进度、官网统计为派生或链接，不重判 |
| 任务当前状态 | 既有任务/计划管理权威记录（含协作游标）；设计进度由Notion当前专项记录 | 不手填重复任务总账 |
| 技术债、复验及现场裁决 | note/08\_技术债台账.md、原复验单/裁决及原始证据 | 官网只发布经批准摘要，不能销债或扩大授权 |
| 公开展示和发布选择 | Website模板/发布清单与发布审批 | 页面只负责展示，内容数字可追源 |

同一时点一个现行设计：冻结前Notion主导；13确认冻结后Git docs/成为该冻结版本的技术基线，Notion映射相同版本及hash。下一设计变更只能显式进入待评审状态，不能悄悄让Notion草稿替代已冻结Git。区分现行目标架构、当前实际架构、实施进度和验收范围。出现不一致时停止相关发布、定位来源和版本，提交有权评审，不以时间戳较新或官网文字自动覆盖。冻结前本次不写Git、不宣布新架构已发布。

### 3.1 Notion → Git 受控同步

- 按总体基线/01–13稳定文档ID、Notion page\_id、对应Git路径及内容摘要登记映射；评审通过后导出规范Markdown，稳定标题/锚点、表格/图源、内部链接、来源引用，不复制Notion整工作区或私密评论。
- 生成同步清单：design\_baseline\_id、page\_id、规范化content\_sha256、Notion快照时间、Git目标路径、审批记录引用、同步批次及源审查SHA。一次评审基线提交保持总体与专项一致；构建清单记录实际Git提交而非试图在同一提交内自引用SHA。
- 通过Git审查/合并和13冻结裁决，更新Notion指向实际commit；若Notion编辑失败或hash漂移，标记未同步，禁止将不同内容标成同一冻结版本。保留回读及对照结果，不构建不受控双向同步。
- Notion仅保留最新设计正文；Git docs/现行入口仅保留一份最新正文，不堆叠v3/v4等旧设计副本或评审附录。旧设计可由Git历史追溯，真正的失败/实验/裁决/已签门限与复验记录不因设计替换而删改。现有历史文件是否迁移/归档/去重需债O逐项审查，不擅自删除仓库文件，不改变尚有效的v8.1执行约束。

## 4. 目标目录与工程组织

```txt
README.md                      # 项目入口，链接正式文档和子系统
docs/
├── README.md                  # 唯一正式导读
├── architecture/              # 总体 + 01～13现行专项
├── contracts/                 # 公共语义、接口及使用约束（引用schema）
├── algorithms/                # 分类说明及组件文档索引
├── guides/                    # 安装、装配、调试、运行、开发
├── verification/              # 验证方法、证据范围与报告导读
├── adr/                       # 现行有效决策及授权引用
└── diagrams/                  # 可审查图源，渲染由构建生成
note/                          # 工程过程、复验、技术债、证据索引
data/evidence/                  # 按RunRecord存储或可回取引用
web/
├── README.md
├── pages/                     # 项目首页、架构、算法、实验、报告等模板
├── components/                # 导航、算法卡、表格、指标、范围标识
├── assets/                    # 已批准静态图、样式、字体、图标
├── config/                    # 发布清单、站点路由、内容映射
├── build/                     # 离线提取、生成、校验、链接重写
├── deploy/                    # 静态服务、发布与回滚适配
└── tests/                     # 生成、链接、报告、隔离、部署测试
workspaces/
└── website/<release_id>/      # 生成静态产物，非源码/权威数据库
```

逻辑结构，生成目录遵循12及13统一的workspaces（可配置外部构建存储），不建立第二套工作区。保留现有静态HTML/CSS/JS与本地媒体，先拆组件和生成数据；无需强制引入Vue/React、复杂CMS、数据库或新的云服务。可选择轻量静态生成器，但须支持本地、固定依赖、可复现及离线浏览。组件README仍随源码维护具体API/参数，docs/只维护跨组件说明和索引，不复制全量配置或三方README。DOT/Mermaid等图源按文档维护，SVG/PNG派生，图中目标态/实际态有明确标识。

## 5. 官网信息架构

| 栏目 | 内容 | 生成/来源 |
| --- | --- | --- |
| 首页 | 项目定位、六系统、主要能力和限制、快速入口 | 项目简介 + 审核后的事实摘要 |
| 系统架构 | 六系统关系、Navigation分层、数据与控制流、模块职责 | 冻结docs及图源；目标态/实际态切换 |
| 算法库 | 建图、定位、感知/地形、2D/3D全局/局部规划、步态等分类 | 组件Manifest、公开文档、实际状态和证据 |
| 机器人与地图 | Lite3、M20 Pro支持状态、地图视图及能力边界 | Robots/Maps登记及批准说明 |
| 仿真与实验 | Gazebo、MuJoCo、场景、实验矩阵、记录、视频 | 07/10实验目录及批准证据，E级明确 |
| 测试与报告 | 分类测试、批次、运行结果、可复现条件、失败与未跑 | 06 RunRecord/Evaluator导出 |
| 项目进度 | 现行设计完成、实施、测试/验收、技术债摘要分开展示 | 当前专项/任务记录/技术债及证据 |
| 技术文档 | 安装、接口、组件开发、配置、测试指南、故障排查 | Git docs与批准组件文档 |
| 版本与来源 | 发布版本、源码SHA、证据截止、限制、许可证 | ReleaseManifest |

保留旧官网常用深链（#status、#nav3d、#sim、#docs等）或明确重定向到新栏目；不保留旧设计正文。导航、阅读与筛选可客户端离线完成；站点没有写操作和机器人远程控制。页面标明最近发布/事实截止，若无数据则显示未验证或不可用而非空白/默认绿。项目进度不以功能卡数、提交数、文件数或Notion专项完成数推导系统验收百分比。

## 6. 算法介绍与组件目录

统一信息模型以02 Component Manifest与源码文档为准，官网不是算法注册器或装配器。一个组件可以声明多个角色，在各分类中引用同一个component\_id而不复制正文。第三方实现应保留来源、版本/commit、许可、修改范围、核心与adapter区别；自研/集成/上游原生能力分开。未实施的算法只标候选，不把上游能力当本项目已接入。

每个算法卡包含：组件ID、名称、功能角色、2D/3D、原理简述、输入输出及单位/坐标/类型、适用地图及机器人、已支持的组合、依赖、参数来源、边界/失败模式、项目实装状态、证据域/报告、源码路径及许可证。算法优劣比较只用同一任务、条件、指标、版本及证据；缺少横评则说明，不做排行榜。接口表由Manifest/schema/公开契约提取，实际topic/remap/类型需引用运行证据，不把声明端口称作实载。

| 示例 | 应准确描述 |
| --- | --- |
| Faster-LIO / HDL Localization | 建图/定位角色与输入/输出按实装，地图质量、定位估计与GT区别 |
| FAR | 可见性图/地形及滚动航点语义；两点输出不冒充完整Route |
| Support | 支撑面/显式转层、搜索及净空约束，几何可行不等于机器人能爬阶 |
| PCT | 仅候选，未证明接入；不把论文或外部演示当项目能力 |
| Local Native / TEB / MPC / SCAN | 按实际角色与输出语义展示，不强制统一成Path；复合角色按manifest |
| BT | 任务编排与生命周期，不是规划算法 |
| Terrain Traversability | 地图几何+机器人条件能力的可选公共评估，不是全局规划器 |
| DreamWaQ | 运动策略适配与E2实验范围，非真机认证或训练成果 |

以上是信息组织规则，不构成新的接入审批，组件实际可用性以源码和证据为准。

## 7. 实验成果与报告数据

Website只消费 [06｜主系统测试方案与评价架构](06_主系统测试方案与评价架构.md) 的Catalog/Plan/Scenario/Criteria/RunSpec/RunRecord及独立Evaluator结果。Lab输出E2实验与能力包按 [10｜MuJoCo 独立运动能力实验架构](10_MuJoCo独立运动能力实验架构.md) 引用；08提供经批准可追溯的媒体；不读取临时运行图或用浏览器重判结果。现有collect\_3d\_runs.py作为历史适配器，可规范化旧数据但不能擅自重新签发结论；来源不全标UNKNOWN/不可核验并保留原记录身份。

### 7.1 发布报告模型（概念契约）

ReportProjection由权威报告派生，建议包含：

- report\_id / run\_id / attempt\_id、batch\_id、test\_id、plan/scenario/criteria/evaluator版本、实际任务/部署/地图/机器人/能力版本和digest；
- 实际源码及产物指纹、环境、证据域E0～E3、载体类型（运动学/接触动力学/实机）、EST/GT使用范围、开始/完成时间；
- 预登记测试件及实际集合、结果PASS/FAIL/INVALID/NOT\_RUN、处置DEFERRED等独立字段、预期拒路与普通到达分开，原因及原判据引用；
- 指标名、数值/单位、统计口径、有效样本及缺失理由，发布证据链接/hash、可公开范围、复现说明和媒体标记；
- generated\_at、source\_cutoff、source\_revision、schema\_version、审批/发布清单引用。字段名称待06及Interfaces冻结，不新增平行RunRecord。

缺失指标显示unknown/—并附原因；空测试集不能PASS。生成器验证有限数值、类型、单位、唯一ID、完整预登记集合、实际来源、版本和hash；不能使用当前Git HEAD冒充历史运行SHA，不能把不存在证据补写为成功，不能将重复记录改名凑数量。

### 7.2 统计和展示约束

正式报告展示预期/实际件数、PASS/FAIL/INVALID/NOT\_RUN分项；通过率明确分母。按证据域、目标、方案/判据版本、环境、载体、任务和批次筛选；不同口径不合并为一个成功率；阶段状态、原判决与处置分开。预期拒路成功表明拒绝用例达到预期，不代表导航成功。历史尝试和重跑分别保留，当前采用哪一次由原验收记录决定，不自动择优。统计缺失/失败不可隐去，不对不同任务时间/距离直接求无意义均值。能力实验报告显示每工况样本、成功/失败、可信区间及适用范围，不能跨策略/速度合并或外推真机。

示例：历史two\_floor\_nav的4/4应标注为指定四例、已知地图、Gazebo运动学载体、原运行日期与判据范围；不扩成当前M2四例/真机全通过。当前审查基线M2仍未完成、Stage C FAIL+DEFERRED\_TO\_G8、债E OPEN；500/500为特定回归批次，不代替local\_planner全套234项7F+3E或M2正式验收。以上是固定源码事实，不作为未来硬编码首页数字。正式支撑、制动、碰撞、到达等门限引用原版本，发布工具不得修改。

### 7.3 媒体、证据和复现

截图/GIF/视频、架构图、曲线必须标source run/asset hash、日期、场景、模型/策略/布局版本、证据域与限制；动画是展示不是验收。复用 [08｜Visualization 独立可视化系统架构](08_Visualization独立可视化系统架构.md) 的只读渲染及回放输出；网站不运行Gazebo/MuJoCo、策略或证据采集。生成报告可以链接已发布脱敏证据副本，内部证据仅提供经授权的引用，不产生公开访问失败的note相对链接。原始bag、点云地图、现场日志、私有模型/策略等默认不公开；有许可且批准才复制。图源和数据可审查；无权分发的媒体/权重不嵌入站点。

## 8. 自动报告与发布流水线

```txt
固定源码/冻结设计 + 已产生的正式RunRecord + 审批发布清单
  → Resolve / validate 输入身份、hash、范围
  → Extract / redact 文档、报告、媒体
  → Generate 静态HTML/JSON/索引/图表
  → Validate schema / 预期集合 / 链接 / 信息泄漏 / 页面测试
  → 审查预览与发布审批
  → Package + manifest + sha256
  → 原子发布固定release → smoke check
  → 失败保留上一版，可回滚站点产物
```

生成与执行分开：只读既有证据，不因push/访问官网而运行测试、启动仿真或真机；报告生成失败不得反写业务verdict。发布流水线只对发布正确性判定，不要求所有业务测试PASS才展示失败报告。审批覆盖内容、证据范围及访问对象，不能将发布许可理解成上机许可。触发建议：文档PR构建预览；主分支已批准冻结内容或正式报告到达后生成；正式发布需明确受控触发/批准，不擅自建立公网自动部署。无新证据时仍可重建同一快照，不更改事实截止。内容生成确定性：同一锁定输入及工具版本产物内容hash一致，构建时间可独立记录/用确定的构建元数据。

Website ReleaseManifest（与Tooling构建发布清单分域，复用公共身份字段）候选字段：release\_id、source\_commit、design\_baseline\_id、docs\_sync\_manifest\_digest、input\_manifest及证据hash、report\_projection/schema、generator/version及依赖锁、build\_config\_digest、source\_cutoff、build\_at、publication\_scope、approval\_ref、path/media\_type/content\_sha256清单。生成目录不可手改、产物与源分离，构建成功后整包切换，回滚不改Git或实验状态。

复用scripts/dev/dev.py docs/lint及现有compile\_notes.py、lint\_notes.py；站点构建/检查由现有入口扩展或调用独立web脚本（命令名与12一并冻结）。现有固定计划目录及计数按冻结映射演进；历史源不被生成器删除。GitHub CI可独立跑文档/站点构建与静态安全检查，不需要ROS镜像；正式部署凭证仅在受保护发布环境，PR不可信代码无发布权限。初期先本机/授权局域网静态发布，不默认GitHub Pages、外部CDN或公网域名。

## 9. 发布边界与访问安全

现有整仓只读挂载不等于信息只读安全：可访问的内容仍可能包含不应公开的文件。目标服务只接收构建产物目录，完全不挂载仓库、Docker socket、ROS设备或主系统数据。按精确文件清单输出，禁止符号链接逃逸、路径穿越、目录列举、私有配置/日志和临时文件；对最终规范路径与产物hash核验。只允许批准文档/JSON/图片/视频/样式/脚本；生产日志、token、SSH密钥、内网地址/部署凭据、设备序列、敏感地图、第三方未授权资产、note原始记录和协作状态默认拒绝。即使文件扩展名为.md也不自动批准。

本机预览默认loopback；远程访问需用户明确网络范围/身份及适用TLS/认证；不自动公网开放、改变防火墙或删除其他容器。静态站点无需ROS镜像，用轻量只读服务；按实例归属和release\_id管理启动/停止/回滚，不以同名容器直接强删。构建阶段受控渲染Markdown、HTML及SVG，转义不可信字段、限制脚本/外链和内容安全策略；媒体元数据脱敏；无第三方跟踪脚本和外部动态数据依赖，尽量本地资源。构建服务与发布服务分离；站点不能访问ROS master、rosbridge、Console命令API或现场设备。Console入口仅经批准文档链接，不做跨域whoami探测，不嵌入可写控制台。

## 10. 与其它系统的接口

| 系统 | Website读取的批准产物 | Website不做 |
| --- | --- | --- |
| Navigation/Interfaces | 架构、manifest/schema摘录、安装/使用说明、实载证据 | 装配/配置业务、ROS订阅 |
| Verification | RunRecord及权威报告、证据索引 | 执行或重判测试、改门限 |
| Robots/Maps | 公开profile、能力和地图范围说明 | 授权运动、修改地图 |
| Gazebo | 场景说明、批准实验记录及媒体 | 起物理服务或干预运行 |
| MuJoCo Lab | E2证据包摘要、实验说明、允许的媒体 | 执行策略或生成实验结果 |
| Visualization | 已渲染媒体、布局/回放文档 | 实时观察和桥接 |
| Mission Console | 正式使用说明、经授权入口链接 | 任务交互、Agent请求、实时监控 |
| Notion/Git | 确认的设计快照及正式文档 | 双向自动编辑、泄漏工作区 |

[09｜Mission Console 任务控制台架构](09_MissionConsole任务控制台架构.md) 是任务交互及实时业务状态入口；Website仅静态发布，两者不共用运行权限或服务进程。

## 11. 验收、治理与技术债

组件测试就近维护，正式跨系统验收归06。下列为设计验收场景，不代表已通过。

| ID | 核验场景 | 验收证据 |
| --- | --- | --- |
| WEB-T01 | 独立构建/运行 | 无ROS/Docker生产环境亦可生成与浏览；Website关闭不影响各系统 |
| WEB-T02 | 设计同步 | Notion→Git映射、冻结审批、全文hash/链接，漂移时拒发；单一现行入口 |
| WEB-T03 | 文档与算法库 | 引用真实manifest/schema、合法许可证，目标/实现/证据区分，候选不冒充已支持 |
| WEB-T04 | 报告完整性 | 预期集合、run/attempt身份、全分母、失败/无效/未跑、缺失及非有限值负控 |
| WEB-T05 | 证据口径 | E0–E3、运动学/动力学、EST/GT、预期拒路及复现条件；历史读数不升级 |
| WEB-T06 | 白名单与隔离 | 隐私/凭据/原始证据未批准不可访问，路径/链接/符号链接/目录检查；无ROS/Agent请求 |
| WEB-T07 | 构建可复现 | 固定输入/依赖产物hash、manifest及完整链接/图片；坏输入不发布 |
| WEB-T08 | 站点可用性 | 本地/授权远程、导航/旧锚点、中文UTF-8、响应式、键盘可访问、断网阅读及缺数据提示 |
| WEB-T09 | 发布与回滚 | 同名资源归属、权限、原子切换、健康检查及回滚；不会影响业务或覆写证据 |
| WEB-T10 | 文档治理 | dev.py docs/lint兼容；生成物与人写文件分离；有效原判据/历史失败不丢；新文档无双事实源 |

承接[技术债台账](https://github.com/javencpdd/ros1-slam/blob/562ee3de3e24f01f98422482cacb2440bba87453/note/08_%E6%8A%80%E6%9C%AF%E5%80%BA%E5%8F%B0%E8%B4%A6.md)：G实载指纹、I统一测试/证据、K可视化交付、M未完成验收、O仓库治理。债O已有S0–S5和29项未逐项销项，目录/大文件调整需依原触发和出口处理，不在本专项删除资产或另设台账。现行验收与真机权限不变。后续13冻结时对docs/当前指针、note/权威索引及Notion映射逐项核对。

## 12. 现行架构决策

| ID | 规则 |
| --- | --- |
| WEB-01 | Website独立静态发布，不接ROS/Agent/设备控制或实时观察 |
| WEB-02 | Notion维护现行待冻结设计，冻结后Git docs为正式技术基线 |
| WEB-03 | Git实现、配置、实际运行与证据各有权威，Website只生成批准展示 |
| WEB-04 | 只保留现行设计，旧设计由Git追溯；不删除真实证据/裁决/原判据 |
| WEB-05 | 组件文档随源码，docs组织跨组件说明，算法库按Manifest引用 |
| WEB-06 | 报告消费统一RunRecord/Evaluator，不自行判定或改变原门限 |
| WEB-07 | 预期/实际分母、证据域、版本、失败/未跑、统计边界明确 |
| WEB-08 | 精确发布白名单、脱敏、独立产物根，不整仓挂载服务 |
| WEB-09 | 自动生成不自动运行测试，正式发布权限独立，默认不公网 |
| WEB-10 | 固定输入/依赖/产物hash及发布清单，支持原子切换与回滚 |
| WEB-11 | 复用静态官网及docs/lint，框架/托管实现按13 OPN-08在首次正式发布前确认 |
| WEB-12 | 页面数据不回写Notion/Git业务事实，变更需受控评审 |

本轮未修改GitHub、运行/重建站点、导出Notion至Git、执行发布、安全/链接或浏览器测试；未验证实际站点公开状态及外部资产许可。栏目、目录、ReportProjection/ReleaseManifest、同步/审批方式和静态生成器均为现行目标建议，具体实现与发布环境按13 OPN-08在首次正式发布前确认，不提前选托管商、不开放公网。
