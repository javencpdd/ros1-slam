# navigation/interfaces（R1-02 最小独立契约）

> 纯 JSON Schema + stdlib 校验器；**不 import ROS、不依赖平台源码路径**。
> 契约语义见 [docs/contracts](../../../../docs/contracts/README.md)；本包是 R1-02 的最小可安装载体。

## 安装与自检

```bash
python3 -m pip install ./ws/src/navigation/interfaces
python3 -m unittest discover -s ws/src/navigation/interfaces/tests -v
```

独立 venv 验证（不加载 ROS）：

```bash
python3 -m venv /tmp/ni_venv
/tmp/ni_venv/bin/pip install ./ws/src/navigation/interfaces
/tmp/ni_venv/bin/python -c "import navigation_interfaces as ni; print(sorted(ni.SCHEMAS))"
```

## 内容

| 路径 | 作用 |
|---|---|
| `navigation_interfaces/validator.py` | mini JSON-Schema 子集 + 跨字段语义检查（stdlib） |
| `navigation_interfaces/schema/` | 现有 9 个 schema 的独立副本（manifest/robot/map/map_delta/task 等） |
| `navigation_interfaces/type_registry.json` | 轻量类型清单：type_id/版本/schema hash/ROS type/MD5/生产者消费者（随包安装） |
| `tests/test_standalone.py` | 无 ROS 导入、合法/非法输入、registry hash 自检 |

## 消费者

- `ws/src/80_algorithm/v8_algorithm/representation/map_service.py` 已改为 `import navigation_interfaces.validator as contract`，不再插入 `v8_platform/contracts` 源码路径。
- 旧入口 `ws/src/90_platform/v8_platform/contracts/validate.py` 变为薄转发，保留原 API/CLI；旧调用方零改动。

## 边界

- 本包只承载公共 schema 与校验；不实现算法、不建运行时注册中心、不依赖 ROS。
- 新 wire 类型（TaskRequest/GlobalRoute 等）随 R2 增量登记；当前 registry 先覆盖现有 schema 与 SupportMap/MapDelta 的 ROS MD5。
- 旧 schema 文件仍在 `v8_platform/contracts/schema/` 保留为兼容快照；新包是契约真身，旧入口转发到新包。
