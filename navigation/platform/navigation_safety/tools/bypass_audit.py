#!/usr/bin/env python3
"""设备运动入口审计探针：只读枚举话题发布者，不发布、不订阅、不改任何状态。

用途（R2-02 切片 E）：证明生产装配里那些"绕过 Safety 的设备入口"没有发布者。
判定：
  rc=0  所有被审话题符合期望（应空则空、应唯一则唯一且同名）
  rc=1  存在非预期发布者（违规）
  rc=9  ROS 不可用或参数/输出不合法（INVALID，不当 PASS）

用法：
  python3 tools/bypass_audit.py --out /tmp/bypass.json
  python3 tools/bypass_audit.py --expect-absent /cmd_vel_corrected --expect-absent /simple_cmd \
      --expect-absent /complex_cmd --expect-absent /kick_ball --expect-only /cmd_vel=safety_core_node
默认审计集合即上表四个旁路入口；`--expect-only` 可重复。
"""
from __future__ import annotations

import json
import sys

DEFAULT_ABSENT = ('/cmd_vel_corrected', '/simple_cmd', '/complex_cmd', '/kick_ball')


def parse_args(argv):
    absent = list(DEFAULT_ABSENT)
    only = {'/cmd_vel': 'safety_core'}
    out = None
    index = 1
    while index < len(argv):
        item = argv[index]
        if item == '--expect-absent' and index + 1 < len(argv):
            absent.append(argv[index + 1])
            index += 2
        elif item == '--expect-only' and index + 1 < len(argv):
            topic, _, node = argv[index + 1].partition('=')
            only[topic] = node
            index += 2
        elif item == '--out' and index + 1 < len(argv):
            out = argv[index + 1]
            index += 2
        else:
            raise SystemExit('usage: bypass_audit.py [--expect-absent TOPIC]... '
                             '[--expect-only TOPIC=NODE]... [--out FILE]')
    return absent, only, out


def system_state():
    """返回 {topic: [publisher nodes]}；ROS 不可用时抛 RuntimeError。

    `getSystemState()` 的返回形是 `[[topic, [node...]], ...]` 的**列表**，
    必须显式转成 dict；直接 `.get()` 会在 ROS 可用时崩溃（2026-11-30 P2 复核 M-2）。
    """
    try:
        import rosgraph  # noqa: F401
        from rosgraph import Master
    except ImportError as error:
        raise RuntimeError('rosgraph unavailable: %s' % error)
    try:
        master = Master('/safety_bypass_audit')
        publishers, _subs, _srvs = master.getSystemState()
    except Exception as error:  # 含连接失败：一律按 INVALID，不猜"没有发布者"
        raise RuntimeError('master unreachable: %s' % error)
    if isinstance(publishers, dict):
        return {topic: list(nodes) for topic, nodes in publishers.items()}
    return {topic: list(nodes) for topic, nodes in publishers}


def audit(publishers_by_topic, absent, only):
    findings = []
    verdict = 'PASS'
    for topic in absent:
        nodes = sorted(publishers_by_topic.get(topic, []))
        ok = not nodes
        findings.append({'topic': topic, 'expect': 'absent', 'publishers': nodes, 'ok': ok})
        if not ok:
            verdict = 'FAIL'
    for topic, expected in only.items():
        nodes = sorted(publishers_by_topic.get(topic, []))
        ok = bool(expected) and len(nodes) == 1 and nodes[0].rstrip('/').split('/')[-1] == expected
        findings.append({'topic': topic, 'expect': 'only:' + (expected or ''),
                         'publishers': nodes, 'ok': ok})
        if not ok:
            verdict = 'FAIL'
    return {'verdict': verdict, 'findings': findings}


def main(argv):
    absent, only, out_path = parse_args(argv)
    try:
        publishers = system_state()
    except RuntimeError as error:
        report = {'verdict': 'INVALID', 'reason': str(error), 'findings': []}
        text = json.dumps(report, ensure_ascii=False, indent=1)
        print(text)
        if out_path:
            with open(out_path, 'w', encoding='utf-8') as stream:
                stream.write(text + '\n')
        return 9
    report = audit(publishers, absent, only)
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    if out_path:
        with open(out_path, 'w', encoding='utf-8') as stream:
            stream.write(text + '\n')
    return 0 if report['verdict'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
