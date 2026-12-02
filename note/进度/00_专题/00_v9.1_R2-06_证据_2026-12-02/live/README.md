# R2-06 live 证据目录说明

各轮按批次追加，读数与根因见上级 `00_v9.1_R2-06_控制链集成_2026-12-02.md` 与各目录 `NOTES.md`。

- `assoc_183342/`：**首次完整到达轮**。保留 `run1.json`（四跳同步采样全文）、`graph.launch`、`plan.json`、`render.json`、`graph.log`。
- `pending_184639/`：**停止锁后 C 项正控轮**。保留停止、停止后恢复、取消、取消后恢复四份采样全文，及图/计划/日志。
- `hop_180844/`、`gen_181819/`、`early_182054/`、`traj_183036/`、`stoplock_184256/`、`seq_184512/`、`cancel_183916/`、`recover_183958/`、`stop_184034/`、`stop2_184136/`：失败/中间轮。只保留 `render.json` 与 `graph.log` 供复现定位，采样全文已按上级表读数归档后删除，避免把 2 MB 级过程快照堆进仓库。

删除的是本会话生成的未跟踪过程快照，不是已登记证据；成功轮的采样全文未删。
- `a2_190537/`：A 项完整绑定证据（goal_seq/四跳/位移/outcome/终点误差/final cmd 同一 JSON）。
- `localtask_201659/`：局部任务复跑（原子 goal_task，不经 BT/全局）；位移 1.158 m 但终点前锁存 E_LOCAL_SUPPORT，登记为部分通过。
- `farswap_191608/`：FAR 兼容替换尝试；图检查通过但运行被 FAR 的 scope=all 取消帧终止，作为契约冲突证据保留。
- `farswap2_193112/`：FAR 取消线分离后的复跑；roslaunch 停在 STATIC ENV PLANNING、BT 未启动，保留图/计划/日志作阻塞证据。
- `localE_atomic_092548/`：E 项独立局部任务首采（mission 203；窗口位移 0.58994 m、完成误差 0.235 m、Safety `stopped`）。无 `summary.json`（探针派生件当时未实现）。
- `localE_support_094141/`：E 项同场景**失败样本**（mission 208；运动到约 4.83 m 处 `E_LOCAL_SUPPORT` 锁存，无 `task_complete`）。保留为负控，未标 PASS。
- `localE_atomic_094331/`：E 项 L1 整改后复采（mission 209；`moved_during_task_m=0.42106`、`err_to_goal_m=0.23238`、`stop_status=stopped`；含 `summary.json` 与 `SHA256SUMS.txt`）。
