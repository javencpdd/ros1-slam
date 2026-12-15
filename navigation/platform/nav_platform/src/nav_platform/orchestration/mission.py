"""Mission task helpers: ordered goals and the BT mission wire format."""
from __future__ import annotations

import math


def goals(task):
    value = task.get('goals')
    if value is None:
        return [task['goal']]
    if not isinstance(value, list) or not value:
        raise ValueError('goals must be a non-empty list')
    return value


def _num(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(name)
    if not math.isfinite(number):
        raise ValueError(name)
    return number


TOKEN_CHARS = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-')


def _token(value, name):
    """身份串只允许 [A-Za-z0-9_.:-] 且不超过 64 字符（BT 侧同规则，超了会被拒）。"""
    if not isinstance(value, str) or not value or len(value) > 64:
        raise ValueError(name)
    if any(ch not in TOKEN_CHARS for ch in value):
        raise ValueError(name)
    return value


def goal_wire(goal, index, total, identity):
    """Pose + policy + identity in one flat string (BT /nav/bt/goal_mission).

    ★身份是必填的★：BT 侧准入要求 req/mission/session/robot/kind/rev/seq 齐全，
    缺一项就 `E_TASK_FIELD_MISSING` 拒收。这里不再提供"只发位姿"的默认值 ——
    那等于让生产者绕过准入（2026-12-01 一轮 L1 实测：旧产物 4/4 被拒）。
    """
    if not isinstance(index, int) or index < 1 or not isinstance(total, int) or total < 1:
        raise ValueError('index/total')
    if not isinstance(identity, dict):
        raise ValueError('identity')
    mission_id = _token(identity.get('mission'), 'mission')
    session = _token(identity.get('session'), 'session')
    robot = _token(identity.get('robot'), 'robot')
    # 默认 request 必须带 session：否则两次运行的同一条任务会互判重复（静默丢任务）。
    request_id = _token(identity.get('request') or '%s-%s-%d' % (mission_id, session, index),
                        'request')
    revision = identity.get('revision', 1)
    sequence = identity.get('sequence', index)
    generation = identity.get('generation', 0)
    for value, name in ((revision, 'revision'), (sequence, 'sequence'), (generation, 'generation')):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(name)
    x, y, z = (_num(v, 'xyz') for v in goal['xyz'])
    yaw = _num(goal.get('yaw', 0.0), 'yaw')
    parts = ['req=' + request_id, 'mission=' + mission_id, 'session=' + session,
             'robot=' + robot, 'gen=%d' % generation, 'kind=pose',
             'rev=%d' % revision, 'seq=%d' % sequence,
             'x=%.6f' % x, 'y=%.6f' % y, 'z=%.6f' % z, 'yaw=%.6f' % yaw,
             'index=%d' % index, 'total=%d' % total]
    if goal.get('dwell_s') is not None:
        parts.append('dwell=%.3f' % _num(goal['dwell_s'], 'dwell'))
    timeout = goal.get('arrival_timeout_s', goal.get('timeout_s'))
    if timeout is not None:
        parts.append('arrival=%.3f' % _num(timeout, 'arrival'))
    if goal.get('path_timeout_s') is not None:
        parts.append('path=%.3f' % _num(goal['path_timeout_s'], 'path'))
    if goal.get('retry_max') is not None:
        retry = goal['retry_max']
        if not isinstance(retry, int) or isinstance(retry, bool) or retry < 0:
            raise ValueError('retry')
        parts.append('retry=%d' % retry)
    label = goal.get('label')
    if label is not None:
        if (not isinstance(label, str) or not label or len(label) > 80
                or any(ch in label for ch in ';=\n')):
            raise ValueError('label')
        parts.append('label=' + label)
    return ';'.join(parts)
