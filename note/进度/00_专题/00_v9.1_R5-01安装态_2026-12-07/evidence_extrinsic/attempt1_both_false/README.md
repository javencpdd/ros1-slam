# T-63 attempt1（无效，保留原件）

- 缺陷：注入的 `mapping/extrinsic_est_en` 位于 m2_mapping.launch 的
  `sim_extrinsic_zero` 条件参数（默认 true → 该参数=false）之前，被后者覆盖；
  A=1/B=0 两臂实际均 false（`ext_param.txt` 全 `ext_est_global=false`）。
- 处理：把注入移到 launch 末尾后重跑（attempt2 为正式证据）。
  六跑原件压缩于 `attempt1_raw.tar.gz`；驱动日志同目录。不作为 A/B 结论依据。
