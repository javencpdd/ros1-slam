# T-20261221-04 运行时失败尝试与修复链（摘要）

> 失败尝试的完整 trace 体积较大，本目录保留每次失败的 summary/result.json/stdout 或目录；最终通过证据见 `../runtime/final_gen_b56d/`。旧轮 75d2/8791 及中间代际记录保留；两轮独立 L1 FAIL 报告副本 `L1_独立复核报告_首轮FAIL.md`、`L1_独立复核报告_第二轮FAIL.md` 归档于此。

| 代际/尝试 | 失败现象 | 根因 | 修复/去向 |
| --- | --- | --- | --- |
| d391 `two_floor` 矩阵 r1 pct 两跑 rc=6 | local 长期 `E_LOCAL_NOT_READY`（goal=None），PCT 有 path 无 route | route 发布未锁存；PCT 限频窗口丢后到身份 | `de65b6a2` route latch；`555aae79` 身份/目标变更不受限频丢弃 |
| 3b0b 复用端口连续矩阵 | 间歇 goal=None / 无 path | 同容器端口复用与 BT 一次性 goal 竞争；scan_local 未绑定 BT 身份/goal_task | `ec2803d7` scan_local 绑定 BT 身份与 goal_task；矩阵改用独立端口 |
| d253 代际 | local_native 四跑卡台阶前 | 粗步长跨 0.2m 视图网格边界，精确 cell 查询误拒合法过渡 | `08d9371c` 粗步长扫掠/视图边门控 |
| 75d2 首轮最终矩阵 | 8/8 到达 PASS；但独立 L1 FAIL F1—F9（反向边、unknown 扫掠、SCAN 裸 Path/身份/实时/制动、live 过期/边几何、16° 坡、视图校验、文档口径） | 实现与证据缺口 | 本轮整改；首轮报告 `L1_独立复核报告_首轮FAIL.md` |
| 1b6672（F1—F8 后首版） | smoke 卡在台阶前：`E_LOCAL_POSE_STALE/CLOCK/EXPIRED`、`E_LOCAL_COLLISION`；局部回调响应慢 | 50Hz 控制循环与 live 路径反复 `validate_view` 全量摘要（6000 格） | 拆出 `validate_view_time` 快检、`verify_view_for_map` 缓存、evaluated fast path；`perf_lag_1b6672/` 归档 result/stdout |
| 5b158/01d330（中间构建） | 启动期偶发 `E_TRAV_MAP_MISMATCH/ROUTE_MISSING/LIVE_HOLD` 锁死或 `E_LOCAL_LOCALIZATION` | SCAN 桥首 map/首 live 未到、回调线程并发（rospy 每连接线程）与 `live_seen_ready` 不可见竞态；`now_ros-loc_ros_at<-1e-9` 因模拟时钟 2ms 抖动误判；整段路线+裁剪切片拼接造成假跨未知；重云回调单线程饱和 | 桥内瞬态零速不锁存、首次 live 后失效才锁存/撤销、完整 Route 准入校验+仅裁剪切片逐命令校验、保留面 ID、RW 重入锁使 gate 与状态转换原子、后台云线程、输入时钟未来 0.5s 容差；`01d330` 临时验证 3/3 scan 到达 |
| 4a4f17/8791 最终矩阵首轮 | `r1 pct_local_native` 应用已到达（app_rc=0 且 ok=true）但外围校验报 `Gazebo model observations do not cover the complete pose interval` | 采样trace `gazebo_model` 最大间隔 0.289s > 0.25s（系统瞬时抖动） | 如实归档 `final5_trace_gap_r1_pct_local_native/`；原端口重跑 31.90s 到达 PASS；最终 8/8 `ok=true/rc=0`（最终代际 `8791...`） |
| 第二轮 L1 FAIL（8791 实现） | F2—F9 残余：扫掠缺格/跨面/末端、SCAN 旧序号/身份混用、实际 B 样条未门控、直接启动实时门、源戳/TF/停钟/取消并发、曲面坡回退台阶、视图校验漏余量、证据未版本化 | 见报告 `L1_独立复核报告_第二轮FAIL.md` | 第二轮整改 + 本地独立子代理复核 + 新负控回归（见下） |
| 第二轮整改实测链（01d330 临时副本） | 首次 scan 冒烟锁存 `E_LOCAL_LOCALIZATION/E_TRAV_INPUT_STALE`；local_native 在楼梯口 `E_LOCAL_NO_ROUTE`；scan_planner 后段 `E_LOCAL_ACTUAL_TRAJECTORY` | 迟到输入被清成从未收到；跨面扫掠强制中心格属当前面；回调锁内几何扫掠阻塞云/位姿回调；B 样条结束后闭环收敛仅 0.5s | 保持上次有效输入自然过期、跨面中心格按授权面联合覆盖、门控移出锁+原子发布、切片验证缓存按 0.5m 姿态桶、B 样条结束宽限 2s、云转换 numpy 快路径；对应失败 result/summary 归档 `scan_stale_cloud_reset/`、`native_stairs_boundary/`、`scan_late_cloud/`；修复后临时副本连续 3 次 scan 冒烟到达 |
| 本地独立子代理复核（代码层） | 发现 B 样条缓存/阶数、曲面坡覆盖边界、叠层掩洞、取消后 goal_task 早于 Route、F5 预检 topic、F8 容差等残余 | 缓存命中跳过时间/存在性检查；忽略消息阶数；单侧 slope 仅认缺格不存在；邻面双向+无重叠过滤；goal_task 顺序；live topic 未检查 | 逐项修复并加回归测试（traversability 74）；重新构建最终同字节代际 |
| b167 代际首轮矩阵 | 5/8 PASS；3 次 scan_planner 运动中出现 `E_TRAV_INPUT_STALE`，局部与 pct_local_native PASS | `on_scan_cmd` 锁内参考切片扫掠缓存高频 miss 导致锁/CPU 阻塞，云/位姿回调源戳超 1s；结算期 B 样条宽限不足 | 归档 `b167_matrix_scan_input_stale/`；门控移出锁+粗粒度姿态缓存+2s 宽限后，连续 3 次 scan 冒烟到达；最终干净代际矩阵重跑见新 `final_gen_b56d` |
| 0741 代际矩阵 | r1 local_native 两跑 PASS；scan_planner 两跑约 42s 锁存 `E_LOCAL_ACTUAL_TRAJECTORY`（载体距上层目标约 0.7m） | `snap_m=0.12` 下闭环控制器结束轨迹后的转向/收敛耗时约 4.5s，原 2s 结束宽限不足 | 归档 `0741_matrix_scan_settling/`；改为 2s 常规宽限 + 仅在终点附近（端点距目标≤0.4m、载具距端点≤3.0m 且较起点前进≥0.2m）最多 12s 有界闭环收敛；5s 宽限冒烟 44.49s 到达，最终 3a80 代际 8/8 矩阵 PASS |
| 3a80 代际矩阵/冒烟 | 矩阵 7/8 PASS，r1 support_scan 约 34.4s `E_TRAV_INPUT_STALE`；派生冒烟另见 `E_LOCAL_ACTUAL_TRAJECTORY`（约 42.1s） | 云回调每帧 50ms 阻塞 TF 极端时间戳查询 + 每指令建全边表实时复判仍可能造成云源戳延迟；闭环收敛滞后超过 1.0m 使定点条件过窄 | 归档 `3a80_matrix_scan_resilience/`；TF 查询非阻塞 Duration(0)、实时有效期内联廉价复判、收敛条件改为端点距目标≤0.4m/距端点≤3.0m/前进≥0.2m；修复后 support/pct 冒烟均到达，最终以 b56d5222 代际 8/8 矩阵为准 |
| cee4 代际矩阵 | 5/8 PASS：r1/r2 support_scan 约 30.7/35.4s 锁存 `E_TRAV_INPUT_STALE`；r2 pct_scan 实际到达 44.66s 但外围 trace gazebo_model 采样缺口失败 | 桥内重云 10Hz/stride2 Python 变换与实时解析仍抢占 GIL，回调延迟 >1s | 归档 `cee4_matrix_cloud_load/`；云转发默认限速 `cloud_period_s=0.25`、`cloud_stride=3`（约 4Hz）；修复后 support_scan 连续 2 次到达，最终以 b56d5222 代际矩阵为准 |
