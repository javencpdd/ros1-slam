"""Compare expected suites with actual run records and produce a verdict."""
from typing import Dict, Iterable, List, Sequence

from .models import RunRecord, RunSpec

PASS = 'PASS'
FAIL = 'FAIL'
INVALID = 'INVALID'
NOT_RUN = 'NOT_RUN'

EXIT_CODES = {PASS: 0, FAIL: 1, INVALID: 9}


def evaluate(expected_ids: Sequence[str],
             records: Iterable[RunRecord]) -> Dict[str, object]:
    records = list(records)
    actual_ids: List[str] = [r.suite_id for r in records]
    expected = list(expected_ids)
    seen: Dict[str, int] = {}
    for sid in actual_ids:
        seen[sid] = seen.get(sid, 0) + 1
    duplicates = sorted(sid for sid, n in seen.items() if n > 1)
    missing = sorted(set(expected) - set(actual_ids))
    extra = sorted(set(actual_ids) - set(expected))
    statuses = [r.status for r in records]
    failures = [r.suite_id for r in records if r.status == FAIL]
    not_run = [r.suite_id for r in records if r.status == NOT_RUN]
    invalid = [r.suite_id for r in records if r.status == INVALID]
    known_red = [r.suite_id for r in records if r.known_red]

    reasons: List[str] = []
    if not expected:
        verdict = INVALID
        reasons.append('empty selection')
    elif duplicates:
        verdict = FAIL
        reasons.append('duplicate records: %s' % ', '.join(duplicates))
    elif missing or extra:
        verdict = FAIL
        if missing:
            reasons.append('missing records: %s' % ', '.join(missing))
        if extra:
            reasons.append('unexpected records: %s' % ', '.join(extra))
    elif failures:
        verdict = FAIL
        reasons.append('failed suites: %s' % ', '.join(failures))
        if known_red:
            reasons.append('known red: %s' % ', '.join(known_red))
    elif invalid:
        verdict = INVALID
        reasons.append('invalid suites: %s' % ', '.join(invalid))
    elif not_run:
        verdict = INVALID
        reasons.append('not run: %s' % ', '.join(not_run))
    else:
        verdict = PASS

    return {
        'verdict': verdict,
        'exit_code': EXIT_CODES[verdict],
        'expected': expected,
        'actual': actual_ids,
        'missing': missing,
        'extra': extra,
        'duplicates': duplicates,
        'failures': failures,
        'known_red': known_red,
        'not_run': not_run,
        'invalid': invalid,
        'counts': {
            'expected': len(expected), 'actual': len(actual_ids),
            'PASS': statuses.count(PASS), 'FAIL': statuses.count(FAIL),
            'INVALID': statuses.count(INVALID),
            'NOT_RUN': statuses.count(NOT_RUN),
        },
        'reasons': reasons,
    }


def evaluate_spec(spec: RunSpec,
                  records: Iterable[RunRecord]) -> Dict[str, object]:
    verdict = evaluate(spec.suite_ids, records)
    verdict['spec_id'] = spec.spec_id
    verdict['scenario_id'] = spec.scenario_id
    return verdict
