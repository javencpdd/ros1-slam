# R4-02 VIS-T01～09 覆盖矩阵（2026-12-07）

> 对照 [专项 08 §9](../../计划书v9.1/08_Visualization独立可视化系统架构.md) 逐项登记；只记已实测与缺口，不把"设计上支持"当通过。
> 证据：切片 A `evidence_replay/`、切片 B `evidence_gateway/`、切片 C `evidence_joint/`。

| ID | 现状 | 已有读数/证据 | 缺口（至出口） |
|---|---|---|---|
| VIS-T01 独立启动、缺源与关闭 | 部分 | doctor 不起服务（`production graphs started no`）；回放缺文件/生产端口 exit 2；detach 只清本会话 | 无 master 时离线打开资产（布局/记录浏览）尚无一键路径；关闭观察后业务存活已由切片 C 覆盖 |
| VIS-T02 正确连接域 | **通过**（本地域） | 切片 C 真实图探针 PASS（121 话题、TF ws 7 边）；空图/错源探针 FAIL（缺关键话题，RC=1） | 同名图/错端口监听两类错源未单测；"端口监听但无数据"由探针 DATA FAIL 子项覆盖 |
| VIS-T03 真实客户端渲染 | 部分 | 真实 RViz Noetic 渲染回放：fixed frame=map、global_path、EST/base_link TF 轴（`rviz_replay.png`） | Foxglove 浏览器实际导入/导出、Raw/Plot 逐面板未测；Path 显示在真机版布局中未验 |
| VIS-T04 TF、模型、身份 | 部分（TF/身份已验） | 生产图客户端实收 TF 边集 map→base_link 连通（edges=7）；`tf_tree_check` 正控 PASS；双父、环路（`cycles=[map_bad]`）、超龄（10.5 s>4 s）三类负控均 FAIL；取消 ACK 后 0.0 s 空 Path 清屏 | robot model 标记未接（需 Robots 模型资源）；其它代次切换清理路径仅以取消 ACK 样本验证 |
| VIS-T05 只读权限 | **通过**（本地域） | 网关 6 类写操作全拒+白名单外订阅拒；无 ROS Publisher 路径；客户端拿不到 `/cmd_vel` 数据 | 真机/远程域的隔离观察图（单向中继）属于 OPN-06 裁定后工作 |
| VIS-T06 资源及退净 | 部分（预算已测） | 观察关闭后源存活（切片 B/C）；detach 仅停自有进程；四相位开销：两客户端 ~56–59 KB/s、网关 RSS +1.3 MB、断连后网络 ~0（`evidence_d/overhead`） | 未测生产/真机图开销与 GPU/RTF/传感器频率/控制周期（回放域无 Gazebo/物理步进）；重载布局与大屏渲染未测 |
| VIS-T07 回放复现 | **通过**（本地动作面） | 同一 raw 多倍率复跑：13,716/13,716、源戳不变；暂停零数据/续放恢复/倍率生效；按**源时间戳** seek 先发空 Path 清屏再从 24.64 s 续播；坏 sha256 exit 2（`evidence_e/`） | 缺版本/坏文件结构提示粒度可再细化；跨平台客户端时间轴显示未验 |
| VIS-T08 客户端及部署兼容 | 部分 | doctor X/GL/工具链自检；软件渲染（LIBGL_ALWAYS_SOFTWARE=1）下 RViz 实渲 | Foxglove 版本兼容矩阵、错误协议/网络失败、跨机可达性未测 |
| VIS-T09 交付及证据边界 | 部分 | RViz 截图附源 raw sha256/布局 hash/REPLAY 标注；观察开/关对正式结果由切片 C 对照（GT 0.0032 m） | 显示损失（降采样/丢帧）标注、视频/GIF 导出、Website 发布白名单流程未做 |

## 出口判读

- 用户目标点名的五项——实际客户端显示、错误数据源识别、网关拒写、断连退净、关闭观察端后导航继续——均已有本地实测证据（RViz 实渲、错源 FAIL、六类拒写、退净与联调 PASS）。
- 距专项 08 的完整 VIS-T01～09 出口仍有缺口：Foxglove 实导与 Raw/Plot（T03）、TF 身份清理与模型标记（T04 余项）、生产侧开销与重载布局（T06 余项）、兼容矩阵（T08）与交付边界（T09）。均可在本地 loopback 继续，不需要 OPN-06；远程/正式观察仍需 OPN-06 裁定。