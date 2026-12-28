"""Static Support planning. No dispatch or motion authority."""
import hashlib
import math

from targets.lite3.maps.site import check
from targets.lite3.paths import GRAPH
from nav_platform.assembly.config import load_yaml
import support_planner


def parameters():
    graph, _ = load_yaml(GRAPH)
    check(graph['execution_mode'] == 'real_robot' and graph['robot_id'] == 'robot',
          '需要 Lite3 真机导航配置')
    node = next(i for i in graph['instances'] if i['id'] == 'global')
    check(node['component'] == 'nav.fw.global3d_topic', '当前预览只支持 Support 全局规划器')
    return {k: node['params'][k] for k in
            ('budget', 'min_clearance_m', 'robot_radius_m', 'robot_height_m')}


def preview(survey, task):
    check(hashlib.sha256(survey.path.read_bytes()).hexdigest() == survey.digest,
          '现场地图已更新，请重启编辑台并重新选点')
    if survey.pair_reader:
        _, _, digest = survey.pair_reader()
        check(digest == survey.digest, '现场地图对已更新，请重新核对')
    survey.validate_draft(task)
    stops, laps, prev = task['stops'], task['laps'], task['start']
    start = survey.pose(prev)
    paths, cache = [], {}
    distance = 0
    for i, point in enumerate(stops * laps, 1):
        end = survey.pose(point)
        key = (start, prev['layer'], end, point['layer'])
        # WaitArrival in navigate_with_planner.xml is 0.2 m.
        check(math.dist(start, end) > .2, '第 %d 次到访与前一点过近' % i)
        if key not in cache:
            try:
                route = support_planner.plan(survey.mapping, start, end, **survey.params,
                                             start_surface_id=prev['layer'],
                                             goal_surface_id=point['layer'])
            except support_planner.PlannerError as error:
                raise ValueError('第 %d 段不可用 · %s' % (i, error)) from error
            cache[key] = route
            paths.append(route['path'])
        distance += cache[key]['length']
        prev, start = point, end
    return dict(paths=paths, distance_m=round(distance, 2), visits=len(stops) * laps,
                dwell_s=sum(p['dwell_s'] for p in stops) * laps)
