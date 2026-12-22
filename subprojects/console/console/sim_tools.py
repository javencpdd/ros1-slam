"""Managed x86 simulation tool runs for the console task API.

Only task catalog entries can invoke these profiles; there is no public stack
start/stop endpoint.  Each run starts the required simulation profile, waits
for the declared duration, records optional bag/voxel tools, then stops in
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

TOOL_SPECS = {
    'mapping_save': {
        'label': '建图并保存 PCD（super_lio）',
        'description': '启动所选仿真世界 + super_lio 建图并保存原始 PCD 到 data/maps/collections/<世界>/<mapYYYYMMDDNN>/',
        'stacks': ('sim_m1', 'mapping_save'),
        'motion_stack': 'mapping_drive',
        'motion_worlds': ('m1_world.world', 'm1_world_v2.world'),
        'supports_bag': True,
        'supports_voxel': True,
        'default_duration_s': 15,
        'supports_manual': True,
        'worlds': MAPPING_WORLDS,
        'default_world': 'm1_world.world',
    },
    'stairstudy': {
        'label': '测试资产场观察（test_yard）',
        'description': '启动统一测试场 test_yard（8 件单资产同场）并记录，不判正式 PASS',
        'stacks': ('stairstudy',),
        'supports_bag': True,
        'supports_voxel': False,
        'default_duration_s': 15,
    },
    'loc_sim_hdl': {
        'label': 'HDL 仿真定位（loc_sim_hdl）',
        'description': '启动 HDL 仿真定位链并观测 /hdl_odom、/hdl_odom_gated 与日志；R5-01 发散阻塞在册，不代表定位通过',
        'stacks': ('loc_sim_hdl',),
        'supports_bag': True,
        'supports_voxel': True,
        'default_duration_s': 15,
    },
}


def tool_options():
    options = []
    for tool, spec in TOOL_SPECS.items():
        option = {'id': tool, 'label': spec['label'],
                  'supports_bag': spec['supports_bag'],
                  'supports_voxel': spec['supports_voxel'],
                  'default_duration_s': spec['default_duration_s']}
        if spec.get('supports_manual'):
            option['supports_manual'] = True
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
    if manual:
        if request.get('duration_s') not in (None, ''):
            raise ValueError('duration_s is not allowed with manual=true')
        duration = None
    else:
        duration = request.get('duration_s', spec['default_duration_s'])
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            raise ValueError('duration_s must be a number')
        duration = float(duration)
        if not (5 <= duration <= 300):
            raise ValueError('duration_s must be in 5..300')
    record_bag = request.get('record_bag', False)
    voxel_stream = request.get('voxel_stream', False)
    if not isinstance(record_bag, bool) or not isinstance(voxel_stream, bool):
        raise ValueError('record_bag/voxel_stream must be booleans')
    if record_bag and not spec['supports_bag']:
        raise ValueError('record_bag is not supported by %s' % tool)
    if voxel_stream and not spec['supports_voxel']:
        raise ValueError('voxel_stream is not supported by %s' % tool)
    result = {
        'tool': tool,
        'manual': manual,
        'duration_s': duration,
        'record_bag': record_bag,
        'voxel_stream': voxel_stream,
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
                 sleep, manual_event=None):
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
    if validated['voxel_stream']:
        order.append('voxel_stream')
    for name in order:
        if name not in stacks:
            raise ValueError('simulation stack missing: %s' % name)
    started = []
    failures = []
    stop_results = []
    log('tool=%s world=%s manual=%s duration_s=%s record_bag=%s voxel_stream=%s'
        % (tool, validated.get('world') or '—', validated['manual'],
           validated['duration_s'], validated['record_bag'],
           validated['voxel_stream']))
    try:
        for name in order:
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
        if validated['manual']:
            if manual_event is None:
                raise ValueError('manual tool run requires stop event')
            log('manual mapping running; waiting for stop request')
            while not manual_event.wait(0.5):
                continue
            log('manual stop requested')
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
    return {
        'ok': not failures,
        'tool': tool,
        'label': spec['label'],
        'world': validated.get('world') or '',
        'manual': validated['manual'],
        'duration_s': validated['duration_s'],
        'record_bag': validated['record_bag'],
        'voxel_stream': validated['voxel_stream'],
        'stacks': order,
        'stop_results': stop_results,
        'failures': failures,
        'logs': logs,
    }
