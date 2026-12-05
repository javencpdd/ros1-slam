#!/usr/bin/env bash
# run_gate_chain.sh —— 门禁串的**只报不判**运行器（R274，#130；施工侧-小明）
#
# 为何存在：`05` 追十六把"八件串当代读数"写成散文，而成员名单此前**没有文件**——
#   佳文原话「下一位无法原样复现」。R273 建了 gate_chain.txt（成员）＋syn_face.txt／pyst_face.txt（面），
#   本件把"按名单跑一遍、逐件打印 rc 与关键行"变成一条命令，于是那句散文有了可复现的载体。
#
# ★本件**不做任何判定**：不内置"什么算绿"，不比较历史值，不决定谁的 rc 可接受
#   （**R278 佳文裁定＝丙修正调用式**：ISO 真态为 `rc=0`（须带 `PYTHONNOUSERSITE=1`，与 `env.sh`、
#    `v_window_preflight.sh` 同姿势；此前长期报 `rc=1` 是本件少这个 export 所致，非隔离不过）；
#    DC 的 `rc=1` 仍属在册已知态，见 `05` 追加二十三——**看到具体行才可定性**，本件只把行打出来）。
#   所以本件**退出码恒 0**；真要拦人，靠的是各件自身的 rc 与在册调用式，不是本件。
#   ⇒ 本件**不是第九件门禁件**，也不改任何件的 rc 语义；它只是一个跑法。
#
# 用法：bash scripts/verify/run_gate_chain.sh          # 跑全部成员（成员数现读 gate_chain.txt，不写死件数）
#       GATE_ONLY=ISO,DC bash scripts/verify/run_gate_chain.sh   # 只跑名单里的某几件（代号逗号分隔）
# 依赖：gate_chain.txt（成员名单）、syn_face.txt、pyst_face.txt、parity_face.txt（面清单，R272／R273 建）
set -u
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
CHAIN="$ROOT/scripts/verify/gate_chain.txt"

if [ ! -f "$CHAIN" ]; then
  echo "[前置缺失] 成员名单不在位：$CHAIN（⇒ 不猜名单、不判绿，退出 9）"
  exit 9
fi

face_count() { grep -cvE '^ *(#|$)' "$1" 2>/dev/null || echo "?"; }

run_one() { # 代号 件路径 rc语义
  local tag="$1" path="$2" sem="$3" out rc
  out=$(mktemp /tmp/gate_out.XXXXXX)
  # 每件都在同一姿势下跑：先 source noetic 再 source ws/devel（set +u 是因为 setup.bash 在 -u 下会炸）
  case "$tag" in
    SYN)   ( cd "$ROOT" && set +u; . /opt/ros/noetic/setup.bash; . ws/devel/setup.bash
             grep -vE '^ *(#|$)' scripts/verify/syn_face.txt | xargs bash "$path" ) > "$out" 2>&1 ;;
    PYST)  ( cd "$ROOT" && set +u; . /opt/ros/noetic/setup.bash; . ws/devel/setup.bash
             grep -vE '^ *(#|$)' scripts/verify/pyst_face.txt | xargs bash "$path" ) > "$out" 2>&1 ;;
    PARITY) ( cd "$ROOT" && set +u; . /opt/ros/noetic/setup.bash; . ws/devel/setup.bash
              VP_FULLFACE=1 bash "$path" $(grep -vE '^ *(#|$)' scripts/verify/parity_face.txt) ) > "$out" 2>&1 ;;
    ISO)   ( cd "$ROOT" && set +u; . /opt/ros/noetic/setup.bash; . ws/devel/setup.bash; export PYTHONNOUSERSITE=1; bash "$path" ) > "$out" 2>&1 ;;
    # ★R326（主理人 2026-10-15 16:05 明令成员 8→10）新增两条**跑法**分支：不改任何件、不改任何件的 rc 语义，
    #   只是让第 9／10 件能被串跑到、且跑在写死的面上（VCC 件内缺省面＝42 件≠存量表的 claim_face 70 件 ⇒ 必须显式喂，否则跨面混引）。
    # ★R400（主理人 2026-10-18 到签＝甲）＝VCC 这一支补 `VCC_ROOT="$ROOT"`：件内缺省根写死 `/home/ros1-slam`，在异机（含本仓容器）那是
    #   一份靠符号链接的视图（★R406 现读＝除 tooling 外全部是链接）⇒ 而件第 90 行的 os.walk 默认不跟随链接 ⇒ 不设根时目标解析不到、被归 AMBER 而非 RED（现跑同张面：正确根 RED=7／rc=6 ‖ 缺省根 RED=0／AMBER=554／rc=5；★R407 起该情形由件自己的根自检当场 rc=9 拒跑）。
    #   ★只改传根，不改成员、不改任何件的 rc 语义；后果＝本仓 VCC 由 5 变 6（真现 7 条 RED），基线换档已按 04 R400 并报。
    VCC)   ( cd "$ROOT" && VCC_ROOT="$ROOT" bash "$path" $(grep -vE '^ *(#|$)' scripts/verify/claim_face.txt) ) > "$out" 2>&1 ;;
    # ★R574（批226）＝GTC／VAR／DC／账构 四支补根，与上方 VCC 支**同一理由、同一修法**：
    #   这四件把仓根写死 /home/ros1-slam（或只在件内认自己的环境变量），在异机（本仓）该路径不存在
    #   ⇒ 串内恒报 GTC rc=5／VAR rc=9／DC rc=9／账构 rc=9，而**独立跑（带根）全 rc=0**。
    #   此前的处置是"登记为未归因项"，R574 查实＝根没传进去，不是件本身的缺陷。
    #   ★只传根，不改成员、不改任何件的 rc 语义、不改各件缺省值★。
    GTC)   ( cd "$ROOT" && GTC_ROOT="$ROOT" bash "$path" ) > "$out" 2>&1 ;;
    # ★2026-11-18 改（真人授「按你的建议进行，彻底清除旧帐」）★＝原先这里既给 VAR_ROOT
    #   又喂 71 个位置参数（claim_face.txt 的面清单），而件把 $1 当根目录覆盖 ⇒ 两者冲突，
    #   件长期以 rc=9「证据目录匹配为空」空转。本分支撤掉位置参数，改喂 VAR_USERS；
    #   VAR_EVD 用件内新缺省（note/进度/*/*/*/evidence/*/，命中 393 条）。
    #   ★注意：本支只改调用式、不改件任何判据语义（P1/P2/P3/P4 判据逐条未动）。★
    VAR)   ( cd "$ROOT" && VAR_ROOT="$ROOT" VAR_USERS="ros1-slam ysc" bash "$path" ) > "$out" 2>&1 ;;
    DC)    ( cd "$ROOT" && DC_ROOT="$ROOT" bash "$path" ) > "$out" 2>&1 ;;
    账构)  ( cd "$ROOT" && VLB_ROOT="$ROOT" bash "$path" ) > "$out" 2>&1 ;;
    规矩⑨) ( cd "$ROOT" && python3 "$path" ) > "$out" 2>&1 ;;
    # ★2026-12-05（R3-06F）★：REALGATE 分支随第 12 件退役（件 v_real_migration_gate.py 已于 8f575c06 删除，
    #   L1 阻断项 B1）一并撤除；成员 12→11、其余分支与各件 rc 语义一字未动。真机启动侧的"拦"仍由
    #   real_preflight_guard.py + launch required 承担，不在提交链。
    *)     ( cd "$ROOT" && bash "$path" ) > "$out" 2>&1 ;;
  esac
  rc=$?
  # ★不按字节截行：`cut -c` 在本 locale 下按**字节**数，会把中文砍半截、令本件自己吐出无效 UTF-8（R299 实测）
  printf "%-7s rc=%-3s ｜ %s\n" "$tag" "$rc" "$(tail -1 "$out")"
  rm -f "$out"
}

echo "== 门禁串逐件（$(date '+%F %H:%M')，身份 $(whoami)）｜成员名单＝$CHAIN（$(face_count "$CHAIN") 行）=="
echo "   面：syn_face=$(face_count "$ROOT/scripts/verify/syn_face.txt") pyst_face=$(face_count "$ROOT/scripts/verify/pyst_face.txt") parity_face=$(face_count "$ROOT/scripts/verify/parity_face.txt") claim_face=$(face_count "$ROOT/scripts/verify/claim_face.txt")"
echo "   窗数回执＝$(face_count "$ROOT/scripts/verify/_window_receipt.tsv") 行（A27 口径）"
echo "   调用式（R278 佳文丙）＝ISO：noetic→ws/devel＋PYTHONNOUSERSITE=1（与 env.sh／v_window_preflight 同姿势）｜SYN／PYST／PARITY：同双 source＋各自面清单｜GTC／DC／账构：直接 bash 件；VAR 自 2026-11-18 起＝VAR_ROOT＋VAR_USERS（撤位置参数）｜R326 起两件＝VCC：bash 件＋显式喂 claim_face.txt（门用面写死，件内缺省面只有 42 件）＋VCC_ROOT＝仓根（R400 甲，★不设则件内缺省 /home/ros1-slam 在异机是符号链接视图、而件的 os.walk 不跟随链接 ⇒ 面近乎空、把 RED 抹成 0；★R407 起该情形由件的根自检当场 rc=9 拒跑）｜规矩⑨：python3 件（件内缺省面＝claim_face.txt）"
while IFS=$'\t' read -r n tag path sem; do
  case "$n" in ''|'#'*) continue ;; esac
  if [ -n "${GATE_ONLY:-}" ] && ! printf '%s' ",$GATE_ONLY," | grep -q ",$tag,"; then continue; fi
  if [ ! -f "$ROOT/$path" ]; then printf "%-7s %s\n" "$tag" "［件不在位 ⇒ 报缺失，不当绿］$path"; continue; fi
  run_one "$tag" "$ROOT/$path" "$sem"
done < "$CHAIN"
echo "== 本件只报不判（退出码恒 0）；判定看各件自身 rc 与 05 的在册调用式，成员增减与 rc 语义变更须裁定者明令 =="
echo "   ★收尾跑序提示（05 追加三十一②；只提示、不动盘、不判定）：本串内 PYST／SYN 对 .py 跑过 py_compile ⇒ 源件旁会留下 __pycache__/*.pyc；接下来若跑任何按 find 计数的件，先按追加三十一①的三条核对式清产物，否则计数会虚高（R281／R282／R284 三次实测同源，产物在场数 19）"
exit 0
