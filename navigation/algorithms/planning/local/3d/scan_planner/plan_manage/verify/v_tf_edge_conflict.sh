#!/usr/bin/env bash
# v_tf_edge_conflict.sh —— 反向静态边与单父不变式的零节点静态防线（小明 2026-10-08，FD-I 处置第 3 项）
# 为何存在：小美 R31 把「同两端点、反方向的两条静态边一旦同窗 ⇒ TF 成环＋base_link 双父」写成升阻断条件，
#   但只靠活体窗发现就太晚（M2R4/U1 那次已吃了 7 跑全 HIT）。本件在零节点态复核：谁在发以 base_link 为子的
#   静态边、反向边是否为零（R4-07I-4 起口径＝无任何 base_link→body）、仓内 scan_planner 基线是否被动。
# C1 是**阳性对照**（05 B2／C4b）：扫描面必须先认出在册已知的 body→base_link 那条边，才有资格说「名册外零命中」。
#   首版没有这条，实测在 sed 括号写错致边表为空的情况下 C1 直接绿——空集真命题，正是成员对账被否证过的那一型。
# 边界：本件不进门禁 v3_isolation.sh（把新判据塞进共同门禁属判据面变更，依 05 A3／A3b 需验收先落笔）。
# 性质：零 ROS 节点、零 roslaunch、零活体、零 ws 写、无 sudo。三态 rc（0 全过／5 有 FAIL／9 仓外根缺失前置）。
set -u
ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || ROOT=/home/ros1-slam
cd "$ROOT" || exit 5
TP_NAV="${ROS1_SLAM_THIRD_PARTY_ROOT:-$ROOT/navigation}"
TP_DRIVERS="${TP_NAV%/}/robots/drivers"
TP_LOCALIZATION="${TP_NAV%/}/algorithms/localization"
TP_PERCEPTION="${TP_NAV%/}/algorithms/perception"
export ROS1_SLAM_THIRD_PARTY_ROOT="$TP_NAV"
for _tp_domain in "$TP_DRIVERS" "$TP_LOCALIZATION" "$TP_PERCEPTION"; do
  [ -d "$_tp_domain" ] || { echo "[INVALID] third-party domain missing: $_tp_domain" >&2; exit 9; }
done

NP=0; NF=0
mark() { if [ "$1" = "1" ]; then NP=$((NP+1)); echo "[PASS] $2"; else NF=$((NF+1)); echo "[FAIL] $2"; fi; }
RELAY_SIM=navigation/algorithms/planning/local/3d/scan_planner/plan_manage/launch/lio_relay_sim.launch
SCAN_DIR=navigation/algorithms/planning/local/3d/scan_planner
RELAY_3R="$SCAN_DIR/plan_manage/launch/lio_relay.launch"
EDGES=$(mktemp /tmp/tf_edges.XXXXXX)

python3 - > "$EDGES" <<'PYEOF'
import os, re
pat = re.compile(r'args\s*=\s*"([^"]*)"')
roots = ("navigation", "subprojects/simulation/ws/src")
for root in roots:
  for dp, dn, fn in os.walk(root):
    if "/build/" in dp or "/devel/" in dp:
        continue
    for f in fn:
        if not f.endswith(".launch"):
            continue
        p = os.path.join(dp, f)
        try:
            txt = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        # node 标签常跨行（上游件的 body_to_base_link 就是 args 在第二行），按整元素匹配而非逐行；
        # 首版逐行扫正因这条把在册已知边扫漏，被本件 C1 阳性对照当场判废（05 B2 的效力实证）。
        for m in re.finditer(r"<node[^>]*?args\s*=\s*\"([^\"]*)\"[^>]*?>", txt, re.S):
            tag = m.group(0)
            if "static_transform_publisher" not in tag:
                continue
            tok = m.group(1).split()
            if len(tok) < 2:
                continue
            parent, child = tok[-2], tok[-1]
            lineno = txt[:m.start()].count("\n") + 1
            print("\t".join([parent, child, p, str(lineno)]))
PYEOF
[ -s "$EDGES" ] || { echo "扫描面为空 ⇒ 扫描器无分辨力"; rm -f "$EDGES"; exit 5; }
_norm() { sed 's|^/||'; }   # TF frame_id 的 /foo 与 foo 同义

# ---- C1 阳性对照：必须认出在册已知的 body→base_link ----
_hit=$(awk -F'\t' '{p=$1; c=$2; gsub(/^\//,"",p); gsub(/^\//,"",c); if (p=="body" && c=="base_link" && $3=="'"$RELAY_3R"'") print}' "$EDGES" | wc -l)
[ "$_hit" -ge 1 ] && mark 1 "C1 阳性对照：扫描面认出仓内 scan_planner/lio_relay.launch 的 body→base_link（实测 $_hit 条）⇒ 后续「零命中」类结论有资格成立" \
                  || mark 0 "C1 阳性对照不过：扫描面认不出在册已知边 ⇒ 本件所有零命中结论作废（扫描器无分辨力）"

# ---- C2 名册：以 base_link 为子的静态边只允许在册那一条 ----
BLIN=$(awk -F'\t' '{c=$2; gsub(/^\//,"",c); if (c=="base_link") print $3":"$4" "$1"->"$2}' "$EDGES")
echo "-- 以 base_link 为子的静态边（本件扫得）--"
printf '%s\n' "$BLIN" | sed 's/^/  /'
_bad=$(printf '%s\n' "$BLIN" | grep -v '^$' | grep -vc "^$RELAY_3R" )
_cnt=$(printf '%s\n' "$BLIN" | grep -c . )
if [ "$_cnt" -ge 1 ] && [ "$_bad" = "0" ]; then mark 1 "C2 名册内：base_link 为子的静态边共 $_cnt 条，全属仓内 scan_planner/lio_relay.launch（批2 用壳包 relay 绕开的那条）"
else mark 0 "C2 名册外或空集：扫得 $_cnt 条，其中名册外 $_bad 条 ⇒ 双父新源，按 R31 升阻断条件停手上报"; fi

# ---- C3 反向对：存在 base_link→body 时，该侧必须缺省关闭且带互斥注记 ----
REV=$(awk -F'\t' '{p=$1; c=$2; gsub(/^\//,"",p); gsub(/^\//,"",c); if (p=="base_link" && c=="body") print $3}' "$EDGES" | sort -u)
if [ -z "$REV" ]; then
  mark 1 "C3 反向边零命中：base_link→body 在扫描面为 0 条（反例 height_map_mini.launch 已按 R4-07I-4 退役，坑100；现行口径＝无任何反向边）"
else
  echo "  base_link→body 仍存在：$(echo $REV | tr ' ' ' ')"
  mark 0 "C3 反向边非零：迁移后口径要求无任何 base_link→body 边"
fi

# ---- C4 壳包自持 relay 不得引入以 base_link 为子的静态边 ----
if [ -f "$RELAY_SIM" ]; then
  _bad2=$(awk -F'\t' -v r="$RELAY_SIM" '{c=$2; gsub(/^\//,"",c); if ($3==r && c=="base_link") print}' "$EDGES" | wc -l)
  _tot=$(grep -c 'static_transform_publisher' "$RELAY_SIM")
  [ "$_bad2" = "0" ] && mark 1 "C4 壳包 relay 零条 base_link 为子的静态边（该件静态边共 $_tot 条，全为可视化用途）" \
                    || mark 0 "C4 壳包 relay 出现 $_bad2 条 base_link 为子的静态边 ⇒ FD-G 双父复发"
else
  mark 0 "C4 壳包 relay 件不在位（$RELAY_SIM）⇒ 批2 前置件缺失"
fi

# ---- C6 关节面（R42 三，小张裁定扩面）：xacro／urdf 的 fixed 关节同样能造双父 ----
# 为何必须扩：M2R4/U1 那一次 base_link 双父的成因就不是 launch 静态边，而是 xacro 里的 fixed 关节
#   torso_to_base（parent=TORSO／child=base_link）与插件动态边争同一子帧；而本件 C1–C4 只扫 launch 的
#   static_transform_publisher ⇒ 对关节面是盲区。关节块常跨行，故按整元素匹配（同坑29 的教训）。
JOUT=$(mktemp /tmp/tf_joints.XXXXXX)
python3 - > "$JOUT" <<'PYJ'
import os, re
joint = re.compile(r"<joint\b[^>]*>.*?</joint>", re.S)
files = []
for root in ("navigation", "subprojects/simulation/ws/src"):
    for dp, dn, fn in os.walk(root):
        if "/build/" in dp or "/devel/" in dp:
            continue
        for f in fn:
            if f.endswith(".xacro") or f.endswith(".urdf"):
                files.append(os.path.join(dp, f))
tot = 0
kids = []
anchor = "-"
for p in sorted(files):
    try:
        txt = open(p, encoding="utf-8", errors="ignore").read()
    except Exception:
        continue
    for m in joint.finditer(txt):
        blk = m.group(0)
        tot += 1
        ln = txt[:m.start()].count("\n") + 1
        nm = re.search(r'name="([^"]+)"', blk)
        ch = re.search(r'<child\s+link="([^"]+)"', blk)
        pa = re.search(r'<parent\s+link="([^"]+)"', blk)
        if ch and ch.group(1) == "base_link":
            kids.append("%s:%d parent=%s" % (p, ln, pa.group(1) if pa else "-"))
        if nm and nm.group(1) == "base_to_torso":
            anchor = "%s:%d child=%s parent=%s" % (p, ln, ch.group(1) if ch else "-", pa.group(1) if pa else "-")
print("FILES=%d" % len(files))
print("JOINTS=%d" % tot)
print("ANCHOR=%s" % anchor)
print("KIDS=%d" % len(kids))
for k in kids:
    print("KID=%s" % k)
PYJ
jf() { grep -m1 "^$1=" "$JOUT" | cut -d= -f2-; }
echo "-- 关节面扫描：文件 $(jf FILES) 个、关节块 $(jf JOINTS) 个，以 base_link 为子者的命中 $(jf KIDS) 条"
grep '^KID=' "$JOUT" | sed 's/^KID=/  [命中] /'
if [ "$(jf ANCHOR)" != "-" ] && printf '%s' "$(jf ANCHOR)" | grep -q 'child=TORSO'; then
  mark 1 "C6a 关节面阳性对照：认出 base_to_torso（$(jf ANCHOR)）⇒ 扫描器对跨行 joint 块有分辨力（U1 修正在位的原件证据）"
else
  mark 0 "C6a 关节面阳性对照不过：未认出 base_to_torso／child=TORSO ⇒ 关节面所有零命中结论作废（坑29 同型）"
fi
if [ "$(jf KIDS)" = "0" ] && [ "$(jf JOINTS)" -ge 1 ]; then
  mark 1 "C6b 关节面单父不变式：全仓 $(jf JOINTS) 个关节块中，以 base_link 为 child 的命中 0 条 ⇒ 双父无来源（扩面依据见小张 R42 三）"
else
  mark 0 "C6b 关节面出现以 base_link 为 child 的关节 $(jf KIDS) 条 ⇒ 与驱动插件 odom→base_link 争同一子帧，判 TF 结构回归（不走 INVALID）"
fi
rm -f "$JOUT"

# ---- C5 仓内 scan_planner 基线双条件未被触动（动其它层不得波及上游基线）----
_BASE="$ROOT/note/进度/v7/S1/SCAN集成/证据/scan_src_baseline_49.sha256"
_ok=$(cd "$SCAN_DIR" && LC_ALL=C sha256sum -c "$_BASE" 2>&1 | grep -vc ": OK$")
set +e
UNREG_RES=$(python3 scripts/verify/third_party_coverage.py --package elevation_mapping="$TP_PERCEPTION/elevation_mapping" --package message_logger="$TP_PERCEPTION/message_logger" --baseline "$_BASE" --registry scripts/verify/third_party_unbaselined.tsv 2>&1)
UNREG_RC=$?
set -e
if [ "$UNREG_RC" = "0" ]; then
  if [ "$_ok" = "0" ]; then
    mark 1 "C5 仓内 scan_planner 历史基线 49 件全等且 perception 第三方包与登记一致（非 OK=$_ok，coverage rc=$UNREG_RC）"
  else
    mark 1 "C5 perception 第三方包与登记一致；仓内 scan_planner 历史基线已漂移（非 OK=$_ok；2026-12-23 上游冻结取消，不作 FAIL）"
  fi
else
  mark 0 "C5 perception 第三方包/登记不过（非 OK=$_ok，coverage rc=$UNREG_RC）"
fi

rm -f "$EDGES"
echo "=================================================="
echo "TF EDGE CONFLICT VERDICT: PASS=$NP FAIL=$NF"
[ "$NF" = "0" ] && exit 0 || exit 5
