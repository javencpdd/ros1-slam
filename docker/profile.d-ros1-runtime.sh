# 由镜像安装到 /etc/profile.d/：让 docker exec 的登录 shell 也拿到同一套运行环境。
# 有统一入口就用它；容器没挂 docker/（如 roscore）时只补 ROS 基础环境，不引入安装依赖。
if [ -f /opt/ros1-slam/docker/runtime_env.sh ]; then
    # shellcheck disable=SC1091
    source /opt/ros1-slam/docker/runtime_env.sh && ros1_runtime_env >/dev/null 2>&1 || true
else
    # shellcheck disable=SC1091
    source "/opt/ros/${ROS_DISTRO:-noetic}/setup.bash" 2>/dev/null || true
fi
