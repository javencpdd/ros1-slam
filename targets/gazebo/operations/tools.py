"""Managed x86 simulation tool runs for the console task API.

Only task catalog entries can invoke these profiles; there is no public stack
start/stop endpoint.  Each run starts the required simulation profile, waits
for the declared duration, records optional bag tools, then stops in
reverse order.  Real-robot profiles are intentionally absent.
"""
from __future__ import annotations

MAPPING_WORLDS = (
    {'id': 'm1_world.world', 'label': 'm1_world（稀障平地）',
     'path': 'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/m1_world.world'},
    {'id': 'm1_world_v2.world', 'label': 'm1_world_v2',
     'path': 'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/m1_world_v2.world'},
    {'id': 'demo_two_floor.world', 'label': 'demo_two_floor',
     'path': 'subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/demo_two_floor.world'},
    {'id': 'open.world', 'label': 'two_floor_nav open',
     'path': 'subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/worlds/open.world'},
)

CORRIDOR_WORLDS = MAPPING_WORLDS[:2]

TOOL_SPECS = {
    'mapping_save': {
        'label': '手动建图并保存 PCD（自由建图）',
        'description': '仅手动遥控：启动所选仿真世界 + super_lio + 安全 mux，由 Console 后端遥控驱动，结束建图时保存原始 PCD 到 data/gazebo/collections/<世界>/<mapYYYYMMDDNN>/',
        'stacks': ('sim_m1', 'mapping_save', 'mapping_mux'),
        'supports_bag': True,
        'default_duration_s': None,
        'supports_manual': True,
        'manual_only': True,
        'worlds': MAPPING_WORLDS,
        'default_world': 'm1_world.world',
    },
    'mapping_auto': {
        'label': '固定自动建图（m1 走廊）',
        'description': '固定测试：启动 m1 走廊世界 + super_lio + mapping_drive 自动前进/掉头返回，按时长停止并归档原始 PCD',
        'stacks': ('sim_m1', 'mapping_save', 'mapping_mux'),
        'motion_stack': 'mapping_drive',
        'motion_worlds': ('m1_world.world', 'm1_world_v2.world'),
        'supports_bag': True,
        'default_duration_s': 60,
        'worlds': CORRIDOR_WORLDS,
        'default_world': 'm1_world.world',
    },
    'stairstudy': {
        'label': '测试资产场观察（test_yard）',
        'description': '启动统一测试场 test_yard（8 件单资产同场）并记录，不判正式 PASS',
        'stacks': ('stairstudy',),
        'supports_bag': True,
        'default_duration_s': 15,
    },
    'loc_sim_hdl': {
        'label': 'HDL 仿真定位（loc_sim_hdl）',
        'description': '启动 HDL 仿真定位链并观测 /hdl_odom、/hdl_odom_gated 与日志；R5-01 发散阻塞在册，不代表定位通过',
        'stacks': ('loc_sim_hdl',),
        'supports_bag': True,
        'default_duration_s': 15,
    },
}


def tool_options():
    options = []
    for tool, spec in TOOL_SPECS.items():
        option = {'id': tool, 'label': spec['label'],
                  'supports_bag': spec['supports_bag']}
        if spec.get('default_duration_s') is not None:
            option['default_duration_s'] = spec['default_duration_s']
        if spec.get('supports_manual'):
            option['supports_manual'] = True
        if spec.get('manual_only'):
            option['manual_only'] = True
        if spec.get('worlds'):
            option['worlds'] = [dict(item) for item in spec['worlds']]
            option['default_world'] = spec['default_world']
        options.append(option)
    return options


def validate_tool_request(request):
    if not isinstance(request, dict):
        raise ValueError('tool request must be an object')
    tool = request.get('tool')
    spec = TOOL_SPECS.get(tool)
    if spec is None:
        raise ValueError('unsupported simulation tool: %r' % (tool,))
    manual = request.get('manual', False)
    if not isinstance(manual, bool):
        raise ValueError('manual must be a boolean')
    if manual and not spec.get('supports_manual'):
        raise ValueError('manual mode is not supported by %s' % tool)
    if spec.get('manual_only') and not manual:
        raise ValueError('%s is manual-only (manual=true required)' % tool)
    if manual:
        if request.get('duration_s') not in (None, ''):
            raise ValueError('duration_s is not allowed with manual=true')
        duration = None
    else:
        duration = request.get('duration_s', spec.get('default_duration_s'))
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            raise ValueError('duration_s must be a number')
        duration = float(duration)
        if not (5 <= duration <= 300):
            raise ValueError('duration_s must be in 5..300')
    record_bag = request.get('record_bag', False)
    if not isinstance(record_bag, bool):
        raise ValueError('record_bag must be a boolean')
    if record_bag and not spec['supports_bag']:
        raise ValueError('record_bag is not supported by %s' % tool)
    result = {
        'tool': tool,
        'manual': manual,
        'duration_s': duration,
        'record_bag': record_bag,
    }
    if spec.get('worlds'):
        allowed = {item['id'] for item in spec['worlds']}
        world = request.get('world', spec.get('default_world'))
        if world not in allowed:
            raise ValueError('world not supported by %s: %r' % (tool, world))
        result['world'] = world
    elif request.get('world') not in (None, ''):
        raise ValueError('world is not supported by %s' % tool)
    return result


def execute_tool(request, stacks, start_stack, stop_stack, stack_log, log,
                 sleep, manual_event=None, stop_event=None):
    """Run one simulation tool request and return a JSON-serializable result."""
    validated = validate_tool_request(request)
    tool = validated['tool']
    spec = TOOL_SPECS[tool]
    order = list(spec['stacks'])
    if (spec.get('motion_stack') and validated.get('world') in
            (spec.get('motion_worlds') or ())):
        order.append(spec['motion_stack'])
    if validated['record_bag']:
        order.append('bag_record')
    for name in order:
        if name not in stacks:
            raise ValueError('simulation stack missing: %s' % name)
    started = []
    failures = []
    stop_results = []
    stopped = False
    log('tool=%s world=%s manual=%s duration_s=%s record_bag=%s'
        % (tool, validated.get('world') or '—', validated['manual'],
           validated['duration_s'], validated['record_bag']))
    try:
        for name in order:
            if stop_event is not None and stop_event.is_set():
                log('stop requested before starting %s' % name)
                stopped = True
                break
            selected_world = (validated.get('world')
                              if name == 'sim_m1' and validated.get('world') else None)
            if selected_world:
                ok, message = start_stack(stacks[name], selected_world=selected_world)
            else:
                ok, message = start_stack(stacks[name])
            log('start %s: %s (%s)' % (name, 'ok' if ok else 'FAIL', message))
            if not ok:
                raise RuntimeError('start %s failed: %s' % (name, message))
            started.append(name)
        if stopped:
            pass
        elif validated['manual']:
            if manual_event is None:
                raise ValueError('manual tool run requires stop event')
            log('manual mapping running; waiting for stop request')
            while not manual_event.wait(0.5):
                continue
            stopped = True
            log('manual stop requested')
        elif stop_event is not None:
            stopped = bool(stop_event.wait(validated['duration_s']))
            if stopped:
                log('stop requested before duration elapsed')
        else:
            sleep(validated['duration_s'])
    except Exception as error:  # noqa: BLE001
        failures.append(str(error))
    finally:
        for name in reversed(started):
            ok, message = stop_stack(stacks[name], cascade=False)
            log('stop %s: %s (%s)' % (name, 'ok' if ok else 'FAIL', message))
            stop_results.append({'stack': name, 'ok': bool(ok), 'message': message})
            if not ok:
                failures.append('stop %s failed: %s' % (name, message))
    logs = {}
    for name in started:
        try:
            logs[name] = stack_log(stacks[name], 80)
        except Exception as error:  # noqa: BLE001
            logs[name] = 'log unavailable: %s' % error
    if tool == 'mapping_auto' and not stopped and not failures:
        drive_log = logs['mapping_drive']
        if isinstance(drive_log, list):
            drive_log = '\n'.join(drive_log)
        if '[mapping_drive] returned to start' not in drive_log:
            failures.append('automatic drive incomplete (no return to start)')
    return {
        'ok': not failures,
        'tool': tool,
        'label': spec['label'],
        'world': validated.get('world') or '',
        'manual': validated['manual'],
        'duration_s': validated['duration_s'],
        'record_bag': validated['record_bag'],
        'stacks': order,
        'stop_results': stop_results,
        'failures': failures,
        'stopped': bool(stopped),
        'logs': logs,
    }
