"""适配器信息损失声明（22 号 流程4）＋组合样例矩阵（R648）。

流程4 原文：「选择明确登记的适配器；显示其信息损失与有效域，不擅自插入有损转换。」
本件把各适配器的**已证损失**显式声明（证据指针回指 mode3 探针与 R616 历史判读），
并枚举合法组合样例矩阵（定位×控制×全局全链过筛：compose＋wiring＋lock）。
估计与真值分开（A6）：损失声明只描述适配面，不混入真值通道语义。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str((Path(__file__).resolve().parents[1] / 'composer').resolve()))
sys.path.insert(0, str((Path(__file__).resolve().parents[1] / 'registry').resolve()))
_SRC = Path(__file__).resolve().parents[2]  # 脚本方式运行时定位正式包
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
from nav_platform.assembly import composer as comp  # noqa: E402
from nav_platform.adapters import io_match  # noqa: E402

# 逐适配器损失声明（kind/description/domain/evidence 四要素齐；空列表＝接口同形无损）。
# 证据指针只引已证事实：mode3 探针（probe_mode3/R633—R635）与 R616 历史判读。
ADAPTER_LOSSES = {
    'nav.fw.global3d_topic': [],
    'nav.fw.map_file': [],
    'nav.local_planner.scan_planner': [
        {'kind': 'transition_loss',
         'description': '0.5 m 3D 抽稀吞掉短于 0.5 m 的转层（离线弦悬空 0.2 m；运行时坡脚悬空 0.298 m）',
         'domain': '转场 3D 段长 ≥0.5 m',
         'evidence': 'probe_mode3 B2／R633 烟测实测'},
        {'kind': 'profile_loss',
         'description': 'A* 搜索平面只表达单调高度剖面；同高天桥／同 XY 双层列不可表达，优化器兜底会掩盖失败',
         'domain': '单调段内（支撑图切段为主路线）',
         'evidence': 'probe_mode3 C2/C3／R634—R635 运行时实证'},
    ],
    'nav.odometry.faster_lio': [],
    'nav.odometry.slam': [],
    'nav.global_localization.hdl': [],
    'nav.global_localization': [],
    'nav.safety_arbiter': [],
    'nav.local_planner.scan': [],
    'nav.simulator.gazebo': [],
}

# The framework bridge uses the same SCAN planner and inherits its limitations.
ADAPTER_LOSSES['nav.fw.scan_local'] = ADAPTER_LOSSES['nav.local_planner.scan_planner']


def losses(store, component_ids):
    """选中组合的逐适配器损失声明；未声明组件＝E_ADAPTER_UNDECLARED（不许静默无声明）。"""
    report = []
    for component_id in component_ids:
        entry = store.get(component_id)
        if entry is None:
            raise io_match.AdapterError('E_ADAPTER_UNKNOWN_ID', component_id)
        if component_id not in ADAPTER_LOSSES:
            raise io_match.AdapterError('E_ADAPTER_UNDECLARED',
                                        '%s 无损失声明（新适配器必须显式登记，空列表＝声明无损）' % component_id)
        for record in ADAPTER_LOSSES[component_id]:
            for field in ('kind', 'description', 'domain', 'evidence'):
                if not record.get(field, '').strip():
                    raise io_match.AdapterError('E_ADAPTER_UNDECLARED',
                                                '%s 损失声明缺 %s' % (component_id, field))
        report.append({'component': component_id, 'losses': ADAPTER_LOSSES[component_id]})
    return report


# 组合样例矩阵：3D 底栈（map_file + Support topic + scan_local + safety_arbiter）×定位双后端。
# 2026-12-16：DWA/GlobalPlanner/NavFn/map_server.apt 随 2D 残留清理移除，矩阵改用 3D 在册组件。
BASE = ['nav.odometry.faster_lio', 'nav.global_localization', 'nav.fw.map_file',
        'nav.fw.global3d_topic', 'nav.fw.scan_local', 'nav.safety_arbiter']
AXIS_LOCALIZATION = ('nav.global_localization', 'nav.global_localization.hdl')
AXIS_CONTROLLER = ('nav.fw.scan_local',)


def matrix(store):
    """合法组合枚举＋全链过筛（compose＋wiring＋losses＋lock）；负例（双控制器）记拒绝。"""
    combos = []
    for localization in AXIS_LOCALIZATION:
        for controller in AXIS_CONTROLLER:
            ids = [localization if cid == AXIS_LOCALIZATION[0]
                   and cid in BASE else cid for cid in BASE]
            ids = [controller if cid == AXIS_CONTROLLER[0] else cid for cid in ids]
            try:
                result = comp.compose(store, ids)
                wires = io_match.wiring(store, ids)
                declared = losses(store, ids)
                digest = comp.lock(store, ids)['digest']
                combos.append({'ok': True, 'ids': sorted(ids), 'digest': digest,
                               'roles': result['roles'], 'wires': len(wires),
                               'loss_records': sum(len(d['losses']) for d in declared)})
            except (comp.ComposerError, io_match.AdapterError) as error:
                combos.append({'ok': False, 'ids': sorted(ids),
                               'reason': getattr(error, 'code', 'ERROR')})
    negative = list(BASE) + [AXIS_CONTROLLER[0]]  # 双控制器（同件重复）＝天然负例
    try:
        comp.compose(store, negative)
        negative_result = {'ok': True, 'unexpected': True}
    except comp.ComposerError as error:
        negative_result = {'ok': False, 'reason': error.code}
    return {'combos': combos, 'negative_dual_controller': negative_result}


def main(argv):
    if len(argv) != 2 or argv[0] != 'matrix':
        print('usage: declarations.py matrix MANIFEST_DIR', file=sys.stderr)
        return 9
    try:
        store = comp.load(argv[1])
        result = matrix(store)
    except (comp.ComposerError, io_match.AdapterError) as error:
        print(json.dumps({'ok': False, 'reason': getattr(error, 'code', 'E_REG_INVALID'),
                          'detail': str(error)}, ensure_ascii=False))
        return 5
    ok_count = sum(1 for c in result['combos'] if c['ok'])
    print(json.dumps({'ok': True, 'matrix': result, 'combo_count': len(result['combos']),
                      'ok_count': ok_count}, ensure_ascii=False, indent=1))
    return 0 if ok_count == len(result['combos']) else 5


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
