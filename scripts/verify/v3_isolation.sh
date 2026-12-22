#!/usr/bin/env bash
# ── --selftest（R235 新入，依据＝主理人裁「覆盖性统一＝只补 ISO＋GTC」；T-20261215-11 重基 canonical 布局）──
# 做法照 GTC 的在册先例 --negctl：拿本体的临时副本改路径来注入，在册判据一行不动（十项判据＝判据面，施工侧不自改）。
# 十例每例都必须能单独失败；且副本基线（未注入）必须先证明是绿的（基线不绿即 exit 9）。
if [ "${1:-}" = "--selftest" ]; then
  SELF=$(readlink -f "${BASH_SOURCE[0]}")
  W=$(mktemp -d /tmp/iso_selftest.XXXXXX)
  mkdir -p "$W/subprojects/simulation/ws/src/gazebo_sim/launch" \
           "$W/navigation/algorithms/planning/scan_planner/launch" \
           "$W/navigation/robots/bringup/launch" \
           "$W/navigation/algorithms/perception" \
           "$W/pkgs/iso10_fake" "$W/subprojects/simulation/ws/src/iso10_pkg" \
           "$W/subprojects/simulation/ws/devel/lib" "$W/bin"
  printf '<package><name>gazebo_sim</name></package>\n' > "$W/subprojects/simulation/ws/src/gazebo_sim/package.xml"
  printf '<package><name>scan_planner</name></package>\n' > "$W/navigation/algorithms/planning/scan_planner/package.xml"
  printf '<package><name>bringup</name></package>\n' > "$W/navigation/robots/bringup/package.xml"
  echo clean > "$W/subprojects/simulation/ws/src/gazebo_sim/launch/ok.launch"
  : > "$W/pkgs/iso10_fake/__init__.py"
  X=$(mktemp -d /tmp/iso_outside.XXXXXX); mkdir -p "$X/pkgs/iso10_bad"; : > "$X/pkgs/iso10_bad/__init__.py"
  : > "$W/.bashrc"
  cat > "$W/bin/df" <<'DF'
#!/usr/bin/env bash
printf 'Filesystem 1G-blocks Used Available Use%% Mounted\nfixture 100G 1G 99G 1%% /\n'
DF
  chmod 700 "$W/bin/df"
  COPY="$W/iso_copy.sh"
  STUB="$W/subprojects/simulation/ws/src/iso10_pkg"
  sed -e "s|rospack find \"\$p\"|echo \"$STUB\"|g" -e "s|rospack list|echo iso10_pkg $STUB|g" "$SELF" > "$COPY"
  bash -n "$COPY" || { echo "前置不成立：副本语法不过"; rm -rf "$W" "$X"; exit 9; }
  grep -q "echo \"$STUB\" 2>/dev/null" "$COPY" || { echo "前置不成立：副本里 [4] 的替换没生效（仍走 rospack）"; rm -rf "$W" "$X"; exit 9; }
  grep -q "echo iso10_pkg $STUB 2>/dev/null" "$COPY" || { echo "前置不成立：副本里 [10] 的 rospack list 替换没生效"; rm -rf "$W" "$X"; exit 9; }
  [ -f /opt/ros/noetic/setup.bash ] && { set +u; . /opt/ros/noetic/setup.bash; set -u; }
  SP_RPP="$W/subprojects/simulation/ws/src:$W/navigation:/opt/ros/noetic/share"
  SP_PYP="$W/pkgs:/opt/ros/noetic/lib/python3/dist-packages"
  SP_LD="$W/subprojects/simulation/ws/devel/lib:/opt/ros/noetic/lib"
  SP_CM="$W/subprojects/simulation/ws/devel:/opt/ros/noetic"
  NPASS=0; NTOT=0
  runit() { ( export PATH="$W/bin:$PATH" ROS_PACKAGE_PATH="${1:-$SP_RPP}" PYTHONPATH="${2:-$SP_PYP}" \
                    LD_LIBRARY_PATH="$SP_LD" CMAKE_PREFIX_PATH="$SP_CM" \
                    ISO10_MODULES="${3:-iso10_fake}" ISO_ALLOW="$W:/opt/ros/noetic:/usr" \
                    ISO_ROOT="$W" ISO_HOME="$W"
              bash "$COPY" >/tmp/iso_st.out 2>&1; echo $? ); }
  expect() {
    NTOT=$((NTOT+1)); HIT=""
    if [ "$2" = "放" ]; then GOOD=$([ "$4" = "0" ] && echo 1 || echo 0)
    else
      GOOD=$([ "$4" != "0" ] && echo 1 || echo 0)
      if [ -n "${5:-}" ]; then
        if grep -qF "$5" /tmp/iso_st.out; then HIT="｜指认＝命中「$5」"; else GOOD=0; HIT="｜指认＝**未命中**（红非该项报出，本例不作数）"; fi
      fi
    fi
    [ "$GOOD" = "1" ] && NPASS=$((NPASS+1))
    echo "[$([ \"$GOOD\" = \"1\" ] && echo PASS || echo FAIL)] $1 $3（期望 $2／rc$([ \"$2\" = \"放\" ] && echo =0 || echo ≠0)，实得 rc=$4）$HIT"
  }
  R0=$(runit)
  if [ "$R0" != "0" ]; then
    echo "[FAIL] T0 未变异副本基线就不绿（rc=$R0）⇒ 沙箱前置不成立，**下面所有例都不作数**"; sed -n '1,12p' /tmp/iso_st.out | sed 's/^/    ／/'; rm -rf "$W" "$X"; exit 9
  fi
  expect T0 放 "未变异副本必须全绿（红只能来自注入，不能来自沙箱本身）" "$R0"
  echo '/home/ysc/lite_cog 硬编码' > "$W/subprojects/simulation/ws/src/gazebo_sim/launch/bad.launch"
  expect T1a 拦 "壳包注入 /home/ysc 硬编码 ⇒ [2] 与 [8] 必须红" "$(runit)"
  rm -f "$W/subprojects/simulation/ws/src/gazebo_sim/launch/bad.launch"
  expect T1b 放 "撤掉注入必须回绿（否则 T1a 的红可能来自别的因素）" "$(runit)"
  printf '<launch><include file="$(find scan_planner)" /></launch>\n' > "$W/subprojects/simulation/ws/src/gazebo_sim/launch/i.launch"
  expect T2 拦 "平级 canonical 模块互 include ⇒ [5] 必须红" "$(runit)"
  rm -f "$W/subprojects/simulation/ws/src/gazebo_sim/launch/i.launch"
  printf '<launch><include file="$(find scan_planner)" /></launch>\n' > "$W/navigation/robots/bringup/launch/t.launch"
  expect T2b 放 "TOP 编排层（bringup）include 必须仍被豁免（P7 裁决在位；误删豁免即红）" "$(runit)"
  rm -f "$W/navigation/robots/bringup/launch/t.launch"
  echo 'int main(){return 0;}' > "$W/navigation/algorithms/planning/alg.cpp"
  expect T3 拦 "navigation/algorithms/planning 壳包混进 .cpp ⇒ [9] 必须红" "$(runit)"
  rm -f "$W/navigation/algorithms/planning/alg.cpp"
  expect T4 拦 "ROS_PACKAGE_PATH 混入 /home/ysc ⇒ [1] 必须红" "$(runit "$SP_RPP:/home/ysc/fake")"
  expect T5 拦 "PYTHONPATH 混入白名单外段 ⇒ [10] 必须红" "$(runit "$SP_RPP" "$W/pkgs:/home/ysc/evil/dist-packages")" "越界=1"
  expect T5b 放 "撤掉该段必须回绿（证明 T5 的红来自注入而非沙箱本身）" "$(runit)"
  expect T6 拦 "import 来源落在白名单外（沙箱外模块）⇒ [10] 的 import 支路必须红" "$(runit "$SP_RPP" "$X/pkgs" "iso10_bad")" "⇒ 越界｜运行账户="
  echo "ISOLATION SELFTEST VERDICT: PASS=$NPASS/$NTOT（十例：T0 基线／T1a-b 注入与撤除／T2 互 include／T2b 豁免／T3 算法源码／T4 混装／T5-b [10] 变量段拦与撤／T6 [10] import 来源拦）"
  rm -rf "$W" "$X"
  [ "$NPASS" = "$NTOT" ] && exit 0 || exit 9
fi
FAIL=0
TMP=$(mktemp)
say() { echo "$1"; }
ISO_ROOT="${ISO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
ISO_HOME="${ISO_HOME:-/home/ros1-slam}"
NAV_SRC="$ISO_ROOT/navigation"
SIM_SRC="$ISO_ROOT/subprojects/simulation/ws/src"
CONSOLE_SRC="$ISO_ROOT/subprojects/console"
ROOTS=()
for _r in "$NAV_SRC" "$SIM_SRC" "$CONSOLE_SRC"; do [ -d "$_r" ] && ROOTS+=("$_r"); done
for _r in "$NAV_SRC" "$SIM_SRC"; do [ -d "$_r" ] || { echo "  缺 canonical 源根: $_r"; FAIL=1; }; done
say "[1] ROS_PACKAGE_PATH 中是否含 /home/ysc"
echo "$ROS_PACKAGE_PATH" | tr ':' '\n' | grep -q "/home/ysc" && { echo "  违规"; FAIL=1; }
say "[2] 自研 canonical 源根中是否含 /home/ysc"
if [ "${#ROOTS[@]}" -gt 0 ]; then grep -rln "/home/ysc" "${ROOTS[@]}" 2>/dev/null && FAIL=1; fi
say "[3] .bashrc 是否 source 了其他 devel"
grep -qn "lite_cog\|/home/ysc" "$ISO_HOME/.bashrc" 2>/dev/null && { echo "  违规"; FAIL=1; }
say "[4] rospack 解析路径是否都在仓根（teb 例外：系统包）"
for p in faster_lio hdl_localization bringup navigation_safety; do
  found=$(rospack find "$p" 2>/dev/null)
  case "$found" in
    /home/ros1-slam/*|"$ISO_ROOT"/*) : ;;
    *) echo "  BAD: $p -> ${found:-<未解析>}"; FAIL=1 ;;
  esac
done
say "[5] ★ 平级 canonical 模块间是否互相 include launch（20 号 K3；T-20261215-11 重基 canonical 包名）—— P7 修订：豁免 bringup（TOP 编排层 = include 合法主体）；K3 语义 = 平级模块禁互 include；只匹配 <include file=\"\$(find <pkg>)\" 形态；已知局限：跨行 <include\\n file=...> 不在扫描面内"
PEER_PKGS="bringup calibration drivers description gazebo_sim global_planning global_far local_planning scan_planner localization perception tracking task_tools simulation"
PEER_RE=$(echo "$PEER_PKGS" | tr ' ' '|')
: > "$TMP"
for root in "$NAV_SRC" "$SIM_SRC"; do
  [ -d "$root" ] || continue
  while IFS= read -r pxml; do
    pdir=$(dirname "$pxml")
    pname=$(sed -n 's:.*<name>\([^<]*\)</name>.*:\1:p' "$pxml" 2>/dev/null | head -1 | tr -d ' ')
    case " $PEER_PKGS " in *" $pname "*) : ;; *) continue ;; esac
    [ "$pname" = "bringup" ] && continue
    [ -d "$pdir/launch" ] || continue
    for L in "$pdir"/launch/*.launch; do
      [ -e "$L" ] || continue
      grep -oE '<include[^>]*file="\$\(find ('"$PEER_RE"')\)' "$L" 2>/dev/null | sed 's/.*find //;s/)//' | sort -u | \
      while read -r n; do [ -n "$n" ] && [ "$n" != "$pname" ] && echo "$L -> $n" >> "$TMP"; done
    done
  done < <(find "$root" -name package.xml -type f 2>/dev/null)
done
[ -s "$TMP" ] && { cat "$TMP"; FAIL=1; }
say "[6] ★ 是否有人绕过 M6 直写 /cmd_vel（20 号 K2；navigation_safety 与 cmd_vel_raw 豁免；T-20261217-05 内迁 SCAN 上游原件目录豁免，壳包 scan 仍在扫描面）"
if [ "${#ROOTS[@]}" -gt 0 ]; then
  find "${ROOTS[@]}" -path "$NAV_SRC/algorithms/planning/local/3d/scan_planner" -prune -o -name '*.launch' -type f -print0 2>/dev/null | xargs -0 -r grep -n "cmd_vel" 2>/dev/null \
    | grep -v "navigation_safety" | grep -v "cmd_vel_raw" > "$TMP" || true
else : > "$TMP"; fi
[ -s "$TMP" ] && { cat "$TMP"; FAIL=1; }
say "[7] 磁盘余量 ≥ 15 GB（19 号反判据④）"
AVAIL=$(df -BG "$ISO_ROOT" | awk 'NR==2{gsub("G","",$4); print $4}')
[ "${AVAIL:-0}" -lt 15 ] && { echo "  仅剩 ${AVAIL:-?}G"; FAIL=1; }
say "[8] ★★ canonical 源根扫描 /home/ysc 硬编码（v3 新增：覆盖全部自研/第三方源，补 V2 盲区）"
if [ "${#ROOTS[@]}" -gt 0 ]; then grep -rln "/home/ysc" "${ROOTS[@]}" 2>/dev/null && FAIL=1; fi
say "[9] ★★ navigation/algorithms/planning 壳包禁算法源码（v4 新增，N2/§2.6 硬规则 b：policy 层零 .cpp/.cc/.h；T-20261215-11 重基 canonical；T-20261217-05 内迁 SCAN 上游例外）"
if [ -e "$ISO_ROOT/ws/src/40_navigation" ]; then echo "  legacy ws/src/40_navigation present"; FAIL=1; fi
HITS=$(find "$NAV_SRC/algorithms/planning" \( -path "$NAV_SRC/algorithms/planning/global/3d/far_planner" -o -path "$NAV_SRC/algorithms/planning/local/3d/scan_planner" \) -prune -o \( -name "*.cpp" -o -name "*.cc" -o -name "*.h" \) -print 2>/dev/null)
[ -n "$HITS" ] && { echo "  命中算法源码文件："; echo "$HITS"; FAIL=1; }
say "[10] ★★ 全变量与库解析来源核对（v5.3 §0.8 收编 A34③乙 ⇒ 待办 #121；四变量**全表逐段**＋rospack 全量＋python import 来源）"
ISO_ROOT="${ISO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
ISO_ALLOW="${ISO_ALLOW:-$ISO_ROOT:/opt/ros/noetic:/usr:/opt/3rdparty:/etc}"
IFS=':' read -ra ISO_ALLOW_ARR <<< "$ISO_ALLOW"
in_allow() {
  local s="${1%/}" p
  case "$s" in /*) : ;; *) return 1 ;; esac
  for p in "${ISO_ALLOW_ARR[@]}"; do p="${p%/}"; [ -n "$p" ] || continue
    case "$s" in "$p"|"$p"/*) return 0 ;; esac
  done
  return 1
}
V10_BAD=0
for v in ROS_PACKAGE_PATH PYTHONPATH LD_LIBRARY_PATH CMAKE_PREFIX_PATH; do
  eval "vals=\${$v:-}"; n=0; bad=0; first=""
  IFS=':' read -ra segs <<< "$vals"
  for seg in "${segs[@]}"; do
    [ -z "$seg" ] && continue; n=$((n+1))
    if ! in_allow "$seg"; then bad=$((bad+1)); [ -z "$first" ] && first="$seg"; fi
  done
  printf '  [%s] 段数=%s 越界=%s%s\n' "$v" "$n" "$bad" "$( [ "$bad" -gt 0 ] && printf '｜首条越界=%s' "$first" )"
  [ "$bad" -gt 0 ] && V10_BAD=1
done
RL=$(rospack list 2>/dev/null | wc -l)
RB=$(rospack list 2>/dev/null | awk '{print $2}' | while read -r d; do in_allow "$d" || echo x; done | wc -l)
printf '  [rospack list] 包数=%s 解析到白名单外=%s\n' "$RL" "$RB"
[ "$RB" != "0" ] && V10_BAD=1
for m in ${ISO10_MODULES:-rospy numpy}; do
  MP=$(python3 -c "import $m; print($m.__file__)" 2>/dev/null | tail -1)
  if [ -z "${MP:-}" ]; then printf '  [import %s] 取不到来源 ⇒ 判越界｜运行账户=%s HOME=%s\n' "$m" "$(id -un)" "$HOME"; V10_BAD=1; continue; fi
  if in_allow "$(dirname "$MP")"; then printf '  [import %s] 来源=%s（在允许面内）｜运行账户=%s HOME=%s\n' "$m" "$MP" "$(id -un)" "$HOME"; else printf '  [import %s] 来源=%s ⇒ 越界｜运行账户=%s HOME=%s\n' "$m" "$MP" "$(id -un)" "$HOME"; V10_BAD=1; fi
done
[ "$V10_BAD" = "1" ] && FAIL=1
SCOPE_N=0
if [ "${#ROOTS[@]}" -gt 0 ]; then SCOPE_N=$(find "${ROOTS[@]}" -type f 2>/dev/null | wc -l); fi
rm -f "$TMP"
[ $FAIL -eq 0 ] && echo "=== ISOLATION OK ===" || echo "=== ISOLATION FAILED ==="
echo "# self-attest: at=$(date '+%Y-%m-%d %H:%M:%S') script=$(sha256sum "${BASH_SOURCE[0]}" | awk '{print $1}') canonical_src_files=$SCOPE_N user=$(id -un) home=$HOME rc=$FAIL"
exit $FAIL
