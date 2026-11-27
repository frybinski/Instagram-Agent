"""Score of a post from its raw metrics (LERNLOGIK.md section 2).

Pure: no database, no network, no clock. The function always rates all posts of a workspace
anew. Two readings the rule leaves open, decided here:

- The window is made of the posts of the cohort by time, whether or not they have metrics.
  Posts without a value simply do not count for the median of that component.
- Posts published at the same instant are ordered by their id, so the result is repeatable.
"""

import math
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from datetime import datetime
from statistics import fmean, median

from postloop.learning.config import LearningConfig

COMPONENTS = ("saved", "shares", "profile_visits", "comments", "likes")
COHORTS = ("day7", "lifetime")


@dataclass(frozen=True)
class PostMetrics:
    post_id: Hashable
    published_at: datetime  # UTC
    cohort: str  # "day7": measured on day 7 · "lifetime": imported with totals
    reach: int | None = None
    saved: int | None = None
    shares: int | None = None
    profile_visits: int | None = None
    comments: int | None = None
    likes: int | None = None


@dataclass(frozen=True)
class ScoreResult:
    post_id: Hashable
    score: float | None
    reason: str | None  # why there is no score: no_reach, small_window, few_components
    window_size: int
    window_start: datetime | None
    window_end: datetime | None


def _log_rates(post: PostMetrics, config: LearningConfig) -> dict[str, float] | None:
    """ln((x + 0.5) / (reach + 1)) per known component; None when the post has no reach."""
    if post.reach is None or post.reach <= 0:
        return None
    rates = {}
    for k in COMPONENTS:
        x = getattr(post, k)
        if x is not None and x >= 0:  # a negative count is a broken value, treated as missing
            rates[k] = math.log(
                (x + config.smoothing_value) / (post.reach + config.smoothing_reach)
            )
    return rates


def _day7_window(i: int, n: int, config: LearningConfig) -> list[int]:
    """The posts right before; in a cold start filled up with the next later ones."""
    before = list(range(max(0, i - config.window), i))
    missing = max(0, config.min_window - len(before))
    return before + list(range(i + 1, min(n, i + 1 + missing)))


def _lifetime_window(i: int, group: Sequence[PostMetrics], config: LearningConfig) -> list[int]:
    """The nearest posts in time, earlier or later; at equal distance the earlier one first."""
    at = group[i].published_at
    left, right = i - 1, i + 1
    picked: list[int] = []
    while len(picked) < config.window and (left >= 0 or right < len(group)):
        take_left = left >= 0 and (
            right >= len(group) or at - group[left].published_at <= group[right].published_at - at
        )
        if take_left:
            picked.append(left)
            left -= 1
        else:
            picked.append(right)
            right += 1
    return sorted(picked)


def _score(
    own: dict[str, float], window: list[dict[str, float] | None], config: LearningConfig
) -> float | None:
    total = sum(config.weights.get(k, 0.0) for k in COMPONENTS)
    if total <= 0:
        raise ValueError("score weights must add up to more than zero")
    weighted, known = 0.0, 0.0
    for k in COMPONENTS:
        values = [rates[k] for rates in window if rates is not None and k in rates]
        if k not in own or len(values) < config.min_component_values:
            continue
        mid = median(values)
        spread = fmean(abs(v - mid) for v in values)
        z = (own[k] - mid) / max(spread, config.min_spread)
        z = max(-config.z_limit, min(config.z_limit, z))
        weighted += config.weights.get(k, 0.0) * z
        known += config.weights.get(k, 0.0)
    if known <= 0 or known < config.min_weight_share * total - 1e-9:
        return None
    # the mean of limited values stays inside the limit; the clamp removes rounding beyond it
    return max(-config.z_limit, min(config.z_limit, weighted / known))


def score_posts(
    posts: Sequence[PostMetrics], config: LearningConfig | None = None
) -> list[ScoreResult]:
    """One result per post, in the order given. The two cohorts are normalised separately."""
    config = config or LearningConfig()
    results: dict[Hashable, ScoreResult] = {}
    for post in posts:
        if post.cohort not in COHORTS:
            raise ValueError(f"unknown cohort {post.cohort!r} for post {post.post_id!r}")
    for cohort in COHORTS:
        group = sorted(
            (p for p in posts if p.cohort == cohort),
            key=lambda p: (p.published_at, str(p.post_id)),
        )
        rates = [_log_rates(p, config) for p in group]
        for i, post in enumerate(group):
            if cohort == "day7":
                window = _day7_window(i, len(group), config)
            else:
                window = _lifetime_window(i, group, config)
            own = rates[i]
            score, reason = None, None
            if own is None:
                reason = "no_reach"
            elif len(window) < config.min_window:
                reason = "small_window"
            else:
                score = _score(own, [rates[j] for j in window], config)
                reason = None if score is not None else "few_components"
            results[post.post_id] = ScoreResult(
                post_id=post.post_id,
                score=score,
                reason=reason,
                window_size=len(window),
                window_start=group[window[0]].published_at if window else None,
                window_end=group[window[-1]].published_at if window else None,
            )
    return [results[p.post_id] for p in posts]
