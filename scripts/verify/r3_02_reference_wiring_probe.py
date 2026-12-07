#!/usr/bin/env python3
"""R3-02 原生参考接线一致性探针（离线、只读源码与 manifest，不起 ROS）。

回答一个问题：**装配声明说的那条线，和节点实际默认参数是不是同一条？**

三个 v9 参考类型各有生产者与消费者，默认话题全靠 `rospy.get_param('~x', default)`
的第二个参数定下来；manifest 里另写了一份 topic。两份只要有一处不一致，装配就绿、
实跑就断——这正是"声明一套、跑另一套"的典型形态，所以必须逐项对表而不是看单侧。

判据（三项全等才 PASS，任一项缺失或不等即 FAIL）：
  1 生产者源码默认值 == 消费者源码默认值
  2 manifest 生产者端口 topic == manifest 消费者端口 topic
  3 两侧 topic 都等于源码默认值

抓不到参数一律 FAIL（不把"没找到"当成"没问题"）。用 ast 精确取调用默认值，
不用正则，避免跨行调用被漏掉或被同名字符串误命中。
"""
import argparse
import ast
import json
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

# (参考类型, 生产者源码, 生产者参数, 消费者源码, 消费者参数, 生产 manifest, 消费 manifest)
WIRING = (
    ('v9.route/1',
     'navigation/algorithms/planning/global/spatial/support/topic_node.py', 'route_topic',
     'navigation/algorithms/planning/local/spatial/local_native/ros_node.py', 'route_topic',
     'manifest_global3d_topic.json', 'manifest_local_native.json'),
    ('v9.waypoint_stream/1',
     'navigation/algorithms/planning/global/spatial/far/far_node.py', 'waypoint_stream_topic',
     'navigation/algorithms/planning/local/spatial/local_native/ros_node.py', 'waypoint_stream_topic',
     'manifest_global_far.json', 'manifest_local_native.json'),
    ('v9.trajectory/1',
     None, None,
     'navigation/algorithms/planning/local/spatial/local_native/ros_node.py', 'trajectory_ref_topic',
     None, 'manifest_local_native.json'),
)

MANDIR = ROOT / 'navigation/platform/nav_platform/framework/fixtures/manifests'


def param_defaults(source):
    """{参数名: 默认值}；同一参数出现多个不同默认值时记为冲突集合，调用方据此判 FAIL。"""
    # 被解析的节点源码里可能有历史无效转义（如正则里的 '\|'），ast.parse 会发 SyntaxWarning。
    # 那是被读文件的问题，不是本探针的判据；静默掉，避免污染 stdout 把 JSON 打坏。
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', SyntaxWarning)
        tree = ast.parse(Path(source).read_text(encoding='utf-8'))
    found = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (isinstance(func, ast.Attribute) and func.attr == 'get_param'):
            continue
        if len(node.args) < 2:
            continue
        name, default = node.args[0], node.args[1]
        if not (isinstance(name, ast.Constant) and isinstance(name.value, str)):
            continue
        if not (isinstance(default, ast.Constant) and isinstance(default.value, str)):
            continue
        if not name.value.startswith('~'):
            continue
        found.setdefault(name.value[1:], set()).add(default.value)
    return found


def manifest_topic(name, schema, direction, mandir=None):
    """manifest 内指定 schema 的端口 topic；文件或端口不存在返回 None。

    文件缺失不抛异常：这是"声明没落地"的一种形态，应由调用方按 FAIL 报出来，
    而不是让探针自己 traceback 崩掉——崩掉的探针只能证明它坏了，证明不了接线。
    """
    try:
        data = json.loads(((mandir or MANDIR) / name).read_text(encoding='utf-8'))
    except OSError:
        return None
    for port in data['ports'][direction]:
        if port.get('schema') == schema:
            return port.get('topic')
    return None


def check_one(schema, prod_src, prod_param, cons_src, cons_param, prod_man, cons_man,
              mandir=None):
    rows = []
    ok = True

    prod_default = cons_default = None
    if prod_src:
        defaults = param_defaults(ROOT / prod_src)
        values = defaults.get(prod_param, set())
        if len(values) == 1:
            prod_default = next(iter(values))
        else:
            ok = False
            rows.append(('生产者默认值', prod_src, sorted(values) or '未找到'))
    defaults = param_defaults(ROOT / cons_src)
    values = defaults.get(cons_param, set())
    if len(values) == 1:
        cons_default = next(iter(values))
    else:
        ok = False
        rows.append(('消费者默认值', cons_src, sorted(values) or '未找到'))

    if prod_default and cons_default and prod_default != cons_default:
        ok = False
        rows.append(('默认值不一致', '%s vs %s' % (prod_default, cons_default), 'FAIL'))

    prod_topic = manifest_topic(prod_man, schema, 'outputs', mandir) if prod_man else None
    cons_topic = manifest_topic(cons_man, schema, 'inputs', mandir)
    if prod_man and prod_topic is None:
        ok = False
        rows.append(('生产者 manifest 无该参考端口（或文件缺失）', prod_man, 'FAIL'))
    if cons_topic is None:
        ok = False
        rows.append(('消费者 manifest 无该参考端口（或文件缺失）', cons_man, 'FAIL'))
    if prod_topic and cons_topic and prod_topic != cons_topic:
        ok = False
        rows.append(('manifest 两端不一致', '%s vs %s' % (prod_topic, cons_topic), 'FAIL'))
    if prod_topic and cons_default and prod_topic != cons_default:
        ok = False
        rows.append(('生产 topic ≠ 消费默认', '%s vs %s' % (prod_topic, cons_default), 'FAIL'))
    if cons_topic and cons_default and cons_topic != cons_default:
        ok = False
        rows.append(('消费 topic ≠ 消费默认', '%s vs %s' % (cons_topic, cons_default), 'FAIL'))

    # 生产端缺失（契约已立、生成者未落地）要显式标注，不能让读者把"只对了一半"看成整链通过。
    status = 'wired' if ok and prod_src else ('consumer_only' if ok else 'fail')
    return {
        'schema': schema,
        'status': status,
        'producer_default': prod_default,
        'consumer_default': cons_default,
        'manifest_producer_topic': prod_topic,
        'manifest_consumer_topic': cons_topic,
        'ok': ok,
        'failures': rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', help='结果 JSON 落盘路径（验收探针必须落盘）')
    parser.add_argument('--mandir', help='manifest 目录（默认 framework/fixtures/manifests，供注入自测）')
    args = parser.parse_args(argv)

    mandir = Path(args.mandir) if args.mandir else None
    results = [check_one(*item, mandir=mandir) for item in WIRING]
    ok = all(item['ok'] for item in results)
    report = {'ok': ok, 'wiring': results}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + '\n', encoding='utf-8')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
