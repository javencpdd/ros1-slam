# T-20261221-04 运行时失败尝试与修复链（摘要）

> 失败尝试的完整 trace 体积较大，本目录保留每次失败的 summary/result.json/stdout 或目录；最终通过证据见 `../runtime/final_gen_8791/`。旧轮 75d2 到达证据保留在 `../runtime/final_gen_75d2/`（首轮独立 L1 FAIL，F1—F9；报告副本 `L1_独立复核报告_首轮FAIL.md`）。

| 代际/尝试 | 失败现象 | 根因 | 修复/去向 |
| --- | --- | --- | --- |
| d391 `two_floor` 矩阵 r1 pct 两跑 rc=6 | local 长期 `E_LOCAL_NOT_READY`（goal=None），PCT 有 path 无 route | route 发布未锁存；PCT 限频窗口丢后到身份 | `de65b6a2` route latch；`555aae79` 身份/目标变更不受限频丢弃 |
| 3b0b 复用端口连续矩阵 | 间歇 goal=None / 无 path | 同容器端口复用与 BT 一次性 goal 竞争；scan_local 未绑定 BT 身份/goal_task | `ec2803d7` scan_local 绑定 BT 身份与 goal_task；矩阵改用独立端口 |
| d253 代际 | local_native 四跑卡台阶前 | 粗步长跨 0.2m 视图网格边界，精确 cell 查询误拒合法过渡 | `08d9371c` 粗步长扫掠/视图边门控 |
| 75d2 首轮最终矩阵 | 8/8 到达 PASS；但独立 L1 FAIL F1—F9（反向边、unknown 扫掠、SCAN 裸 Path/身份/实时/制动、live 过期/边几何、16° 坡、视图校验、文档口径） | 实现与证据缺口 | 本轮整改；首轮报告 `L1_独立复核报告_首轮FAIL.md` |
| 1b6672（F1—F8 后首版） | smoke 卡在台阶前：`E_LOCAL_POSE_STALE/CLOCK/EXPIRED`、`E_LOCAL_COLLISION`；局部回调响应慢 | 50Hz 控制循环与 live 路径反复 `validate_view` 全量摘要（6000 格） | 拆出 `validate_view_time` 快检、`verify_view_for_map` 缓存、evaluated fast path；`perf_lag_1b6672/` 归档 result/stdout |
| 5b158/01d330（中间构建） | 启动期偶发 `E_TRAV_MAP_MISMATCH/ROUTE_MISSING/LIVE_HOLD` 锁死或 `E_LOCAL_LOCALIZATION` | SCAN 桥首 map/首 live 未到、回调线程并发（rospy 每连接线程）与 `live_seen_ready` 不可见竞态；`now_ros-loc_ros_at<-1e-9` 因模拟时钟 2ms 抖动误判；整段路线+裁剪切片拼接造成假跨未知；重云回调单线程饱和 | 桥内瞬态零速不锁存、首次 live 后失效才锁存/撤销、完整 Route 准入校验+仅裁剪切片逐命令校验、保留面 ID、RW 重入锁使 gate 与状态转换原子、后台云线程、输入时钟未来 0.5s 容差；`01d330` 临时验证 3/3 scan 到达 |
| 4a4f17/8791 最终矩阵首轮 | `r1 pct_local_native` 应用已到达（app_rc=0 且 ok=true）但外围校验报 `Gazebo model observations do not cover the complete pose interval` | 采样trace `gazebo_model` 最大间隔 0.289s > 0.25s（系统瞬时抖动） | 如实归档 `final5_trace_gap_r1_pct_local_native/`；原端口重跑 31.90s 到达 PASS；最终 8/8 `ok=true/rc=0`（最终代际 `8791...`） |
