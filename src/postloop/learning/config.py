"""Every number of the learning rules in one place (LERNLOGIK.md). Pure data."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

SCORE_WEIGHTS: Mapping[str, float] = MappingProxyType(
    {"saved": 0.3, "shares": 0.3, "profile_visits": 0.2, "comments": 0.1, "likes": 0.1}
)


@dataclass(frozen=True)
class LearningConfig:
    # Score (section 2). The planner's assumptions; the weights can be set per workspace.
    weights: Mapping[str, float] = field(default_factory=lambda: SCORE_WEIGHTS)
    smoothing_value: float = 0.5  # added to a metric, so that ln(0) cannot happen
    smoothing_reach: float = 1.0
    window: int = 30  # posts a post is compared with
    min_window: int = 10  # below this a post has no score
    min_component_values: int = 5  # window posts that must know a component
    min_spread: float = 0.05
    z_limit: float = 4.0
    min_weight_share: float = 0.5  # share of the total weight the known components must carry
