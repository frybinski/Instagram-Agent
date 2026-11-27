"""Score of a post (LERNLOGIK.md section 2), with every special case the rule names."""

import math
from datetime import UTC, datetime, timedelta

import pytest

from postloop.learning.config import LearningConfig
from postloop.learning.scoring import PostMetrics, ScoreResult, score_posts

T0 = datetime(2026, 1, 1, 12, tzinfo=UTC)


def day(n: int) -> datetime:
    return T0 + timedelta(days=n)


def post(n: int, cohort: str = "day7", **metrics: int | None) -> PostMetrics:
    values: dict[str, int | None] = {
        "reach": 999,
        "saved": 20,
        "shares": 10,
        "profile_visits": 30,
        "comments": 5,
        "likes": 100,
    }
    values.update(metrics)
    return PostMetrics(post_id=f"{cohort}-{n}", published_at=day(n), cohort=cohort, **values)


def varied(n: int, cohort: str = "day7", **metrics: int | None) -> PostMetrics:
    """Posts that differ from each other, so that no spread is zero."""
    values: dict[str, int | None] = {
        "reach": 800 + 37 * (n % 7),
        "saved": 10 + 3 * (n % 5),
        "shares": 4 + 2 * (n % 4),
        "profile_visits": 20 + 5 * (n % 6),
        "comments": 2 + n % 3,
        "likes": 80 + 11 * (n % 8),
    }
    values.update(metrics)
    return PostMetrics(post_id=f"{cohort}-{n}", published_at=day(n), cohort=cohort, **values)


def by_id(results: list[ScoreResult]) -> dict[object, ScoreResult]:
    return {r.post_id: r for r in results}


def test_worked_example_with_twelve_posts() -> None:
    # Calculated step by step outside the module. For the last post (window: the eleven before):
    #   component        l = ln((x+0.5)/(reach+1))   median     spread    z
    #   saved            -3.71882                    -3.89046   0.29293   0.58594
    #   shares           -4.43177                    -4.60622   0.32527   0.53634
    #   profile_visits   -3.23180                    -3.25810   0.16083   0.16348
    #   comments         -5.08570                    -5.40468   0.26722   1.19370
    #   likes            -1.94353                    -2.05877   0.13300   0.86644
    #   score = 0.3*0.58594 + 0.3*0.53634 + 0.2*0.16348 + 0.1*1.19370 + 0.1*0.86644 = 0.5754
    reach = [800, 950, 1200, 700, 1500, 1100, 900, 1300, 1000, 850, 1400, 1050]
    saved = [12, 20, 30, 8, 45, 22, 15, 40, 18, 10, 50, 25]
    shares = [5, 9, 14, 3, 20, 11, 6, 16, 8, 4, 25, 12]
    visits = [30, 28, 50, 20, 70, 45, 33, 60, 38, 25, 80, 41]
    comments = [3, 6, 4, 2, 9, 5, 3, 8, 4, 2, 12, 6]
    likes = [90, 120, 160, 70, 220, 140, 100, 190, 130, 85, 260, 150]
    posts = [
        PostMetrics(
            n, day(n), "day7", reach[n], saved[n], shares[n], visits[n], comments[n], likes[n]
        )
        for n in range(12)
    ]
    expected = [
        -0.8520,
        -0.0685,
        0.5688,
        -2.0767,
        1.3410,
        0.2567,
        -0.7774,
        1.2964,
        -0.3153,
        -2.0281,
        2.6388,
        0.5754,
    ]

    results = score_posts(posts)

    assert [r.post_id for r in results] == list(range(12))
    for result, want in zip(results, expected, strict=True):
        assert result.score == pytest.approx(want, abs=0.00005), result.post_id


def test_ten_posts_are_too_few_and_eleven_are_enough() -> None:
    ten = score_posts([post(n) for n in range(10)])
    assert all(r.score is None and r.reason == "small_window" for r in ten)
    assert all(r.window_size == 9 for r in ten)

    eleven = score_posts([post(n) for n in range(11)])
    assert [r.score for r in eleven] == [0.0] * 11  # identical posts sit exactly on the median
    assert all(r.reason is None for r in eleven)


def test_post_without_reach_has_no_score() -> None:
    posts = [varied(n) for n in range(13)]
    posts[3] = varied(3, reach=None)
    posts[7] = varied(7, reach=0)

    results = by_id(score_posts(posts))

    for n in (3, 7):
        assert results[f"day7-{n}"].score is None
        assert results[f"day7-{n}"].reason == "no_reach"
    assert results["day7-12"].score is not None


def test_empty_component_is_left_out_and_the_rest_reweighted() -> None:
    posts = [varied(n) for n in range(12)]
    without_shares = [*posts[:11], varied(11, shares=None)]
    no_share_weight = LearningConfig(
        weights={"saved": 0.3, "profile_visits": 0.2, "comments": 0.1, "likes": 0.1}
    )

    got = score_posts(without_shares)[11]
    want = score_posts(posts, no_share_weight)[11]

    assert got.score is not None
    assert got.score == pytest.approx(want.score)
    assert got.score != pytest.approx(score_posts(posts)[11].score)


def test_less_than_half_of_the_weight_gives_no_score() -> None:
    posts = [varied(n) for n in range(11)]

    exactly_half = score_posts([*posts, varied(11, saved=None, profile_visits=None)])[11]
    below_half = score_posts([*posts, varied(11, saved=None, shares=None)])[11]

    assert exactly_half.score is not None  # shares, comments and likes carry 0.5 of 1.0
    assert below_half.score is None
    assert below_half.reason == "few_components"


def test_component_known_for_fewer_than_five_window_posts_is_missing() -> None:
    # Only four of the eleven posts before the last one have a number of shares.
    posts = [varied(n, shares=None if n < 7 else 4 + n) for n in range(12)]
    no_share_weight = LearningConfig(
        weights={"saved": 0.3, "profile_visits": 0.2, "comments": 0.1, "likes": 0.1}
    )

    got = score_posts(posts)[11]

    assert got.score == pytest.approx(score_posts(posts, no_share_weight)[11].score)


def test_cold_start_fills_the_window_with_later_posts() -> None:
    results = score_posts([varied(n) for n in range(12)])

    first, sixth, last = results[0], results[5], results[11]
    assert (first.window_size, first.window_start, first.window_end) == (10, day(1), day(10))
    assert (sixth.window_size, sixth.window_start, sixth.window_end) == (10, day(0), day(10))
    assert (last.window_size, last.window_start, last.window_end) == (11, day(0), day(10))


def test_day7_window_is_the_thirty_posts_before() -> None:
    last = score_posts([varied(n) for n in range(40)])[39]

    assert (last.window_size, last.window_start, last.window_end) == (30, day(9), day(38))


def test_lifetime_window_takes_the_nearest_posts_on_both_sides() -> None:
    results = score_posts([varied(n, "lifetime") for n in range(41)])

    middle, first = results[20], results[0]
    assert (middle.window_size, middle.window_start, middle.window_end) == (30, day(5), day(35))
    assert (first.window_size, first.window_start, first.window_end) == (30, day(1), day(30))


def test_lifetime_window_prefers_the_earlier_post_at_equal_distance() -> None:
    small = LearningConfig(window=3, min_window=1, min_component_values=1)

    middle = score_posts([varied(n, "lifetime") for n in range(5)], small)[2]

    # day 1 and day 3 are nearest; day 0 and day 4 are equally far, the earlier one wins
    assert (middle.window_size, middle.window_start, middle.window_end) == (3, day(0), day(3))


def test_cohorts_are_normalised_separately() -> None:
    measured = [varied(n) for n in range(12)]
    imported = [
        varied(n, "lifetime", saved=900 + n, shares=700 + 2 * n, likes=5000 + 3 * n)
        for n in range(12)
    ]

    alone = by_id(score_posts(measured))
    together = by_id(score_posts(measured + imported))

    for p in measured:
        assert together[p.post_id].score == alone[p.post_id].score
    assert all(together[p.post_id].score is not None for p in imported)
    assert all(together[p.post_id].window_size == 11 for p in imported)


def test_score_is_limited_to_plus_and_minus_four() -> None:
    posts = [post(n) for n in range(11)]
    huge = post(11, saved=900, shares=900, profile_visits=900, comments=900, likes=900)
    tiny = post(11, saved=0, shares=0, profile_visits=0, comments=0, likes=0)

    assert score_posts([*posts, huge])[11].score == 4.0
    assert score_posts([*posts, tiny])[11].score == -4.0
    # one component far out, the others on the median: the limit applies to the component
    assert score_posts([*posts, post(11, saved=900)])[11].score == pytest.approx(0.3 * 4.0)


def test_spread_has_a_lower_limit() -> None:
    # All window posts are identical, so the spread is 0 and the limit of 0.05 applies.
    posts = [post(n) for n in range(11)]

    got = score_posts([*posts, post(11, saved=21)])[11]

    assert got.score == pytest.approx(0.3 * math.log(21.5 / 20.5) / 0.05)


def test_negative_value_counts_as_missing() -> None:
    posts = [varied(n) for n in range(11)]

    assert score_posts([*posts, varied(11, shares=-1)])[11].score == pytest.approx(
        score_posts([*posts, varied(11, shares=None)])[11].score
    )


def test_results_come_in_input_order_and_are_repeatable() -> None:
    posts = [varied(n) for n in (5, 0, 11, 3, 8, 1, 10, 2, 9, 4, 7, 6)]

    first, second = score_posts(posts), score_posts(posts)
    in_time_order = score_posts(sorted(posts, key=lambda p: p.published_at))

    assert [r.post_id for r in first] == [p.post_id for p in posts]
    assert first == second
    assert by_id(first) == by_id(in_time_order)


def test_unknown_cohort_is_refused() -> None:
    with pytest.raises(ValueError, match="cohort"):
        score_posts([post(0, "weekly")])
