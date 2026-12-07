"""Verification data models (pure Python, no ROS)."""
from dataclasses import dataclass, field
from typing import Optional, Tuple


@dataclass(frozen=True)
class Suite:
    suite_id: str
    plan: str
    cwd: str
    command: Tuple[str, ...]
    pythonpath: Tuple[str, ...] = ()
    environment: str = 'host'          # host | container
    expected_rc: int = 0
    known_red: bool = False
    not_run_reason: Optional[str] = None
    description: str = ''


@dataclass(frozen=True)
class Plan:
    plan_id: str
    title: str
    suite_ids: Tuple[str, ...]
    subplan: bool = False
    description: str = ''


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    title: str
    environment: str
    selection: str                   # quick | full | explicit


@dataclass(frozen=True)
class Criteria:
    criteria_id: str
    expected_rc: int
    known_red: bool
    evidence_domain: str             # E0 | E1 | E2 | E3
    description: str = ''


@dataclass(frozen=True)
class RunSpec:
    spec_id: str
    plan_id: str
    scenario_id: str
    suite_ids: Tuple[str, ...]
    criteria_ids: Tuple[str, ...]
    timeout_s: float
    install_prefix: str = ''


@dataclass
class RunRecord:
    suite_id: str
    command: Tuple[str, ...]
    cwd: str
    rc: Optional[int]
    expected_rc: int
    status: str                        # PASS | FAIL | INVALID | NOT_RUN
    duration_s: float = 0.0
    stdout_tail: str = ''
    stderr_tail: str = ''
    known_red: bool = False
    reason: str = ''
