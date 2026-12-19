"""Managed x86 simulation tool runs for the console task API.

Only task catalog entries can invoke these profiles; there is no public stack
start/stop endpoint.  Each run starts the required simulation profile, waits
for the declared duration, records optional bag/voxel tools, then stops in
reverse order.  Real-robot profiles are intentionally absent.
"""
from __future__ import annotations

TOOL_SPECS = {
    'mapping_save': {
        'label': '建图并保存 PCD（super_lio / m1_world）',
        'description': '启动 m1_world + super_lio 建图并保存原始 PCD 到 data/console/saved_maps/archive/',
        'stacks': ('sim_m1', 'mapping_save'),
        'supports_bag': True,
        'supports_voxel': True,
        'default_duration_s': 15,
    },
    'stairstudy': {
        'label': '测试资产场观察（test_yard）',
        'description': '启动统一测试场 test_yard（8 件单资产同场）并记录，不判正式 PASS',
        'stacks': ('stairstudy',),
        'supports_bag': True,
        'supports_voxel': False,
        'default_duration_s': 15,
    },
    'sim_nist_s020x170': {
        'label': 'NIST 楼梯 120 观察（0.20×0.17，仅世界）',
        'description': '启动 NIST 楼梯 120 缩放世界（无机器人/点云），仅观察调试，不判正式 PASS',
        'stacks': ('sim_nist_s020x170',),
        'supports_bag': False,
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
    return [
        {'id': tool, 'label': spec['label'],
         'supports_bag': spec['supports_bag'],
         'supports_voxel': spec['supports_voxel'],
         'default_duration_s': spec['default_duration_s']}
        for tool, spec in TOOL_SPECS.items()
    ]


def validate_tool_request(request):
    if not isinstance(request, dict):
        raise ValueError('tool request must be an object')
    tool = request.get('tool')
    spec = TOOL_SPECS.get(tool)
    if spec is None:
        raise ValueError('unsupported simulation tool: %r' % (tool,))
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
    return {
        'tool': tool,
        'duration_s': duration,
        'record_bag': record_bag,
        'voxel_stream': voxel_stream,
    }


def execute_tool(request, stacks, start_stack, stop_stack, stack_log, log,
                 sleep):
    """Run one simulation tool request and return a JSON-serializable result."""
    validated = validate_tool_request(request)
    tool = validated['tool']
    spec = TOOL_SPECS[tool]
    order = list(spec['stacks'])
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
    log('tool=%s duration_s=%s record_bag=%s voxel_stream=%s'
        % (tool, validated['duration_s'], validated['record_bag'],
           validated['voxel_stream']))
    try:
        for name in order:
            ok, message = start_stack(stacks[name])
            log('start %s: %s (%s)' % (name, 'ok' if ok else 'FAIL', message))
            if not ok:
                raise RuntimeError('start %s failed: %s' % (name, message))
            started.append(name)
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
        'duration_s': validated['duration_s'],
        'record_bag': validated['record_bag'],
        'voxel_stream': validated['voxel_stream'],
        'stacks': order,
        'stop_results': stop_results,
        'failures': failures,
        'logs': logs,
    }
