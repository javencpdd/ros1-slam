# T-20261215-14 · FAR / Safety / OPN-03 三项裁定落册

> 卡片：`.ai/tasks/T-20261215-14.md`；交接 §6。按主理人 2026-12-15 口径落册（只闭合有边界的结果面，不扩功能、不进真机）；
> 不改判据/阈值/源码；真机/ARM 保持 NOT_RUN；只 commit 不 push。

## 0. 三项裁定结论

1. **FAR 跨层**：FAR 保持**实验后端**，不参与 Support 主线验收、不阻塞 R5-01；R5-01 不新增 FAR 主线能力声称。依据
   `note/架构/FAR后端评估_2026-11-25.md`（map 系相对 odom 抬升 1.05m/俯仰~12°导致地形悬空，Support 不依赖 z）；
   当前 P4 HDL 地图对齐（T-12：m1_world 同源对齐夹具 place 0.029–0.040m，但 normal/locloss 受 HDL 运动漂移阻塞）后
   可另案重评 FAR；本卡不启 FAR 在线消费者/不做新地形图。
2. **Safety 最终授权（仅仿真/安装态边界）**：候选源/唯一写者/hold/estop/失联/cancel 停止链已有仿真与安装态实读证据：
   `note/进度/00_专题/00_v9.1_R3-02_Safety授权链_2026-12-04.md`（六场景 hold/track/stop/health/oversize/permit_schema 6/6 rc0；
   完整 3D 候选流装配 `command_owners /cmd_vel=safety,/v8/local/cmd_vel_3d=local,/v8/mux/cmd_vel_arb=mux3d`；
   安装代际 8e501e59… 探针 assembly_passed=true），T-12 P4 locloss（formal gate 服务注入 enabled=False、stop 0.367s/
   coast 0.0221m、恢复 10s 无复动）与 cancel（zero 11.80s/5s 位移 0.0048m/replay PASS）同为仿真/安装态边界证据。
   **结论：仅闭合仿真/安装态安全链授权边界（候选源→唯一写者→hold/estop→失联/cancel 链证据在册）；真机最终授权仍
   `NOT_RUN`，不签真机许可、不扩大安全授权面。**
3. **OPN-03 在线 CAP**：保守维持**在线未授权**、**离线 CAP 已 PASS**；依据
   `note/进度/00_专题/00_v9.1_R3-04R_R3-05R_机器人与在线CAP_2026-12-06/README.md`（离线公共通行评估纯库
   `traversability.public` 12 项夹具已激活/PASS；在线消费者不存在、属 OPN-03 权限面）。本工作包不新建在线消费者、
   不把在线 CAP 写成 R5-01 通过项；后续另裁条件=新的主理人授权 + 在线输入/输出/消费者/部署形态/制动边界切片。
- **整体出口**：三项落册仅闭合待裁结果面，不改变 R5-01 出口「未达」；其他剩余项见 R5-01 结果矩阵/出口评估。
