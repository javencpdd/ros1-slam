"""Scenario-to-algorithm adapter matrix (execution capability, not UI options)."""
from __future__ import annotations

import algorithm_catalog

ROLE_ORDER = algorithm_catalog.ROLE_ORDER

SUPPORTED = {
    'two_floor': {
        'mapping': ('prebuilt_map',),
        'localization': ('carrier',),
        'global': ('support', 'pct'),
        'local': ('local_native', 'scan_planner'),
    },
    'far_scan': {
        'mapping': ('super_lio', 'faster_lio'),
        'localization': ('mcl_3dl',),
        'global': ('far_scan',),
        'local': ('scan_planner',),
    },
    'scan_nav': {
        'mapping': ('super_lio', 'faster_lio'),
        'localization': ('lio',),
        'global': ('scan_internal',),
        'local': ('scan_planner',),
    },
    'p4_hdl': {
        'mapping': ('prebuilt_map',),
        'localization': ('hdl',),
        'global': ('support', 'far'),
        'local': ('local_native',),
    },
    'p4_hdl_suite': {
        'mapping': ('prebuilt_map',),
        'localization': ('hdl',),
        'global': ('hdl_arrival005',),
        'local': ('local_native',),
    },
}


class AdapterError(ValueError):
    pass


def supported(scenario_id, role):
    return SUPPORTED.get(scenario_id, {}).get(role, ())


def check(scenario_id, roles):
    """Fail closed with an explicit reason for combinations without a wired adapter."""
    if scenario_id not in SUPPORTED:
        raise AdapterError('scenario %s has no execution adapter' % scenario_id)
    for role in ROLE_ORDER:
        chosen = roles.get(role)
        allowed = supported(scenario_id, role)
        if chosen not in allowed:
            raise AdapterError(
                'scenario %s has no %s adapter for %s (supported: %s)' % (
                    scenario_id, role, chosen, ', '.join(allowed) or 'none'))
    return True


def supports_execution(scenario_id):
    return scenario_id in SUPPORTED
