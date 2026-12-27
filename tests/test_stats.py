import pytest

from blackjack.stats import HISTORY, Stats


def test_a_new_record_is_empty():
    stats = Stats()
    assert (stats.hands, stats.win_rate, stats.net, stats.history) == (0, None, 0, [])


def test_hands_are_counted_by_what_they_won_or_lost():
    stats = Stats()
    stats.record(1500, True, 101_500)  # A blackjack.
    stats.record(-1000, False, 100_500)
    stats.record(0, False, 100_500)
    stats.record(500, False, 101_000)
    assert (stats.hands, stats.wins, stats.losses, stats.pushes) == (4, 2, 1, 1)
    assert stats.blackjacks == 1
    assert stats.biggest_win == 1500
    assert stats.net == 1000
    assert stats.win_rate == 0.5


def test_the_chart_starts_where_the_player_started_and_follows_each_hand():
    stats = Stats()
    stats.record(-500, False, 99_500)
    stats.record(1000, False, 100_500)
    assert stats.history == [100_000, 99_500, 100_500]


def test_only_the_latest_balances_are_kept():
    stats = Stats()
    for _ in range(HISTORY + 50):
        stats.record(500, False, 100_000)
    assert len(stats.history) == HISTORY


def test_a_reset_bankroll_shows_on_the_chart():
    stats = Stats()
    stats.record(-100_000, False, 0)
    stats.note_balance(100_000)
    assert stats.history == [100_000, 0, 100_000]


def test_a_record_survives_saving():
    stats = Stats()
    stats.record(1500, True, 101_500)
    stats.record(-500, False, 101_000)
    assert Stats.from_dict(stats.to_dict()) == stats


@pytest.mark.parametrize(
    "damaged",
    [
        None,
        [],
        "x",
        {"hands": -1},
        {"hands": 1.5},
        {"hands": "3", "wins": 3},
        {"hands": 5, "wins": 1, "losses": 1, "pushes": 1},  # Do not add up.
    ],
)
def test_damaged_data_gives_an_empty_record(damaged):
    assert Stats.from_dict(damaged) == Stats()


def test_bad_values_in_a_good_record_are_dropped():
    data = {
        "hands": 2,
        "wins": 1,
        "losses": 1,
        "history": [100_000, "x", -5, 1.5, 99_000],
        "net": "lots",
        "biggest_win": -3,
    }
    stats = Stats.from_dict(data)
    assert (stats.hands, stats.history, stats.net, stats.biggest_win) == (
        2,
        [100_000, 99_000],
        0,
        0,
    )


def test_simple_outcomes_are_counted_without_money_or_history():
    stats = Stats()
    stats.record_outcome("win", True)
    stats.record_outcome("loss", False)
    stats.record_outcome("push", False)
    assert (stats.hands, stats.wins, stats.losses, stats.pushes, stats.blackjacks) == (
        3,
        1,
        1,
        1,
        1,
    )
    assert (stats.biggest_win, stats.net, stats.history) == (0, 0, [])
    assert Stats.from_dict(stats.to_dict()) == stats
