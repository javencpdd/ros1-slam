"""包资源定位：manifest、graph、fixture、launch 等非 Python 资源的唯一入口。

源码树与安装态两种布局都用同一判据：
  1) 已安装：rospkg 解析到的包目录（<install>/share/nav_platform）；
  2) 源码树：本文件上跳两级（src/nav_platform → nav_platform）。
不按固定层数猜仓根，也不读环境变量以外的东西。
"""
from pathlib import Path


def package_root():
    try:
        import rospkg

        path = rospkg.RosPack().get_path("nav_platform")
        if path:
            return Path(path)
    except Exception:
        pass
    return Path(__file__).resolve().parents[2]


def fixtures_dir(*parts):
    return package_root().joinpath("framework", "fixtures", *parts)


def configs_dir(*parts):
    return package_root().joinpath("configs", *parts)
