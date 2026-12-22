"""Validated Defect Lifecycle State Machine for TestFlow.

Lifecycle:
    New -> Open -> In Progress -> Resolved -> Retest -> Closed
                                      |          |        |
                                      v          v        v
                                   Reopened  Reopened  Reopened
    Reopened -> Open | In Progress
"""

from __future__ import annotations

from app.models.enums import DefectStatus

ALLOWED_DEFECT_TRANSITIONS: dict[DefectStatus, tuple[DefectStatus, ...]] = {
    DefectStatus.NEW: (DefectStatus.OPEN,),
    DefectStatus.OPEN: (DefectStatus.IN_PROGRESS,),
    DefectStatus.IN_PROGRESS: (DefectStatus.RESOLVED,),
    DefectStatus.RESOLVED: (DefectStatus.RETEST, DefectStatus.REOPENED),
    DefectStatus.RETEST: (DefectStatus.CLOSED, DefectStatus.REOPENED),
    DefectStatus.REOPENED: (DefectStatus.OPEN, DefectStatus.IN_PROGRESS),
    DefectStatus.CLOSED: (DefectStatus.REOPENED,),
}

DEFECT_STATUS_LABELS: dict[DefectStatus, str] = {
    DefectStatus.NEW: "New",
    DefectStatus.OPEN: "Open",
    DefectStatus.IN_PROGRESS: "In Progress",
    DefectStatus.RESOLVED: "Resolved",
    DefectStatus.RETEST: "Retest",
    DefectStatus.REOPENED: "Reopened",
    DefectStatus.CLOSED: "Closed",
}


class InvalidDefectTransitionError(ValueError):
    """Raised when an operation attempts an invalid defect lifecycle transition."""

    def __init__(self, current: DefectStatus, target: DefectStatus) -> None:
        allowed = [s.value for s in ALLOWED_DEFECT_TRANSITIONS.get(current, ())]
        self.current = current
        self.target = target
        self.allowed = allowed
        super().__init__(
            f"Cannot transition defect from '{current.value}' to '{target.value}'. "
            f"Allowed next states: {allowed or 'none'}."
        )


class DefectStateMachine:
    """Pure domain service validating defect status transitions."""

    @staticmethod
    def allowed_next(current: str | DefectStatus) -> list[DefectStatus]:
        state = current if isinstance(current, DefectStatus) else DefectStatus(current)
        return list(ALLOWED_DEFECT_TRANSITIONS.get(state, ()))

    @staticmethod
    def validate_transition(
        current: str | DefectStatus,
        target: str | DefectStatus,
    ) -> DefectStatus:
        curr_state = current if isinstance(current, DefectStatus) else DefectStatus(current)
        tgt_state = target if isinstance(target, DefectStatus) else DefectStatus(target)
        if tgt_state not in ALLOWED_DEFECT_TRANSITIONS.get(curr_state, ()):
            raise InvalidDefectTransitionError(curr_state, tgt_state)
        return tgt_state

    @staticmethod
    def serialize_map() -> dict[str, list[str]]:
        return {k.value: [v.value for v in vals] for k, vals in ALLOWED_DEFECT_TRANSITIONS.items()}

