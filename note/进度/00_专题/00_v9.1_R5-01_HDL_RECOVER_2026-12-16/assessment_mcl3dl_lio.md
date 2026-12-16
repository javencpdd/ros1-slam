# T-20261216-03 附带评估：mcl_3dl 第二 opinion 与 LIO 相对定位源

> 本文件只记录可行性与边界评估，不包含代码改动，也不把未实施项写入本轮验收。
> 本轮实际落地仅用户口径的 ①：现有 `hdl_global_localization` + 打开 IMU 预测救回 HDL 本链。

## 1. 结论摘要

- **② mcl_3dl**：当前仓与第三方归档中都没有 `mcl_3dl`（`git ls-files | grep -i mcl` 为空；
  `/home/jack/ros1-slam-archive/third_party/navigation/vendored/20_localization/` 仅有
  `fast_gicp/hdl_global_localization/hdl_localization/ndt_omp`）。把它作为并存第二 opinion 需要
  另开卡：引入外部源码（A6 单向）、x86/ARM 构建闭包、3D 地图/似然场口径对齐、TF/话题与健康契约、
  与 HDL 的仲裁/回退判据、CPU 预算与可重复性验收。建议在 HDL 本链恢复并有稳定基线后再做，
  角色限定为第二 opinion/异常交叉核对，不替换主定位，不在本轮宣称可用。
- **③ LIO 当相对定位源补漂移**：可行，但需要在 `nav_platform` 定位适配层做“绝对地图定位 + LIO
  相对增量”分离；现状没有现成的相对增量融合/漂移补偿路径，不能直接把 LIO 的里程计位姿冒充
  地图定位。

## 2. mcl_3dl 现状扫描

- 仓内检索：无 `mcl_3dl` 包、launch、配置或依赖声明。
- 第三方归档：`vendored/20_localization` 只有 `fast_gicp`、`hdl_global_localization`、
  `hdl_localization`、`ndt_omp`；`vendored/10_slam` 只余说明。
- 当前定位主链：
  - `navigation/algorithms/localization/localization/launch/hdl_localization.launch`（本轮改造：
    原生 HDL + IMU 预测 + 显式 BBS 参数）；
  - `hdl_global_localization` 作为全局重定位服务（`/relocalize`）；
  - `navigation/platform/nav_platform/framework/nodes/localization_node.py` 负责把定位源折算到
    `/nav/local/pose` 与状态/健康面。
- 若另卡接入 `mcl_3dl`：
  1. 外部源须按 A6 单向只读引入到 `/home/jack/ros1-slam-archive/third_party/navigation` 或受管
     vendored 面，登记来源/版本/许可证，不改上游源码；
  2. 地图口径：mcl_3dl 使用 3D 点云似然场，需与本轮 `m1_world` 对齐地图夹具/资源治理一致，
     不能复制一次性采集产物进 `data/maps` 正式面；
  3. 接口：位姿假设/协方差、TF 边、`/nav/local/loc_converged`/`loc_quality` 与 fail-closed
     契约必须与现有 `localization_node.py` 对齐；输出需要标注来源，不混入 HDL 结论；
  4. 仲裁：作为第二 opinion 只做一致性核对/异常告警或明确授权的切换条件，不自动替换主定位；
     真机/ARM 继续 NOT_RUN；
  5. 工作量：至少一个独立卡（引入+构建+仿真夹具+回归+独立 L1），本轮作用域与非目标不做。

## 3. LIO 相对定位源的现状与设计边界

- 代码事实（只读核对）：
  - `localization_node.py:2-13` 定义源：`sim_gt`（显式夹具）、`faster_lio`（`/Odometry`）、
    `ndt`（monitor-only，不导航）；说明 `faster_lio` 经 T1 anchor + T2 变换到 map 系。
  - `localization_node.py:203-275`：`resolve_source` 默认 `faster_lio`；`lio_topic=/Odometry`；
    `lio_to_map` 对非 `sim_gt` 源做刚体变换；`source_id` 仅作对外标签（HDL 图复用同一适配路径
    但声明 `source_id=hdl`）。
  - `localization_node.py:443-460`：`faster_lio`/HDL 走 `Odometry` 回调，`ndt` 走 `PoseStamped`。
  - 仓内未发现把 LIO 相对增量与地图定位（HDL）做融合、漂移残差监控或协方差加权的实现。
- 现状风险：把 `source=faster_lio` 直接当导航源，只是把 LIO 位姿乘固定 T1 anchor 后当 map 位姿
  发布，LIO 累积漂移仍原样存在；这就是用户口径里“冒充地图定位”，本轮不采用、不宣称。
- 可行的后续方案（另卡实施/验收）：
  1. **契约拆分**：绝对地图定位源（HDL/scan match）与相对里程计源（LIO）使用不同来源字段/
     话题/状态：相对源不直接发布 map 系 `/nav/local/pose` 作为已收敛地图定位；状态面显式标
     `frame`/`absolute=false`（或独立相对契约），保持 `navigation_allowed` 仅对绝对源为真。
  2. **漂移补偿**：用绝对定位（HDL）在扫描匹配时校正 map←odom 位姿；扫描间用 LIO 的短时相对
     增量/速度做预测或里程计约束；监控两者增量差与协方差，失配超限只影响健康/质量与重定位触发。
  3. **健康与安全**：绝对定位断流/发散仍由现有 `/hdl_gate`、`loc_converged`/`loc_quality`
     与 Safety 链 fail-closed；LIO 不能把绝对健康置真；保留 `locloss` 注入与取消回放判据。
  4. **验收**：单独卡在仿真 `m1_world` 夹具上做单变量 A/B（仅 LIO、仅 HDL、HDL+LIO 增量）、
     漂移/断流/取消/重定位回归；真机/ARM NOT_RUN，需新授权才进入真机。

## 4. 本轮边界

- 已完成：① HDL 本链修复与验证（见 `README.md` 与 `experiments/`、`installed/`、`p4/`）。
- 未做（不宣称）：`mcl_3dl` 接入与任何 LIO 相对融合代码；均需另起任务卡与独立验收。
