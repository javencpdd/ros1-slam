"""Contracts：公共契约校验的正式入口（真身在 navigation_interfaces）。

生产环境一律消费已安装的 navigation_interfaces；不再回退到仓库内源码搜索，
「没装」必须显式失败，不能伪装成可用。
"""
