# L1 复核 · R5-01 运行级 · 3bd9af9f

- 被审提交：`3bd9af9f751ee405afabd4bdcc051b9b3bf4ed8c`
  （feat(R5-01): M2 四工况在安装产物上全 PASS，运行身份落安装树）。
- 审验方式：独立 L1 子代理、只读复核，2026-12-07；主代理未参与判断。
- 结论：**PASS（无阻断；P4/Stage A/G5 为已登记阻塞，与卡范围一致）**

## 清单与证据

1. **变更面 PASS**：82 文件，仅 `m2_loop_runner.sh` + note 文档/证据；runner 只加安装路径
   选择与 `runtime_identity.txt`，`TOL=0.15` 等判据未动；提交读数与证据逐字相符。
2. **四工况 PASS**：`runtime2/{normal,obstacle,cancel,locloss}` 均 `ok=true`：
   normal gt 0.0061 m、停稳/cmd 0；obstacle 真实输入+零穿透+清障后不动；
   cancel ACK 0.061 s、200 采样 0 非零、重放 0 位移、新任务 0.4418 m；
   locloss 1 s 归零、5 s 持续零、恢复 10 s 不复动。
3. **运行身份 PASS**：7 包 rospack 全落 install；local/global/mux/mapping/sim_adapter/
   gate_relay/localization_source/gz world 均 install；runtime2 的 app_runner 与
   sensor launch 仍 repo（文档 §1 明示）；runtime3b normal / runtime3c cancel 的
   app_runner 与 lite3_bringup launch 均 install 且 `ok=true`。
4. **运行器 PASS**：`--product` 下优先 install 的 app_runner 与 launch；结束时落
   `runtime_identity.txt`；未改判据。
5. **诚实性 PASS**：RUNTIME_INSTALL §3 明示 p4_judge 仅历史根冒烟、安装态
   P4/Stage A/G5/独立多层未跑，列三条阻塞与出口；§2 记录 runtime3b 中间 cancel
   失败（`ok=false`）并声明不计入通过串。
6. **文档 PASS**：MATRIX §5 指向 RUNTIME_INSTALL；docs 548≠537、lint 36 为既有基线。
7. **工作区 PASS**：`git status` 空（复核未写）。

## 非阻断

- obstacle/locloss 未用 install app_runner 复跑，四工况驱动身份不完全一致（文档已承认）。
- 复核机不可达 `/opt/ros1-slam` 安装树，路径判定依据证据内 identity 文件。

**L1 判定：PASS。**