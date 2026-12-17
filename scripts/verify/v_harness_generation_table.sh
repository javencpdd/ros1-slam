#!/usr/bin/env bash
# v_harness_generation_table.sh —— 判据载体代际表的生成器与漂移校验器（小明 2026-10-08）
# 为何要件不要纯文：07 档一旦手抄就会与 git 脱钩（她多次因引用者跨代误读而开单，而「表本身对不对」此前无人能判）。
# 用法：
#   bash v_harness_generation_table.sh            # 打印当前阶梯（可重定向覆写 07 的表体）
#   bash v_harness_generation_table.sh --check    # 拿 07 档里在册的 SM sha12 与 git 现算值对账，不符即 FAIL
# 性质：零 ROS 节点、零活体、零 ws 写；只读 git 对象与 note/07 档。
set -u
# ★R574（批226）＝仓根补可覆写口：原第 9 行写死 ROOT=/home/ros1-slam，异机必在第 16 行 `cd "$ROOT" || exit 5`
#   当场 rc=5（串内 GTC 恒红）。修法与 VCC／账构同款：只补覆写口、缺省值与 rc 语义一字不改。
ROOT="${GTC_ROOT:-${ROS1_SLAM_ROOT:-/home/ros1-slam}}"
SELF=$(readlink -f "$0")   # --negctl 要用本体递归跑三次（临时表副本作被试）
# 2026-11-21：仿真包物理拆仓（9db9eea5／a74d9b2d）后载体件两套布局并存。
#   逐行按「该 commit 时点存在的路径」解析（新布局优先），穷尽计数取两套路径并集——
#   否则重构前的 H1—H14 行全部现算为空、表与仓脱钩被误判成漂移。
SM=subprojects/simulation/ws/src/gazebo_sim/verify/m2_smoke.sh
SM_OLD=ws/src/95_simulation/gazebo_sim/verify/m2_smoke.sh
LIB=subprojects/simulation/ws/src/gazebo_sim/verify/m2_exitclean_lib.sh
LIB_OLD=ws/src/95_simulation/gazebo_sim/verify/m2_exitclean_lib.sh
XAC=subprojects/simulation/ws/src/gazebo_sim/assets/robots/lite3/urdf/lite3_planar.urdf.xacro
XAC_LEGACY=subprojects/simulation/ws/src/gazebo_sim/urdf/lite3_planar.urdf.xacro
XAC_OLD=ws/src/95_simulation/gazebo_sim/urdf/lite3_planar.urdf.xacro
PLG=subprojects/simulation/ws/src/gazebo_sim/src/planar_drive.cpp
PLG_OLD=ws/src/95_simulation/gazebo_sim/src/planar_drive.cpp
DOC=${GTC_DOC:-$ROOT/note/07_判据载体代际对照表.md}   # 只有 --negctl 的自证会覆写它（缺省恒为在册表）
cd "$ROOT" || exit 5

sha_of() { git show "$1:$2" 2>/dev/null | sha256sum | cut -c1-12; }
path_at() {  # $1=commit，其后按优先级给候选路径 → 该 commit 下存在的第一个；都无则回第一个（现算为空即 FAIL 可指认）
  local c="$1" p; shift
  for p in "$@"; do
    if git cat-file -e "$c:$p" 2>/dev/null; then printf '%s' "$p"; return; fi
  done
  printf '%s' "$1"
}

if [ "${1:-}" = "--negctl" ]; then
  # 05 C4a：新加的核对面必须**真的红一次**且可复跑。做法＝拿在册表的临时副本各改一位（不改原表、不写回），
  #   再让本体去核：R1 改末行 PLG 的一位十六进制（R55 新增的那一列）、R2 改末行 SM 的一位（旧有那一列，作阳性对照）。
  #   两条都必须红；同时 R0 用未改副本证明"红来自改动、不是来自临时件本身"。
  T=$(mktemp -d /tmp/gtc_neg.XXXXXX); trap 'rm -rf "$T"' EXIT
  L=$(grep -E '^\| H[0-9]+ \|' "$DOC" | tail -1)
  [ -n "$L" ] || { echo "取不到末行 ⇒ 前置不成立"; exit 9; }
  _rows0=$(grep -cE '^\| H[0-9]+ \|' "$DOC")
  for col in 4 8; do
    nm=$([ "$col" = 4 ] && echo SM || echo PLG)
    # 先取出该列的**值本身**（去空格），再把末行里这一处整值换掉：
    #   第一版我用 awk 对字段做 sub(/[0-9a-f]$/,...) —— 字段是「 值 」带空格的，末位是空格，改写静默不生效（对照空转）。
    val=$(printf '%s' "$L" | awk -F'|' -v c="$col" '{v=$c; gsub(/ /,"",v); print v}')
    case "$val" in *[0-9a-f]*) ;; *) echo "第 $nm 列取值不是 sha 前缀（值=$val）⇒ 前置不成立"; exit 9;; esac
    repl=$([ "${val: -1}" = "f" ] && echo 0 || echo f)
    mut="${val%?}$repl"
    new="${L/$val/$mut}"
    [ "$new" != "$L" ] || { echo "第 $nm 列改写未生效 ⇒ 对照空转，判 9"; exit 9; }
    awk -v old="$L" -v new="$new" '$0==old{print new; next}{print}' "$DOC" > "$T/doc_c$col.md"
    _rowsn=$(grep -cE '^\| H[0-9]+ \|' "$T/doc_c$col.md")
    [ "$_rowsn" = "$_rows0" ] || { echo "改动后表体行数=$_rowsn（原 $_rows0）⇒ 红可能来自掉行而非列比对，判 9"; exit 9; }
    GTC_DOC="$T/doc_c$col.md" bash "$SELF" --check > "$T/out_c$col.txt" 2>&1; r=$?
    echo "  R$([ "$col" = 4 ] && echo 2 || echo 1) 改末行 $nm（$val→$mut）⇒ 本体 rc=$r（期望 5），红行：$(grep -m1 'FAIL' "$T/out_c$col.txt")"
    if [ "$r" != 5 ] || ! grep -q "$nm" "$T/out_c$col.txt"; then echo "NEGCTL VERDICT: $nm 列改了不红 ⇒ 该核对面是空气，rc=5"; exit 5; fi
  done
  # R3 注记识别的咬合：把注记行里的 PLG 改一位 ⇒ 应退回"未定格"，--check 必须打出漂移 WARN（rc 仍 0，WARN 非致命）
  NT=$(grep -E '^\| 被测件面注记 \|' "$DOC" | tail -1)
  if [ -n "$NT" ]; then
    nval=$(printf '%s' "$NT" | grep -oE 'PLG=[0-9a-f]{8}' | head -1 | cut -d= -f2)
    nrepl=$([ "${nval: -1}" = "f" ] && echo 0 || echo f); nmut="${nval%?}$nrepl"
    NTnew="${NT/$nval/$nmut}"; [ "$NTnew" != "$NT" ] || { echo "R3 注记改写未生效 ⇒ 判 9"; exit 9; }
    awk -v old="$NT" -v new="$NTnew" '$0==old{print new; next}{print}' "$DOC" > "$T/doc_note.md"
    GTC_DOC="$T/doc_note.md" bash "$SELF" --check > "$T/out_note.txt" 2>&1; rn=$?
    echo "  R3 注记 PLG 改一位（$nval→$nmut）⇒ 本体 rc=$rn（期望 0＝WARN 非致命），WARN 行：$(grep -m1 'WARN' "$T/out_note.txt")"
    grep -q 'WARN' "$T/out_note.txt" || { echo "NEGCTL VERDICT: 注记改了却仍称已定格 ⇒ 识别逻辑是空气，rc=5"; exit 5; }
  else echo "  [INFO] 在册无「被测件面注记」行 ⇒ R3 跳过（不判红，但这条识别面未被见证，须在有待裁件时补）"; fi

  cp "$DOC" "$T/doc_same.md"; GTC_DOC="$T/doc_same.md" bash "$SELF" --check >/dev/null 2>&1; r=$?
  echo "  R0 未改副本 ⇒ 本体 rc=$r（期望 0，证明红来自改动而非临时件本身）"
  [ "$r" = 0 ] || { echo "NEGCTL VERDICT: 未改也红 ⇒ 临时件路径本身触发假红，rc=5"; exit 5; }
  echo "NEGCTL VERDICT: SM 与 PLG 两列都能真红 rc=0"; exit 0
fi

if [ "${1:-}" = "--check" ]; then
  bad=0; n=0
  while IFS= read -r line; do
    c=$(printf '%s' "$line" | awk -F'|' '{gsub(/ /,"",$3); print $3}')
    s=$(printf '%s' "$line" | awk -F'|' '{gsub(/ /,"",$4); print $4}')
    lb=$(printf '%s' "$line" | awk -F'|' '{gsub(/^ +| +$/,"",$6); print $6}')
    xa=$(printf '%s' "$line" | awk -F'|' '{gsub(/ /,"",$7); print $7}')
    pl=$(printf '%s' "$line" | awk -F'|' '{gsub(/ /,"",$8); print $8}')
    [ -z "$c" ] && continue
    case "$s" in *[0-9a-f]*) ;; *) continue ;; esac
    n=$((n+1))
    now=$(sha_of "$c" "$(path_at "$c" "$SM" "$SM_OLD")")
    if [ "$now" != "$s" ]; then echo "[FAIL] $c 档内 SM=$s 现算=$now"; bad=$((bad+1)); fi
    # R47：LIB 列同核（S07 自己要求双 sha，却只验一件＝名实不符）
    lbp=$(path_at "$c" "$LIB" "$LIB_OLD")
    if git cat-file -e "$c:$lbp" 2>/dev/null; then
      nlib=$(sha_of "$c" "$lbp")
      [ "$nlib" = "$lb" ] || { echo "[FAIL] $c 档内 LIB=$lb 现算=$nlib"; bad=$((bad+1)); }
    else
      case "$lb" in 无*) : ;; *) echo "[FAIL] $c 该代无库件，档内 LIB 列应为「无…」实为 $lb"; bad=$((bad+1));; esac
    fi
    # R55：XAC／PLG 两列同核（这条是批3 的前置作业——批3 改的正是 PLG 源码；表印 7 列却只验 2 列＝又一名实不符）
    for pair in "XAC:$XAC:$XAC_OLD:$xa" "PLG:$PLG:$PLG_OLD:$pl"; do
      nm=${pair%%:*}; rest=${pair#*:}; path=${rest%%:*}; rest2=${rest#*:}; oldp=${rest2%%:*}; want=${rest2#*:}
      if [ "$nm" = "XAC" ]; then
        pp=$(path_at "$c" "$path" "$XAC_LEGACY" "$oldp")
      else
        pp=$(path_at "$c" "$path" "$oldp")
      fi
      case "$want" in 无*) if git cat-file -e "$c:$pp" 2>/dev/null; then echo "[FAIL] $c 档内 $nm 列为「无」但 git 里有该件"; bad=$((bad+1)); fi; continue;; esac
      case "$want" in *[0-9a-f]*) ;; *) echo "[FAIL] $c 档内 $nm 列不是 sha 前缀（值=「$want」）⇒ 列形制变过，先更件再更表"; bad=$((bad+1)); continue;; esac
      if git cat-file -e "$c:$pp" 2>/dev/null; then
        got=$(git show "$c:$pp" 2>/dev/null | sha256sum | cut -c1-8)
        [ "$got" = "$want" ] || { echo "[FAIL] $c 档内 $nm=$want 现算=$got"; bad=$((bad+1)); }
      else
        echo "[FAIL] $c 该代无 $path（$nm 列在册值 $want）⇒ 表里有 git 里没的件"; bad=$((bad+1))
      fi
    done
  done <<< "$(grep -E '^\| H[0-9]+ \|' "$DOC")"
  # R55 之二：HEAD 与被测件面的**前向漂移**必须可指认（末行的 XAC/PLG 是"该行 commit 时刻"的值；
  #   若 .cpp/.xacro 在末行之后又单独提交过，代际表里没有地方记它 ⇒ 这里打 WARN 并报数，
  #   是否把它升成 FAIL（＝"改被测件面必须伴随一次载体提交"）属**判据变更**，按 05 A3 先挂账待小美/主理人追认，我不擅自升档。）
  _last=$(grep -E '^\| H[0-9]+ \|' "$DOC" | tail -1)
  _lpl=$(printf '%s' "$_last" | awk -F'|' '{gsub(/ /,"",$8); print $8}')
  _lxa=$(printf '%s' "$_last" | awk -F'|' '{gsub(/ /,"",$7); print $7}')
  _hpl=$(git show "HEAD:$PLG" 2>/dev/null | sha256sum | cut -c1-8)
  _hxa=$(sha_of HEAD "$(path_at HEAD "$XAC" "$XAC_LEGACY")")
  _drift=0
  # 已挂账的漂移＝07 档里有一条「被测件面注记」行写了与 HEAD 同值的 XAC/PLG ⇒ 认成"已定格"，不再当未记录漂移报警
  _note=$(grep -E '^\| 被测件面注记 \|' "$DOC" | tail -1)
  _npl=$(printf '%s' "$_note" | grep -oE 'PLG=[0-9a-f]{8}' | head -1 | cut -d= -f2)
  _nxa=$(printf '%s' "$_note" | grep -oE 'XAC=[0-9a-f]{8}' | head -1 | cut -d= -f2)
  _pinned=0
  if [ -n "$_note" ] && [ "${_npl:-none}" = "$_hpl" ] && [ "${_nxa:-none}" = "$_hxa" ]; then
    _pinned=1; echo "  被测件面：已由在册注记定格（PLG=$_npl，XAC=$_nxa；载体仍 H14）"
  else
    [ "$_lpl" != "$_hpl" ] && { echo "  [WARN] 被测件面前向漂移：末行 PLG=$_lpl 而 HEAD PLG=$_hpl，且注记不匹配（注记 PLG=${_npl:-无}）"; _drift=$((_drift+1)); }
    [ "$_lxa" != "$_hxa" ] && { echo "  [WARN] 被测件面前向漂移：末行 XAC=$_lxa 而 HEAD XAC=$_hxa，且注记不匹配（注记 XAC=${_nxa:-无}）"; _drift=$((_drift+1)); }
    [ "$_drift" = 0 ] && echo "  被测件面：末行 XAC/PLG 与 HEAD 同值（无漂移）"
  fi
  # 防重与穷尽（本轮实测教训：我把表体重复插入成 27 行，逐行核对却仍 PASS——
  #   因为每一行单独都与 git 相符，重复与漏行都不在「逐行」的判据面内。现补两断言：）
  _rows=$(grep -cE '^\| H[0-9]+ \|' "$DOC")
  _uniq=$(grep -oE '^\| H[0-9]+ ' "$DOC" | wc -l)
  _gt=$(git log --format=%h -- "$SM" "$SM_OLD" "$LIB" "$LIB_OLD" | wc -l)
  [ "$_rows" = "$_uniq" ] || { echo "[FAIL] 表体有重复行：在册 $_rows 行、唯一 H# $_uniq 个"; bad=$((bad+1)); }
  [ "$_uniq" = "$_gt" ] || { echo "[FAIL] 表体不穷尽：唯一 H# $_uniq 个 ≠ git 载体提交数 $_gt"; bad=$((bad+1)); }
  echo "  分母面：在册行=$n 唯一H#=$_uniq git载体提交数=$_gt（重复与漏行同判红）"
  echo "== 07 档对账：在册 $n 行（SM 与 LIB 双列同核，R47），不符 $bad 行 =="
  [ "$bad" = "0" ] && [ "$n" -ge 1 ] || exit 5
  echo "GENERATION TABLE CHECK: PASS（$n 行逐行与 git 现算同值 ⇒ 表未与仓脱钩）"
  exit 0
fi

i=0
printf '| # | commit | SM sha12 | 行数 | 库件 | XAC | PLG |\n|---|---|---|---|---|---|---|\n'
for c in $(git log --format=%h -- "$SM" "$SM_OLD" "$LIB" "$LIB_OLD" | tac); do   # R47：轴＝SM 与 LIB 并集（再并入旧布局，重构前后全史不丢代）
  i=$((i+1))
  sp=$(path_at "$c" "$SM" "$SM_OLD"); lbp=$(path_at "$c" "$LIB" "$LIB_OLD")
  if git cat-file -e "$c:$lbp" 2>/dev/null; then lib="$(sha_of "$c" "$lbp")"; else lib="无（判据在 SM 内）"; fi
  lines=$(git show "$c:$sp" | wc -l)
  printf '| H%d | %s | %s | %s | %s | %s | %s |\n' "$i" "$c" "$(sha_of "$c" "$sp")" "$lines" \
         "$lib" "$(sha_of "$c" "$(path_at "$c" "$XAC" "$XAC_LEGACY" "$XAC_OLD")" | cut -c1-8)" "$(sha_of "$c" "$(path_at "$c" "$PLG" "$PLG_OLD")" | cut -c1-8)"
done
echo "== 共 $i 版载体 =="
