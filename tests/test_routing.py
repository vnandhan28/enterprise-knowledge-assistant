"""Tests for the comparison of the four ways of routing, with made-up scores."""

from evals.compare_routing import compare


def row(correct, seconds=5.0, cost=0.0):
    return {"correct": correct, "seconds": seconds, "cost": cost}


SMALL = {"A": row(True), "B": row(False), "C": row(False), "D": row(True), "HIDDEN": row(True)}
BIG = {"A": row(True, 1, 0.01), "B": row(True, 1, 0.01), "C": row(True, 1, 0.01), "D": row(False, 1, 0.01)}


def test_perfect_router_beats_random():
    result = compare(SMALL, BIG, {"B", "C"})
    assert [result[name]["correct"] for name in ("always_small", "always_big", "router")] == [3, 4, 5]
    assert (result["router"]["better_than_small"], result["router"]["worse_than_small"]) == (2, 0)
    # Two of four questions at random: 3 + 2 * (2 better - 1 worse) / 4 = 3.5 on average, all right in 1 of 6.
    assert result["random"]["correct_average"] == 3.5
    assert abs(result["random"]["share_of_draws_at_least_as_good_as_the_router"] - 1 / 6) < 0.02


def test_restricted_questions_are_never_sent_and_cost_is_counted():
    result = compare(SMALL, BIG, set(BIG))
    assert (result["always_big"]["to_big_model"], result["always_big"]["of"]) == (4, 5)
    assert result["always_big"]["estimated_cost_per_1000_questions"] == 8
    assert result["always_small"]["estimated_cost_per_1000_questions"] == 0
