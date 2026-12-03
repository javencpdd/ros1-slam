# 由镜像安装到 /etc/profile.d/：让 docker exec 的登录 shell 也拿到同一套运行环境。
# 有统一入口就用它；容器没挂 docker/（如 roscore）时只补 ROS 基础环境，不引入安装依赖。
# ★ 不吞错：安装前缀无效时打印原因，但不阻断 shell（否则 exec 进不去，无法排查）。
if [ -f /opt/ros1-slam/docker/runtime_env.sh ]; then
    # shellcheck disable=SC1091
    source /opt/ros1-slam/docker/runtime_env.sh
    if ! ros1_runtime_env >/dev/null; then
        echo "[ros1-runtime] 运行环境加载失败（见上方原因）；当前 shell 未加载安装环境" >&2
    fi
else
    # shellcheck disable=SC1091
    source "/opt/ros/${ROS_DISTRO:-noetic}/setup.bash" 2>/dev/null || \
        echo "[ros1-runtime] 无法 source ROS 基础环境" >&2
fi
