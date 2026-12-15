"""Assembly plan -> existing ProcessRunner/Orchestrator (F3).

No ROS import: the default command builder emits rosrun/roslaunch argv; tests
inject a fake command factory so start/ready/stop/cleanup can be verified with
plain subprocesses.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str((Path(__file__).resolve().parents[1] / 'orchestrator').resolve()))
from nav_platform.runtime import session as orch  # noqa: E402
from nav_platform.runtime.process_runner import ProcessRunner  # noqa: E402

from nav_platform.assembly import safety
from nav_platform.assembly import render
from nav_platform.assembly import execution
from nav_platform.assembly.config import FrameworkError, load_yaml  # noqa: E402


def _resolve_launch(package, launch_file):
    """Return an absolute launch path when rospack can find it.

    roslaunch <pkg> <nested/file.launch> only resolves basenames; the
    generated skeleton uses $(find pkg)/<file>, so the real command
    must use the same absolute path rather than fail at launch time.
    """
    rospack = shutil.which('rospack')
    if not rospack:
        return None
    try:
        root = subprocess.check_output(
            [rospack, 'find', package], text=True,
            stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    candidate = Path(root) / launch_file
    return str(candidate) if candidate.is_file() else None


def _resolve_node(package, node_type):
    """解析到唯一可执行文件的绝对路径；失败返回 None（调用方退回 rosrun）。"""
    try:
        import roslib.packages as packages
        found = packages.find_node(package, node_type)
        # 只有“同名可执行出现在多条包路径”时才需要绝对化；唯一时保留 rosrun，
        # 既保持原有命令形态，也避免把唯一包的启动方式一并改掉。
        return found[0] if found and len(found) > 1 else None
    except Exception:                                # noqa: BLE001
        return None


def default_command(instance, component, execution_context=None):
    """Return (argv, ready_marker) for a plan instance."""
    instance = dict(instance)
    instance['params'] = execution.check_component(instance, component, execution_context, load_yaml)
    spec = component['launch']
    namespace = instance.get('namespace')
    if spec['kind'] == 'nodelet_group':
        lines = ['<?xml version="1.0"?>', '<launch>']
        lines.extend(render.nodelet_group_lines(
            instance['id'], spec, namespace, instance.get('params', {})))
        lines.extend(['</launch>', ''])
        handle = tempfile.NamedTemporaryFile(
            'w', prefix='nav_nodelet_group_', suffix='.launch', delete=False,
            encoding='utf-8')
        handle.write('\n'.join(lines))
        handle.close()
        return ['roslaunch', handle.name], spec.get('ready_marker')
    if spec['kind'] == 'include':
        if namespace:
            raise FrameworkError('E_RUNTIME_NAMESPACE',
                                 '%s: include cannot take a namespace' % instance['id'])
        args = dict(spec.get('args', {}))
        args.update(instance.get('params', {}))
        target = _resolve_launch(spec['package'], spec['launch_file'])
        command = (['roslaunch', target] if target else
                   ['roslaunch', spec['package'], spec['launch_file']])
        for key in sorted(args):
            value = args[key]
            if isinstance(value, bool):
                text = 'true' if value else 'false'
            elif isinstance(value, (dict, list)):
                text = json.dumps(value, separators=(',', ':'))
            else:
                text = str(value)
            command.append('%s:=%s' % (key, text))
        return command, spec.get('ready_marker')
    if spec['kind'] == 'plugin':
        node_name = re.sub(r'[^A-Za-z0-9_]', '_',
                           instance.get('runtime_name') or instance['id'])
        command = ['rosrun', spec['package'], 'nodelet', 'standalone', spec['plugin'],
                   '__name:=' + node_name]
    else:
        # ★不要用 `rosrun pkg type`★：本机 ROS_PACKAGE_PATH 同时含 .profiles 与
        # ws/src 时 rosrun 会弹交互式选择（非唯一可执行），子进程直接失败。
        # 先解析绝对路径；解析不到才退回 rosrun。
        executable = _resolve_node(spec['package'], spec['type'])
        command = [executable] if executable else ['rosrun', spec['package'], spec['type']]
        # ★节点名必须与图/roslaunch 一致★：直接跑脚本会落到可执行文件名
        #（例如 nav_localization_source），私有参数与 /node 名全对不上。
        if executable and not any(item.startswith('__name:=') for item in command):
            command.append('__name:=' + re.sub(
                r'[^A-Za-z0-9_]', '_', instance.get('runtime_name') or instance['id']))
        if instance.get('runtime_name'):
            command.append('__name:=' + re.sub(
                r'[^A-Za-z0-9_]', '_', instance['runtime_name']))
    if namespace:
        command.append('__ns:=' + namespace)
    for key in sorted(instance.get('params', {})):
        value = instance['params'][key]
        if isinstance(value, bool):
            text = 'true' if value else 'false'
        elif isinstance(value, (dict, list)):
            text = json.dumps(value, separators=(',', ':'))
        else:
            text = str(value)
        command.append('_%s:=%s' % (key, text))
    for item in spec.get('remap', []):
        command.append('%s:=%s' % (item['from'], item['to']))
    if instance.get('config') or spec.get('param_files'):
        # rosrun cannot load YAML and roslaunch cannot resolve nested node
        # paths, so preload the private parameters and then exec rosrun.
        node_name = re.sub(r'[^A-Za-z0-9_]', '_',
                           instance.get('runtime_name') or instance['id'])
        if not any(item.startswith('__name:=') for item in command):
            command.append('__name:=' + node_name)
        payload = {'name': node_name, 'namespace': namespace,
                   'config_path': instance.get('config'),
                   'param_files': ['%s:%s' % (spec['package'], item)
                                       for item in spec.get('param_files', [])],
                   'params': instance.get('params', {}),
                   'argv': command}
        handle = tempfile.NamedTemporaryFile(
            'w', prefix='nav_param_exec_', suffix='.json', delete=False,
            encoding='utf-8')
        json.dump(payload, handle, ensure_ascii=False)
        handle.close()
        # 以模块方式起：param_exec 在 G15 迁到 nav_platform/adapters/，写死 HERE/param_exec.py
        # 会指向 runtime 目录下的不存在文件（安装态实测 E_ORCH_READY_TIMEOUT: local）。
        return (['python3', '-m', 'nav_platform.adapters.param_exec', handle.name],
                spec.get('ready_marker'))
    return command, spec.get('ready_marker')


def resolve_roles(plan, catalog, execution_modes=(), robot_id=None):
    """把"只声明角色"的实例解成具体组件（R2-05 A 项的生产入口）。

    装配图里可以写 `role: global_planner`（配 `prefer`/`requires`/`exclude`）而不写
    `component:`：具体是哪个后端由清单与能力决定，换后端不必改图，也不许把算法名字
    焊进装配。已经是 `component:` 的实例原样通过（兼容既有图）。

    选择失败会带归因抛出（`E_SELECT_*`），不会退回"按名字取第一个"。
    """
    import copy as _copy

    from nav_platform.assembly import execution as _execution

    resolved = _copy.deepcopy(plan)
    # 上下文缺省从计划顶层取：图里写了 execution_mode/robot_id，解析时就必须用上，
    # 否则同一个图换个入口就会选到 real_robot 组件（三轮 L1 的反例）。
    if not execution_modes:
        mode = resolved.get('execution_mode')
        execution_modes = (mode,) if mode else ()
    if robot_id is None:
        robot_id = resolved.get('robot_id')
    changed = False
    for instance in resolved.get('instances', []):
        if instance.get('component'):
            continue
        role = instance.get('role')
        if not role:
            raise FrameworkError('E_EXEC_INSTANCE',
                                 'instance %s has neither component nor role' % instance.get('id'))
        component_id, _ = _execution.select_component(
            catalog, [role], capabilities=instance.get('requires'),
            execution_modes=execution_modes or (), exclude=instance.get('exclude') or (),
            prefer=instance.get('prefer'), robot_id=instance.get('robot_id') or robot_id)
        component = catalog['components'][component_id]
        declared_robot = (component.get('execution') or {}).get('robot_id')
        target_robot = instance.get('robot_id') or robot_id
        if target_robot is None and declared_robot not in (None, ''):
            # 计划没声明机器人身份，而候选绑定具体机器人 ⇒ 不许替它默认。
            raise FrameworkError('E_SELECT_ROBOT',
                                 'instance %s: component %s is bound to robot %s but the plan '
                                 'declares no robot_id' % (instance.get('id'), component_id,
                                                           declared_robot))
        instance['component'] = component_id
        instance['launch'] = _copy.deepcopy(component['launch'])
        instance['component_sha256'] = _execution.component_digest(component)
        changed = True
    if changed:
        resolved['execution_sha256'] = _execution.plan_binding(resolved)
        payload = {key: value for key, value in resolved.items() if key != 'digest'}
        import hashlib as _hashlib
        import json as _json
        text = _json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        resolved['digest'] = _hashlib.sha256(text.encode()).hexdigest()
    return resolved


def build_specs(plan, catalog):
    specs = []
    for instance in plan['instances']:
        component = catalog['components'][instance['component']]
        specs.append(orch.ComponentSpec(instance['id'], component['roles'],
                                        stop_method=component['stop'],
                                        resources=component.get('resources', [])))
    return specs


class Assembly:
    """Start an assembly plan through Orchestrator; stop/health are idempotent."""

    def __init__(self, plan, catalog, command_factory=None, budget=None,
                 ready_timeout=10.0, run_timeout=None, execution_modes=(), robot_id=None):
        # ★角色解析在构造期完成★：之后所有校验/启动都只看"已解析"的计划，
        # 避免出现"校验时按角色、启动时按组件"两套解释。
        plan = resolve_roles(plan, catalog, execution_modes=execution_modes, robot_id=robot_id)
        self.plan = plan
        self.catalog = catalog
        self.command_factory = command_factory or default_command
        self.budget = dict(budget or {})
        self.ready_timeout = ready_timeout
        self.run_timeout = run_timeout
        self.engine = None
        self.task = None
        self.runners = {}
        self.started = False

    def start(self):
        if self.started:
            raise FrameworkError('E_RUNTIME_STARTED', self.plan['name'])
        execution.check_plan(self.plan, self.catalog, load_yaml)
        safety.check_plan(self.plan, self.catalog)
        specs = build_specs(self.plan, self.catalog)
        runners = {}
        for instance in self.plan['instances']:
            component = self.catalog['components'][instance['component']]
            command, marker = self.command_for(instance, component)
            runners[instance['id']] = ProcessRunner(
                next(spec for spec in specs if spec.id == instance['id']),
                command, ready_marker=marker)
        engine = orch.Orchestrator(self.budget)
        task = engine.submit(self.plan['name'], specs)
        self.engine, self.task, self.runners = engine, task, runners
        try:
            engine.start(task, runners, ready_timeout=self.ready_timeout,
                         run_timeout=self.run_timeout)
        except Exception:
            self.started = False
            raise
        self.started = True
        return task

    def swap(self, catalog, record, new_plan, gate, **kwargs):
        """生产换选入口：把当前活装配交给 `swapsequence.guarded_swap`。

        为什么放在 Assembly 而不是让调用方自己 import：只有 Assembly 持有
        runners/task/engine，能回答“旧件是否退净”“新件是否 ready”；探针和 CLI
        不应各自复制一套装配生命周期。命令所有者换选必须走这里，禁止直接
        `hotswap.apply` 跳过撤许可/停稳。
        """
        if not self.started:
            raise FrameworkError('E_RUNTIME_NOT_STARTED', self.plan['name'])
        # ★Safety 不能在可换选集合里★：整装配换选会把它一起停掉，
        # 新实例代次从 0 起，撤权/换代次/重新授权全失去连续权威。
        # 必须先把它移出换选集合（常驻进程/外部监督），否则明确拒绝。
        # ★只认 Safety 核心本体★：`cmd3d_mux` 等也声明 safety_arbiter，
        # `safety_candidate_adapter` 名字也带 safety，按角色/子串都会误伤 body。
        embedded = [item.get('id') for item in self.plan.get('instances', [])
                    if item.get('id') == 'safety'
                    or item.get('component') == 'nav.fw.safety_core']
        if embedded:
            raise FrameworkError('E_SWAP_SAFETY_IN_ASSEMBLY',
                                 'safety must be external to the swapped assembly: %s'
                                 % ','.join(str(x) for x in embedded))
        from nav_platform.orchestration.swapsequence import guarded_swap
        return guarded_swap(self, catalog, record, new_plan, gate, **kwargs)

    def command_for(self, instance, component, plan=None):
        checked = execution.check_plan(self.plan if plan is None else plan, self.catalog, load_yaml)
        if self.command_factory is default_command:
            return default_command(instance, component, checked)
        return self.command_factory(instance, component)

    def ready(self):
        return bool(self.runners) and all(r.ready() for r in self.runners.values())

    def health(self):
        if not self.started or self.task.state != orch.TaskState.RUNNING:
            return []
        dead = self.engine.health_check(self.task, self.runners)
        return dead

    def stop(self):
        if self.engine is not None and self.task is not None:
            if self.task.state == orch.TaskState.RUNNING:
                self.engine.cancel(self.task, self.runners)
            for runner in self.runners.values():
                try:
                    runner.reap()
                except orch.OrchestratorError:
                    pass
        self.started = False

    @property
    def stop_record(self):
        return list(self.task.stop_record) if self.task is not None else []
