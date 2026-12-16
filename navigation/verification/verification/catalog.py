"""Static catalog of verification plans and their suites."""
from pathlib import Path
from typing import Dict, Tuple

from .models import Plan, Scenario, Suite

def _find_repo_root(start=None, cwd=None):
    """Locate the repo even when this package is installed outside its source tree.

    R4-07I 后主仓源码根是 navigation/，旧 ws/src 仅作历史兼容标记。
    """
    def marked(parent):
        return ((parent / 'note').is_dir()
                and ((parent / 'ws' / 'src').is_dir()
                     or (parent / 'navigation').is_dir()))

    start = Path(start or __file__).resolve()
    for parent in (start, *start.parents):
        if marked(parent):
            return parent
    here = Path(cwd or Path.cwd()).resolve()
    for parent in (here, *here.parents):
        if marked(parent):
            return parent
    return here


REPO_ROOT = _find_repo_root()

_PY = ('python3', '-m', 'unittest')
_NAV_PY = (
    'navigation/interfaces',
    'navigation/robots/capability',
    'navigation/algorithms/common/trajectory_validation',
)

SUITES: Tuple[Suite, ...] = (
    # mapping
    Suite('mapping.map_service', 'mapping',
          'navigation/maps/navigation_maps_service/tests',
          _PY + ('test_map_service',),
          ('navigation/interfaces',)),
    Suite('mapping.map_bundle', 'mapping',
          'navigation/maps/navigation_maps_service/tests',
          _PY + ('test_map_bundle',),
          ('navigation/interfaces',)),
    Suite('mapping.map_cache_delta', 'mapping',
          'navigation/maps/navigation_maps_service/tests',
          _PY + ('test_map_cache', 'test_map_delta', 'test_delta_map'),
          ('navigation/interfaces',)),
    Suite('mapping.elevation_router', 'mapping',
          'navigation/algorithms/perception/tests',
          _PY + ('test_elevation', 'test_map_router'),
          ('navigation/algorithms/common/geometry',
           'navigation/maps/navigation_maps_service/tests',
           'navigation/maps/navigation_maps_service',
           'navigation/interfaces')),
    Suite('mapping.multi_map', 'mapping',
          'navigation/maps/navigation_maps_service/tests',
          _PY + ('test_multi_map_node',),
          ('navigation/interfaces',)),
    Suite('mapping.semantic', 'mapping',
          'navigation/algorithms/perception/semantic/tests',
          _PY + ('test_semantic_map', 'test_semantic_obstacle_bridge',
                 'test_semantic_support_bridge'),
          ('navigation/interfaces',)),
    Suite('mapping.open_data', 'mapping',
          'navigation/maps/navigation_maps_service/tests',
          _PY + ('test_open_data_import',),
          ('navigation/interfaces',)),
    Suite('mapping.occupancy', 'mapping',
          'navigation/maps/navigation_maps_service/tests',
          _PY + ('test_occupancy_adapter',),
          ('navigation/interfaces',)),
    Suite('mapping.support_map', 'mapping',
          'navigation/algorithms/common/geometry/tests',
          _PY + ('test_support_map',),
          ('navigation/algorithms/common/geometry', 'navigation/interfaces')),
    # localization
    Suite('localization.tf_negctl', 'localization',
          'scripts/verify',
          _PY + ('test_tf_chain_audit', 'test_tf_extrinsic_gate'),
          ()),
    Suite('localization.pose_contract', 'localization',
          'navigation/algorithms/localization/tests',
          _PY + ('test_pose_contract',),
          ('navigation/algorithms/localization',)),
    Suite('localization.node_contract', 'localization',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_localization_contract',),
          ('navigation/algorithms/localization',
           'navigation/platform/nav_platform/src', 'navigation/interfaces',
           'navigation/algorithms/common/trajectory_validation',
           'navigation/algorithms/common/geometry'), environment='container',
          not_run_reason='needs rospy; container run 29/29 on 2026-11-30'),
    # localization · R2-03 外参单源与状态面（纯 Python，宿主亦可跑）
    Suite('localization.extrinsics', 'localization',
          'navigation/algorithms/localization/tests',
          _PY + ('test_extrinsics',),
          ('navigation/algorithms/localization',)),
    Suite('localization.status_contract', 'localization',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_localization_status',),
          ('navigation/platform/nav_platform/src',)),
    Suite('localization.adapters', 'localization',
          'navigation/platform/nav_platform/adapters/tests',
          _PY + ('test_localization_state', 'test_consensus_gate',
                 'test_candidate_consensus', 'test_io_match',
                 'test_declarations', 'test_follower'),
          ('navigation/platform/nav_platform/src', 'navigation/interfaces')),
    Suite('localization.recovery', 'localization',
          'navigation/platform/nav_platform/adapters/tests',
          _PY + ('test_recovery_supervisor', 'test_closed_loop'),
          ()),
    # global planning
    Suite('global.route_contract', 'global_planning',
          'navigation/algorithms/planning/global/spatial/support/tests',
          _PY + ('test_route_contract',),
          ('navigation/interfaces',)),
    Suite('global.capability_firewall', 'global_planning',
          'navigation/algorithms/planning/global/spatial/support/tests',
          _PY + ('test_capability_online_firewall',),
          ('navigation/interfaces',)),
    Suite('global.support_planner', 'global_planning',
          'navigation/algorithms/planning/global/spatial/support/tests',
          _PY + ('test_support_planner', 'test_support_planner_grid',
                 'test_obstacles', 'test_mesh_support'),
          ('navigation/platform/nav_platform/src',
           'navigation/algorithms/common/trajectory_validation',
           'navigation/algorithms/common/geometry', 'navigation/interfaces')),
    Suite('global.offline_capability', 'global_planning',
          'navigation/algorithms/planning/global/spatial/support/tests',
          _PY + ('test_offline_capability_cost',),
          ('navigation/interfaces',)),
    Suite('global.far', 'global_planning',
          'navigation/algorithms/planning/global/spatial/far/tests',
          _PY + ('test_far_node', 'test_far_task_identity',
                 'test_native_references', 'test_far_packaging'),
          ('navigation/interfaces',
           'navigation/algorithms/planning/global/spatial/support',
           'navigation/algorithms/planning/local/spatial/local_native')),
    Suite('global.pct', 'global_planning',
          'navigation/algorithms/planning/global/spatial/pct/tests',
          _PY + ('test_pct_planner', 'test_pct_packaging'),
          ('navigation/interfaces',
           'navigation/algorithms/common/geometry',
           'navigation/algorithms/planning/global/spatial/support')),
    Suite('global.scene_map', 'global_planning',
          'navigation/algorithms/planning/global/spatial/support/tests',
          _PY + ('test_scene_map',),
          ('navigation/interfaces',
           'navigation/algorithms/planning/global/spatial/support')),
    # local planning
    Suite('local.native', 'local_planning',
          'navigation/algorithms/planning/local/spatial/local_native/tests',
          _PY + ('test_local_native', 'test_local_native_tolerance',
                 'test_support_assoc', 'test_support_assoc_outlet'),
          ('navigation/interfaces',
           'navigation/algorithms/common/trajectory_validation')),
    Suite('local.contracts', 'local_planning',
          'navigation/algorithms/planning/local/spatial/local_native/tests',
          _PY + ('test_task_identity_contract', 'test_path_goal_atomic',
                 'test_path_goal_cancel', 'test_path_goal_first_unreached',
                 'test_path_goal_task_revision', 'test_cancel_policy'),
          ('navigation/interfaces',)),
    Suite('local.execution_known_red', 'local_planning',
          'navigation/algorithms/planning/local/spatial/local_native/tests',
          _PY + ('test_execution',),
          ('navigation/interfaces',),
          expected_rc=1, known_red=True,
          description='original 27 tests: 6 FAIL/3 ERROR; R0 baseline '
                      'b04bb072 (execution.log)'),
    Suite('local.dynamic', 'local_planning',
          'navigation/algorithms/planning/local/spatial/local_native/tests',
          _PY + ('test_a5_dynamic_local', 'test_dynamic_margin',
                 'test_contact_egress', 'test_gait_switch',
                 'test_localization_loss_task_drop'),
          ('navigation/interfaces',
           'navigation/algorithms/tracking/tracking/tests')),
    Suite('local.pose_mux', 'local_planning',
          'navigation/algorithms/planning/local/spatial/local_native/tests',
          _PY + ('test_pose_mux', 'test_pose_command_adapter',
                 'test_cmd3d_arbiter', 'test_ros_node_policy',
                 'test_planner_worker', 'test_path_goal_tick_advance'),
          ('navigation/interfaces',
           'navigation/algorithms/planning/local/spatial/local_native',
           'navigation/algorithms/tracking/tracking/tests',
           'navigation/algorithms/common/local_motion/tests'),
          expected_rc=1, known_red=True,
          description='82 tests OK (rc=0); known_red retained from the registered '
                      '234-test R0 baseline 7th failure (test_mid_step_catchup, '
                      'E_LOCAL_SUPPORT != track); failure not reproduced in this '
                      'suite run at b04bb072'),
    Suite('local.trajectory_validation', 'local_planning',
          'navigation/algorithms/common/trajectory_validation/tests',
          _PY + ('test_kinematics',),
          _NAV_PY),
    # navigation
    Suite('navigation.contract', 'navigation',
          'navigation/platform/nav_bt/test',
          _PY + ('test_navigation_contract',),
          ()),
    Suite('navigation.bt_policy', 'navigation',
          'navigation/platform/nav_bt/scripts',
          _PY + ('test_goal_gate_policy',),
          ()),
    Suite('navigation.app', 'navigation',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_navigation_app',),
          (('navigation/platform/nav_platform/src', 'navigation/interfaces', 'navigation/maps/nav_maps', 'navigation/algorithms/common/trajectory_validation', 'navigation/algorithms/common/geometry', 'navigation/robots/gait'))),
    Suite('navigation.bt_assembly', 'navigation',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_bt_graph_assembly', 'test_graph_3d_assembly',
                 'test_graph_wiring'),
          (('navigation/platform/nav_platform/src', 'navigation/interfaces', 'navigation/maps/nav_maps', 'navigation/algorithms/common/trajectory_validation', 'navigation/algorithms/common/geometry', 'navigation/robots/gait'))),
    Suite('navigation.bt_swap', 'navigation',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_bt_swap_contract',),
          (('navigation/platform/nav_platform/src', 'navigation/interfaces', 'navigation/maps/nav_maps', 'navigation/algorithms/common/trajectory_validation', 'navigation/algorithms/common/geometry', 'navigation/robots/gait'))),
    # safety
    Suite('safety.velocity_limit', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_velocity_limit',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.pose_safety', 'safety',
          'navigation/algorithms/common/pose_safety',
          _PY + ('test_pose_safety',),
          ('navigation/algorithms/common/pose_safety',)),
    Suite('safety.framework', 'safety',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_safety',),
          ('navigation/platform/nav_platform/src', 'navigation/interfaces', 'navigation/algorithms/common/trajectory_validation', 'navigation/algorithms/common/geometry')),
    Suite('safety.gates', 'safety',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_evt_gates', 'test_gait_guard_wiring'),
          ('navigation/robots/gait', 'navigation/platform/nav_platform/src', 'navigation/interfaces')),
    Suite('safety.gait_pure', 'safety',
          'navigation/robots/gait/tests',
          _PY + ('test_gait_gates', 'test_gait_decision'),
          ('navigation/robots/gait',)),
    Suite('safety.ultrasonic', 'safety',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_ultrasonic_guard',),
          ()),
    # safety · R2-02 安全核心（纯 Python，宿主 3.13 与容器 3.8 均可跑）
    Suite('safety.contracts', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_contracts',),
          ('navigation/platform/navigation_safety', 'navigation/interfaces')),
    Suite('safety.authorization', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_authorization',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.arbiter', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_arbiter',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.limits', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_limits',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.watchdog', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_watchdog',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.stop', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_stop',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.guards', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_guards',),
          ('navigation/platform/navigation_safety',)),
    Suite('safety.bypass', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_bypass_audit',),
          ('navigation/platform/navigation_safety',)),
    # safety · R2-03 定位异常独立撤权（纯策略，不依赖 ROS）
    Suite('safety.localization_revoke', 'safety',
          'navigation/platform/navigation_safety/tests',
          _PY + ('test_localization_revoke',),
          ('navigation/platform/navigation_safety', 'navigation/interfaces')),
    # integration
    Suite('integration.interfaces', 'integration',
          'navigation/interfaces/tests',
          ('python3', '-m', 'unittest', 'discover', '-s', '.', '-p',
           'test_*.py'),
          ('navigation/interfaces',)),
    Suite('integration.capability', 'integration',
          'navigation/robots/capability/tests',
          _PY + ('test_capability',),
          _NAV_PY),
    Suite('integration.trajectory_validation', 'integration',
          'navigation/algorithms/common/trajectory_validation/tests',
          _PY + ('test_kinematics',),
          _NAV_PY),
    Suite('integration.contracts', 'integration',
          'navigation/platform/nav_platform/contracts',
          _PY + ('test_contracts', 'test_robot_v2', 'test_manifest_v3'),
          ('navigation/interfaces',)),
    Suite('integration.build_entrypoints', 'integration',
          'docker',
          _PY + ('test_build_entrypoints',),
          ()),
    Suite('integration.target_workspace', 'integration',
          'scripts/build',
          _PY + ('test_target_workspace',),
          ()),
    Suite('integration.framework', 'integration',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_framework',),
          (('navigation/platform/nav_platform/src', 'navigation/interfaces', 'navigation/maps/nav_maps', 'navigation/algorithms/common/trajectory_validation', 'navigation/algorithms/common/geometry', 'navigation/robots/gait'))),
    Suite('integration.gate_chain', 'integration',
          'scripts/verify',
          ('bash', 'run_gate_chain.sh'),
          (),
          environment='container',
          not_run_reason='needs the ROS sim container (roscore 11312/devel)'),
    # subplans
    Suite('perception.object_tracker', 'perception',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_object_tracker', 'test_dynamic_obstacles',
                 'test_dynamic_obstacles_heartbeat'),
          ()),
    Suite('terrain.observer', 'terrain',
          'navigation/platform/nav_platform/framework/tests',
          _PY + ('test_terrain_observer', 'test_stair_ahead'),
          ()),
    Suite('tracking.monitor', 'tracking',
          'navigation/platform/nav_platform/adapters/tests',
          _PY + ('test_tracking_monitor',),
          ()),
    Suite('traversability.public', 'traversability',
          'navigation/algorithms/common/traversability/tests',
          _PY + ('test_assessment',),
          ('navigation/algorithms/common/traversability',)),
    Suite('map_views.views', 'map_views',
          '.', (),
          (), environment='none',
          not_run_reason='map views suite is R3-03 scope'),
)

SUITE_BY_ID: Dict[str, Suite] = {s.suite_id: s for s in SUITES}

PLANS: Tuple[Plan, ...] = (
    Plan('mapping', 'Mapping', (
        'mapping.map_service', 'mapping.map_bundle', 'mapping.map_cache_delta',
        'mapping.elevation_router', 'mapping.multi_map', 'mapping.semantic',
        'mapping.open_data', 'mapping.occupancy', 'mapping.support_map')),
    Plan('localization', 'Localization', (
        'localization.tf_negctl', 'localization.pose_contract',
        'localization.node_contract', 'localization.extrinsics',
        'localization.status_contract', 'localization.adapters',
        'localization.recovery')),
    Plan('global_planning', 'Global Planning', (
        'global.route_contract', 'global.capability_firewall',
        'global.support_planner', 'global.offline_capability', 'global.far',
        'global.pct', 'global.scene_map')),
    Plan('local_planning', 'Local Planning', (
        'local.native', 'local.contracts', 'local.execution_known_red',
        'local.dynamic', 'local.pose_mux', 'local.trajectory_validation')),
    Plan('navigation', 'Navigation', (
        'navigation.contract', 'navigation.bt_policy', 'navigation.app',
        'navigation.bt_assembly', 'navigation.bt_swap')),
    Plan('safety', 'Safety', (
        'safety.velocity_limit', 'safety.pose_safety', 'safety.framework',
        'safety.gates', 'safety.gait_pure', 'safety.ultrasonic',
        'safety.contracts', 'safety.authorization', 'safety.arbiter',
        'safety.limits', 'safety.watchdog', 'safety.stop', 'safety.guards',
        'safety.bypass', 'safety.localization_revoke')),
    Plan('integration', 'Integration', (
        'integration.interfaces', 'integration.capability',
        'integration.trajectory_validation', 'integration.contracts',
        'integration.build_entrypoints', 'integration.target_workspace',
        'integration.framework', 'integration.gate_chain')),
    Plan('perception', 'Perception', (
        'perception.object_tracker',), subplan=True),
    Plan('terrain', 'Terrain', ('terrain.observer',), subplan=True),
    Plan('tracking', 'Tracking', ('tracking.monitor',), subplan=True),
    Plan('traversability', 'Traversability', (
        'traversability.public',), subplan=True),
    Plan('map_views', 'Map Views', ('map_views.views',), subplan=True),
)

PLAN_BY_ID: Dict[str, Plan] = {p.plan_id: p for p in PLANS}

SCENARIOS: Tuple[Scenario, ...] = (
    Scenario('host_quick', 'Host quick (E0, no known red)', 'host', 'quick'),
    Scenario('host_full', 'Host full (E0, known red included)', 'host', 'full'),
    Scenario('explicit', 'Explicit suite selection', 'host', 'explicit'),
    Scenario('container_quick', 'Target container quick (Python 3.8/ROS)', 'container', 'quick'),
    Scenario('container_full', 'Target container full (Python 3.8/ROS)', 'container', 'full'),
    Scenario('install_quick', 'Installed tree quick (business code from install)', 'install', 'quick'),
    Scenario('install_full', 'Installed tree full (business code from install)', 'install', 'full'),
    Scenario('install_explicit', 'Installed tree explicit suite selection', 'install', 'explicit'),
)

SCENARIO_BY_ID: Dict[str, Scenario] = {s.scenario_id: s for s in SCENARIOS}


def get_plan(plan_id: str) -> Plan:
    try:
        return PLAN_BY_ID[plan_id]
    except KeyError:
        raise KeyError('unknown plan: %s' % plan_id)


def main_plans() -> Tuple[Plan, ...]:
    return tuple(p for p in PLANS if not p.subplan)


def select_suites(plan_id: str, quick: bool = False,
                  only: Tuple[str, ...] = ()) -> Tuple[Suite, ...]:
    plan = get_plan(plan_id)
    if only:
        out = []
        for sid in only:
            suite = SUITE_BY_ID.get(sid)
            if suite is None:
                raise KeyError('unknown suite: %s' % sid)
            if suite.plan != plan_id:
                raise KeyError('suite %s is not in plan %s' % (sid, plan_id))
            out.append(suite)
        return tuple(out)
    suites = tuple(SUITE_BY_ID[sid] for sid in plan.suite_ids)
    if quick:
        container = __import__('os').environ.get('V8_VERIFY_CONTAINER') == '1'
        suites = tuple(
            s for s in suites
            if not s.known_red
            and ((s.environment == 'host' and not s.not_run_reason)
                 or (container and s.environment == 'container')))
    return suites
