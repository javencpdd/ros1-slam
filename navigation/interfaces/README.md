# navigation/interfaces（R1-02 最小独立契约）

> 纯 JSON Schema + stdlib 校验器；**不 import ROS、不依赖平台源码路径**。
> 契约语义见 [公共接口契约](../../docs/contracts/README.md)；本包是 R1-02 的最小可安装载体。
> catkin 消息载体 `nav_msgs_ext`（R3-06E 自 `ws/src/90_platform/v8_msgs` 迁入并按正式名接入）与本纯 Python 契约包共存；消息仅由 catkin 构建，不改变 stdlib 自检路径。

## 安装与自检

```bash
python3 -m pip install ./navigation/interfaces
python3 -m unittest discover -s navigation/interfaces/tests -v
```

独立 venv 验证（不加载 ROS）：

```bash
python3 -m venv /tmp/ni_venv
/tmp/ni_venv/bin/pip install ./navigation/interfaces
/tmp/ni_venv/bin/python -c "import navigation_interfaces as ni; print(sorted(ni.SCHEMAS))"
```

## 内容

| 路径 | 作用 |
|---|---|
| `navigation_interfaces/validator.py` | mini JSON-Schema 子集 + 跨字段语义检查（stdlib） |
| `navigation_interfaces/schema/` | 公共 JSON Schema（组件清单、机器人、地图、任务、规划参考与安全等） |
| `navigation_interfaces/type_registry.json` | 轻量类型清单：type_id/版本/schema hash/ROS type/MD5/生产者消费者（随包安装） |
| `tests/test_standalone.py` | 无 ROS 导入、合法/非法输入、registry hash 自检 |
| `msg/`、`CMakeLists.txt`、`package.xml` | catkin 包 `nav_msgs_ext`：SupportMap/MapDelta 等 5 个 ROS1 消息（R3-06E 迁入并更名） |

## 消费者

- `ws/src/80_algorithm/v8_algorithm/representation/map_service.py` 已改为 `import navigation_interfaces.validator as contract`，不再插入 `nav_platform/contracts` 源码路径。
- 旧入口 `navigation/platform/nav_platform/contracts/validate.py` 变为薄转发，保留原 API/CLI；旧调用方零改动。

## 边界

- 本包只承载公共 schema 与校验；不实现算法、不建运行时注册中心、不依赖 ROS。
- 新 wire 类型（TaskRequest/GlobalRoute 等）随 R2 增量登记；当前 registry 先覆盖现有 schema 与 SupportMap/MapDelta 的 ROS MD5。
- 旧 schema 文件仍在 `nav_platform/contracts/schema/` 保留为兼容快照；新包是契约真身，旧入口转发到新包。
