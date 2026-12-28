# registry/data/manifests —— registry 服务的默认组件清单

> 最新更新时间：2026-12-28 CST。v10 A2 的算法声明随各自的 Catkin 包安装。此目录里指向算法包的相对链接保留原 ID 与读取路径，安装时展开为普通文件。公共目录生成和离线验证见[回放说明](../../../../../../tests/replay/components/README.md)。

**这里不是运行装配的真源。** 运行装配读的是
[`framework/fixtures/manifests/`](../../../framework/fixtures/manifests/README.md)（55 件：53 件 `nav.fw.*` 与 2 件其他 `nav.*`）。

## 这个目录是什么

13 件 `nav.*` 领域组件的 manifest（**2026-11-18 起统一为 v3**），同时服务三个用途：

1. **registry 服务/CLI 的默认目录**——`registry/registry_service.py` 的 `--directory` 默认值即此处；
2. **registry 层测试的夹具**——`test_registry.py` 的 `load_dir`、`test_manifest_versions.py` 的
   `V1`、`test_orchestrator.py`、`adapters/test_*.py`、`composer/test_composer.py`；
3. **regression 的组件来源**——`regression/regression.py` 的 `MDIR`。

## 与 framework 侧的关系

两个读取入口有部分重叠。

| | 本目录 | framework/fixtures/manifests |
|---|---|---|
| id 前缀 | `nav.*` | `nav.fw.*` |
| 件数 | 13 | 55（53 `nav.fw.*` + 2 其他 `nav.*`） |
| 消费方 | registry 服务、registry 层测试 | `app_runner.py` 等运行装配路径 |
| schema | v3 | v3 |

现读 id 交集为 4 件：`nav.fw.carrier`、`nav.fw.global3d_topic`、`nav.fw.local_native`、`nav.fw.map_file`。
`test_registry.py::test_cross_catalog_only_shares_carrier_and_versions_agree`
把这条关系锁住了：交集清单不得自行变化，且交集内同一 id 的 `schema_version` 必须两侧相同。

## 改这里的注意事项

- **不要**把这 13 件当"样例数据"整目录删除——`runtime.py` 与 `regression.py` 会在默认路径下读它。
- 已迁移的算法在包内 `components/` 修改。其余交集仍需核对两侧版本。
- 目录名里的 `data` 指"服务数据"，不表示"可丢弃的临时数据"。
