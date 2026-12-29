# PCT 上游与适配记录

- 源码来自 [byangw/PCT_planner](https://github.com/byangw/PCT_planner/tree/35cd73fd82bcd51bc538429294af7646b2a09815)，归档 PAX 提交为 `35cd73fd82bcd51bc538429294af7646b2a09815`。SHA-256 为 `bc662bf661ff6b7c6609d1fe2a8c6cc07f0d3862930a6c3bd6543d7ae8ef0af4`。
- 上游署名为 Bowen Yang、Jie Cheng，2024 年。[LICENSE](https://github.com/byangw/PCT_planner/blob/35cd73fd82bcd51bc538429294af7646b2a09815/LICENSE) 为 GPL v2 文本，[NOTICE](https://github.com/byangw/PCT_planner/blob/35cd73fd82bcd51bc538429294af7646b2a09815/NOTICE) 指定 GPL v2 或后续版本，并列出第三方许可。补丁保留上游授权。外部构建保留原始署名、许可和第三方文件。ROS 适配包的许可声明不覆盖上游工程、补丁和 CUDA 依赖。
- 2026-12-30，`9747a304f0395860cc669bf37029d83573cbe7ec` 的 [support.patch](../../../../../../tooling/pct_native/support.patch) 修改上游 `planner/lib/src/a_star/a_star_search.{h,cc}`、`planner/lib/src/ele_planner/offline_ele_planner.h`、`planner/lib/src/ele_planner/python_interface.cc`。改动用于保留同一平面坐标的不同楼层、显式有向台阶连接和原始起点，禁止穿过被封闭的对角，传入展开预算并报告展开量。补丁只应用于外部构建副本。
- 同次提交的 `tooling/pct_native/worker.py` 调用上游 CuPy 断层和 C++ 规划器，`pct_native.py`、`pct_planner.py` 和 `pct_node.py` 负责进程、地图与路径契约。记录见[原生 PCT 交付](../../../../../../note/进度/00_专题/00_T-20261230-01_原生PCT/README.md)。本次未发布上游源码包、构建产物或第三方库。
