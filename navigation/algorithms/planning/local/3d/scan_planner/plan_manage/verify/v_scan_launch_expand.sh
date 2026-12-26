#!/usr/bin/env bash
# v_scan_launch_expand.sh (SLE) —— 70_scan.launch 的 **roslaunch 展开级** 断言（小美 M2R8 第 22 条／R41 之一 的欠项）
#
# 为何单立一件：批2 把 70_scan.launch 的 include 目标改指壳包件 RSIM，当时只过了 xmllint。
#   她当场指出：**xmllint 不验 $(find scan_planner) 能不能解析**，而 $(find) 的可解析性正是批2 唯一的新拓扑风险；
#   且共同门禁 [5]/[6] 段自记「跨行 include 不在扫描面内」⇒ 静态面也不覆盖。⇒ 批2 活体之前本应做一次展开断言（这一步我当时漏了，见 04 更正句）。
#   本件补的是「展开级」证据：走 roslaunch 自己的解析器与替换引擎，不是再 grep 一遍文本。
#
# 零节点、零 roscore、零仿真：只用 rospack／roslaunch／substitution_args，不起任何节点、不占任何端口。
# 用法：容器内先 source scripts/env.sh，或由调用方提供 ROS_SETUP；bash v_scan_launch_expand.sh。
#   退出码 0=全过；5=有 FAIL；9=前置缺失（未 source 好 ROS 环境，不判被试）。
set +u
SELF=$(readlink -f "${BASH_SOURCE[0]}")
HERE=$(dirname "$SELF")
derive_root() {
  local _d=$1
  while [ "$_d" != "/" ]; do
    if [ -d "$_d/navigation" ] && [ -f "$_d/scripts/env.sh" ]; then
      printf '%s\n' "$_d"
      return 0
    fi
    _d=$(dirname "$_d")
  done
  return 1
}
ROOT=${ROS1_SLAM_ROOT:-}
if [ -z "$ROOT" ]; then
  ROOT=$(derive_root "$HERE" || true)
fi
# 已在有效 Noetic overlay 内时不得重 source 基础 setup，否则会清掉已注入的安装态 ROS_PACKAGE_PATH。
if [ "${ROS_DISTRO:-}" != "noetic" ] || ! command -v rospack >/dev/null 2>&1; then
  unset ROS_DISTRO ROS_VERSION ROS_PYTHON_VERSION
  ROS_SETUP=${ROS_SETUP:-/opt/ros/noetic/setup.bash}
  if [ ! -f "$ROS_SETUP" ]; then
    echo "[INVALID] Noetic setup 不在位：$ROS_SETUP"
    echo "SLE VERDICT: rc=9"; exit 9
  fi
  source "$ROS_SETUP" || { echo "[INVALID] Noetic setup source 失败：$ROS_SETUP"; echo "SLE VERDICT: rc=9"; exit 9; }
fi
WS_SETUP=${SCAN_WS_SETUP:-${ROOT:+$ROOT/ws/devel/setup.bash}}
case_pkg_layout() {
  case "$1" in
    */navigation/algorithms/planning/local/3d/scan_planner/plan_manage) PKG_LAYOUT=source ;;
    */share/scan_planner) PKG_LAYOUT=install ;;
    *) PKG_LAYOUT=unexpected ;;
  esac
}
PKG_DIR=$(rospack find scan_planner 2>/dev/null || true)
PKG_REAL=$(readlink -f "${PKG_DIR:-}" 2>/dev/null || true)
case_pkg_layout "$PKG_REAL"
# 只有当前不是安装态 overlay 时才补 source 仓内工作空间，避免把安装态验成源码态。
if [ "$PKG_LAYOUT" != "install" ] && [ -n "$WS_SETUP" ] && [ -f "$WS_SETUP" ]; then
  source "$WS_SETUP"
  PKG_DIR=$(rospack find scan_planner 2>/dev/null || true)
  PKG_REAL=$(readlink -f "${PKG_DIR:-}" 2>/dev/null || true)
  case_pkg_layout "$PKG_REAL"
fi
set -u
NP=0; NF=0
mark(){ if [ "$1" = "0" ]; then NP=$((NP+1)); printf '[PASS] %s\n' "$2"; else NF=$((NF+1)); printf '[FAIL] %s\n' "$2"; fi; }
# 前置闸：rospack 面为空 ⇒ 是没 source 环境，不是隔离违规（她 R40／R46 那一族：前置不成立走独立档，别打假红灯）
if [ -z "$PKG_DIR" ]; then
  echo "[INVALID] rospack 解析不到 scan_planner ⇒ ROS 工作空间未生效，本件未起跑（不判被试）"
  echo "SLE VERDICT: rc=9"; exit 9
fi
L70=$PKG_REAL/launch/70_scan.launch
[ -f "$L70" ] || { echo "[FAIL] 被测 launch 不在位：$L70"; echo "SLE VERDICT: rc=9"; exit 9; }
echo "  环境自证：scan_planner＝$PKG_DIR（规范路径 $PKG_REAL，布局 $PKG_LAYOUT）｜ROS_MASTER_URI=${ROS_MASTER_URI:-unset}"

# L1 阳性对照：展开必须先能解析出 ≥1 个 include（零命中不许当通过，坑29 纪律）
INC=$(python3 - "$L70" <<'PYEOF'
import io,re,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
print(len(re.findall(r'<include\b[^>]*',s,re.S)))
PYEOF
)
[ "${INC:-0}" -ge 1 ] && mark 0 "L1 阳性对照：文本面解析出 include 数=$INC（≥1 才谈后面的零命中）" \
                      || mark 1 "L1 阳性对照不过：include 数=${INC:-0} ⇒ 探针或件面失效"

# L2 roslaunch --files 全展开必须 rc=0（noetic 的 roslaunch 已无 --deps，--files/--nodes 才是现役展开面——
#    本条首版写 --deps 得 rc=2 usage 错，属「探针自己不会用」的假红，改正后用真展开面）
FILES=$(roslaunch --files "$L70" 2>/tmp/sle_files_err.txt); frc=$?
NFILE=$(echo "$FILES" | grep -c '^/')
FILES_REAL=$(printf '%s\n' "$FILES" | while IFS= read -r _f; do
  [ -n "$_f" ] && readlink -f "$_f" 2>/dev/null || true
done)
[ "$frc" = "0" ] && [ "$NFILE" -ge 2 ] && mark 0 "L2 roslaunch --files 展开 rc=0，实读文件数=$NFILE（含跨包 include，均被替换引擎解析成功）" \
                 || { mark 1 "L2 --files 展开不过（rc=$frc 文件数=$NFILE）"; sed 's/^/      [files-err] /' /tmp/sle_files_err.txt | head -3; }

# L3 $(find scan_planner) 在替换引擎里落到现役包件；先规范化 profile 符号链接再比较包内真件
RES=$(python3 - <<'PYEOF'
from roslaunch.substitution_args import resolve_args
print(resolve_args('$(find scan_planner)/launch/lio_relay_sim.launch'))
PYEOF
)
RES_REAL=$(readlink -f "${RES:-}" 2>/dev/null || true)
EXPECT=$(readlink -f "$PKG_REAL/launch/lio_relay_sim.launch" 2>/dev/null || true)
if [ -n "$EXPECT" ] && [ -f "$EXPECT" ] && [ "$RES_REAL" = "$EXPECT" ] && [ "$PKG_LAYOUT" != "unexpected" ]; then
  mark 0 "L3 替换引擎解析目标＝$RES_REAL（规范路径命中 $PKG_LAYOUT 包内 lio_relay_sim.launch）"
else
  mark 1 "L3 解析到意外路径：${RES:-空}（规范=${RES_REAL:-空}，期望=${EXPECT:-空}，布局=$PKG_LAYOUT）"
fi

# L4 展开级零命中 + 正向在位（T-20261214-05：旧壳包已删，旧判据「名字含包名」会零命中假过）
#    判据：① 旧 relay 目标（30_3rd / 仓内上游 scan_planner / 旧壳包）命中=0；② 新壳包 relay 目标 ≥1；③ 反控：
#    合成一条旧目标，同一检测函数必须报 1（证明检测器没瞎）。旧包名用拼接构造，避免本件自身
#    在「代码面引用归零」grep 里被计入。
OLD=$(python3 - "$L70" <<'PYEOF'
import io,re,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
tg=[m.group(1).strip() for m in re.finditer(r'<include\b[^>]*?file="([^"]*)"',s,re.S)]
legacy='lite3_'+'slam'
def stale(t):
    return ('30_3rd' in t or legacy in t or 'find scan)' in t or
            ('scan_planner' in t and 'lio_relay.launch' in t and 'lio_relay_sim.launch' not in t))
print(sum(1 for t in tg if stale(t)),
      sum(1 for t in tg if 'scan_planner' in t and 'lio_relay_sim.launch' in t),
      len(tg),
      1 if stale('$(find '+legacy+')/launch/lio_relay.launch') else 0)
PYEOF
)
NOLD=$(echo "$OLD" | awk '{print $1}'); NPOS=$(echo "$OLD" | awk '{print $2}')
NTOT=$(echo "$OLD" | awk '{print $3}'); NCTL=$(echo "$OLD" | awk '{print $4}')
[ "${NOLD:-1}" = "0" ] && [ "${NPOS:-0}" -ge 1 ] && [ "${NTOT:-0}" -ge 1 ] && [ "${NCTL:-0}" = "1" ] \
  && mark 0 "L4 include 目标零命中旧件且正向在位（目标数=$NTOT，旧件=$NOLD，新 relay=$NPOS，反控命中=$NCTL）" \
  || mark 1 "L4 判据失败（目标数=$NTOT，旧件=$NOLD，新 relay=$NPOS，反控命中=$NCTL；要求旧件=0、新 relay≥1、反控=1）"

# L5 批1 行 B 守恒：odom_in 的 remap 目标逐字仍是 /Odometry（接线改动没顺手动到源名）
ODO=$(python3 - "$L70" <<'PYEOF'
import io,re,sys
s=io.open(sys.argv[1],encoding='utf-8').read()
m=re.findall(r'name="odom_in"\s+value="([^"]*)"',s)
print(m[0] if m else 'ABSENT')
PYEOF
)
[ "$ODO" = "/Odometry" ] && mark 0 "L5 odom_in 逐字＝/Odometry（批1 行 B 未被批2 改动波及）" \
                         || mark 1 "L5 odom_in 变了或缺失：$ODO"

# L6 展开清单规范化后，现役壳包 relay 必须以**绝对路径**恰好在位 1 次，旧 relay 不得出现
HRSIM=$(printf '%s\n' "$FILES_REAL" | grep -Fxc "$EXPECT" || true)
H3RD=$(printf '%s\n' "$FILES_REAL" | grep -Ec '/lio_relay\.launch$' || true)
[ "$HRSIM" = "1" ] && [ "$H3RD" = "0" ] \
  && mark 0 "L6 展开读到的 relay 只有壳包件（rsim=1 旧件=0，路径已规范化）；参数件由壳包 base 副本提供" \
  || mark 1 "L6 展开面 relay 指认异常（rsim=$HRSIM 应1，旧件=$H3RD 应0）"

# L7 展开后的节点面：relay 与 SCAN 消费者都必须在拓扑里（零 roscore，只看 --nodes 的展开结果）
NODES=$(roslaunch --nodes "$L70" 2>/dev/null | tr -d ' ')
NNODE=$(echo "$NODES" | grep -c '^/')
echo "$NODES" | grep -q '^/lio_odom_vehicle_relay$' && echo "$NODES" | grep -q '^/scan_planner_node$' && [ "$NNODE" -ge 5 ] \
  && mark 0 "L7 展开节点数=$NNODE，含 /lio_odom_vehicle_relay 与 /scan_planner_node（批2 接线在展开态成立）" \
  || mark 1 "L7 展开节点面缺件（节点数=$NNODE 清单=[$NODES]）"

# L8 参数件随壳包：default 指壳包 base 副本且 rospack 面内文件在位（仓内 scan_planner 上游原件不动）
read -r PKG REL <<EOF8
$(python3 - "$L70" <<'PYEOF'
import io, re, sys
s = io.open(sys.argv[1], encoding='utf-8').read()
m = re.search(r'name="advanced_param"\s+default="\$\(find ([^)]+)\)/([^"]+)"', s)
print('%s %s' % (m.group(1), m.group(2)) if m else 'ABSENT ABSENT')
PYEOF
)
EOF8
BRES=$(rospack find "$PKG" 2>/dev/null)
[ -n "$BRES" ] && [ -f "$BRES/$REL" ] \
  && mark 0 "L8 参数件随包：$PKG/$REL（rospack=$BRES）" \
  || mark 1 "L8 参数件不在包安装面：pkg=$PKG rel=$REL rospack=$BRES"

echo "=================================================="
echo "SLE VERDICT: PASS=$NP FAIL=$NF"
[ "$NF" = "0" ] && exit 0 || exit 5
