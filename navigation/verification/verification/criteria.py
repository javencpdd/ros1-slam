"""Criteria for a suite: original rc, red flag and evidence domain."""
from .models import Criteria, Suite


def criteria_for(suite: Suite) -> Criteria:
    domain = 'E1' if suite.environment == 'container' else 'E0'
    return Criteria(
        criteria_id='criteria:%s' % suite.suite_id,
        expected_rc=suite.expected_rc,
        known_red=suite.known_red,
        evidence_domain=domain,
        description=suite.description)
