"""Separate task contracts for later target implementations.

These definitions prevent shot outcomes, action-value labels, pass outcomes, and
transition-value labels from being combined into one ambiguous target.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class TargetTask:
    name: Literal["xg", "xt", "vaep", "pass_completion"]
    prediction_unit: str
    outcome: str
    implementation_status: Literal["interface_only"] = "interface_only"


XG_TASK = TargetTask("xg", "shot", "goal outcome", "interface_only")
XT_TASK = TargetTask("xt", "action state", "change in scoring probability", "interface_only")
VAEP_TASK = TargetTask(
    "vaep", "action", "change in scoring and conceding probability", "interface_only"
)
PASS_COMPLETION_TASK = TargetTask(
    "pass_completion", "pass", "pass completion outcome", "interface_only"
)
