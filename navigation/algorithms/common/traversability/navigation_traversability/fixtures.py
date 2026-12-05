"""Synthetic contract fixtures; no physical capability claim."""


def tested_profile(robot_id='trav_fixture_robot'):
    def cap(value, unit):
        return {'value': value, 'unit': unit, 'source': 'synthetic traversability fixture',
                'level': 'tested', 'composition_use': 'allowed',
                'report': 'evidence://trav_fixture/%s' % unit}

    return {
        'schema_version': 2,
        'robot_id': robot_id,
        'model': 'contract-test-only',
        'capability': {
            'max_slope_deg': cap(20.0, 'deg'),
            'max_step_height_m': cap(0.1, 'm'),
            'max_roughness_m': cap(0.03, 'm'),
            'max_speed_mps': cap(0.8, 'm/s'),
            'min_clearance_m': cap(0.3, 'm'),
        },
        'brake': {
            'max_decel_mps2': {'max_decel_mps2': 1.2, 'source': 'synthetic traversability fixture',
                               'level': 'tested', 'composition_use': 'allowed',
                               'report': 'evidence://trav_fixture/brake'},
            'latency_s': {'latency_s': 0.08, 'source': 'synthetic traversability fixture',
                          'level': 'tested', 'composition_use': 'allowed',
                          'report': 'evidence://trav_fixture/latency'},
        },
        'evidence': {'sample_size': 0, 'test_environment': 'synthetic fixture',
                     'report': 'evidence://trav_fixture',
                     'applicable_boundary': 'contract tests only; not a physical capability claim'},
    }
