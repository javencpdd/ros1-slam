# R4-06 构建与独立发布出口评估（2026-12-07）

- 依据：专项 12 BLD-T01–12；`施工计划.md` R4-06 行；前置 R4-01～05、R1-04。
- 切片：R4-06A 代际重建（`70ec22d2`，L1 PASS `L1_REPORT_70ec22d2.md`；补证后 `bb106784` PASS）；R4-06B 六系统矩阵与实载（本切片）。

## 1. 六系统独立运行矩阵

| 系统 | 构建/安装 | 启动/运行 | 证据 |
| --- | --- | --- | --- |
| Navigation | x86 代际 `7a73a0dd…`；`verify_install` rc=0 | 安装态 map_cache 节点在遮蔽源码容器内启动并存活（PID/args/exe 记录） | evidence_a、evidence_b/live_load_probe*.log |
| Simulation | 随代际 install（worlds 等在 `share/lite3_gazebo_sim`） | 本代际 Gazebo **NOT_RUN**（运行证据沿用 R4-01C/R4-02 代际） | `find …/share/lite3_gazebo_sim` |
| Visualization | `web/` 外纯 Python；目标 3.8 测试 | 目标环境 `test_replay_jsonl` 3/3 OK | evidence_host/viz_test.out |
| Console | 纯 Python（host-only 路径） | 目标 3.8：5 套件 OK（10/3/4/2/17）；宿主同 | evidence_host/console_test*.out |
| Lab | 纯 Python（`locomotion_lab`） | 目标与宿主各 4/6/3 OK | evidence_host/lab_test_*.out |
| Web | `web/build.py` 112 条 manifest；原子切换 | `serve --root dist` + 真浏览器三截图 | R4-05 证据 |

- 独立性：Web/Console/Lab/Viz 无 ROS 运行依赖（宿主直跑）；Navigation 自带 ROS 运行环境；无系统反向 import 他系统源码的构建项（安装导入仅命中代际 dist-packages 与系统库）。
- 实载身份（BLD-T09 部分）：节点 cmdline = 代际 `install/lib/navigation_maps_service/map_cache_node.py`；PYTHONPATH 首项 = 代际 `install/lib/python3/dist-packages`；`NODE_ALIVE=yes`；`/proc/<pid>/maps` 未见代际前缀模块（该节点未实际 import map_service），模块加载能力由无源码 import 探针另证。

## 2. BLD-T01–12 适用项状态

| ID | 状态 | 读数/缺口 |
| --- | --- | --- |
| T01 六系统独立性 | PASS（本地） | 六系统矩阵如上；无跨系统运行依赖 |
| T02 公共契约 | 部分 | 安装导入仅代际 dist-packages；未做完整 launch/依赖图与循环负控 |
| T03 目标闭包 | NOT_RUN | 缺包/同名/禁用角色/M20 负控未跑 |
| T04 安装产物 | PASS（本地） | verify_install rc=0；节点/模块/资源可找到；无源码可运行 |
| T05 第三方依赖 | NOT_RUN | FAR/Support 锁定与许可未在本包全验（OPN-05 相关） |
| T06 异构 | NOT_RUN | 无 ARM/真机代际；错 ABI 负控未做 |
| T07 缓存与清理 | NOT_RUN | 错 key/旧卷/dirty/并发负控未跑（本代际为干净增量构建） |
| T08 镜像隔离 | 部分 | builder/runtime 镜像分立；开发挂载负控与过权未跑 |
| T09 实载身份 | 部分 | PID/cmdline/PYTHONPATH 已记；maps 模块级指纹、重启/延迟加载未验 |
| T10 部署与回滚 | NOT_RUN | 原子 release/旧会话撤权/停稳退净属真机部署，未做 |
| T11 统一入口与 CI | 部分 | `build.sh --plan` 只读无副作用（本包前已验）；非零传播/空集负控未做 |
| T12 发布及复现 | 部分 | 代际 install 有 install.ready 指纹；无源发布包与回取清单未成形 |

## 3. 结论建议

建议认定 **“本地出口 + 显式 NOT_RUN”**：六系统候选产物在本机可独立构建/测试，Navigation 代际可无源码安装运行；T03/T05/T06/T07/T10 及 T02/T08/T09/T11/T12 的负控与真机项显式挂起，不得以本评估宣称 ABI/真机/回滚已验收。真机与 ARM 代际、FAR/Support 第三方锁、部署回滚演练留 R4-07/R5 或原 OPN 义务。

## 4. 残余

1. 本代际 Gazebo 实际启动、RViz/Foxglove 观察未重跑（沿用 R4-01C/R4-02 代际证据）。
2. BLD-T02/03/07/11 的负控包（缺包、同名、dirty、空集、非零传播）待补。
3. BLD-T10 部署/回滚与 BLD-T06 异构为真机/目标环境事项，保持 NOT_RUN。

## 5. 裁决记录

- **2026-12-07 主理人裁决**：R4-06 按“本地出口 + 显式 NOT_RUN”认定；ARM/真机、T03/T05/T06/T07/T10 及各项负控挂起，不得据此宣称 ABI/真机/回滚已验收。

## 6. 补充负控（R4-06D，2026-12-07）

- 不存在根 / 空根 / m20 / plan+clean 四类 rc=2；重复 roots 静默去重（观察项，不影响出口）。详见 `README_G.md` 与 `evidence_g/`。
