import random
from datetime import date, timedelta

from conftest import cards

from blackjack import daily
from blackjack.cards import Shoe
from blackjack.flags import Flags
from blackjack.round import Action
from blackjack.storage import MemoryStore
from blackjack.table import Table

DAY = date(2026, 12, 27)


def make_table(store=None, today=DAY, flags=""):
    store = store or MemoryStore()
    table = Table(Shoe(random.Random(1)), store, flags=Flags.parse(flags), today=lambda: today)
    return table


def play_hand(table):
    assert table.deal()
    while not table.round.over:
        table.act(Action.STAND)


def cards_of(table, count=12):
    return [str(card) for card in table.shoe.cards[-count:]]


def test_the_shoe_is_the_same_for_everyone_on_a_day_and_differs_between_days():
    first, second = make_table(), make_table()
    first.start_daily()
    second.start_daily()
    assert cards_of(first) == cards_of(second)
    other = make_table(today=DAY + timedelta(days=1))
    other.start_daily()
    assert cards_of(other) != cards_of(first)


def test_the_challenge_has_its_own_bankroll_and_leaves_the_players_alone():
    store = MemoryStore()
    table = make_table(store)
    own = table.balance
    table.configure("bots", 3)
    table.start_daily()
    assert table.balance == daily.BANKROLL and table.bots == 0
    play_hand(table)
    assert table.stats.hands == 0 and table.best >= own
    saved = store.load()
    assert saved["balance"] == own and saved["bots"] == 3  # What is kept is the player's own.
    table.leave_daily()
    assert table.balance == own and table.bots == 3 and table.daily is None


def lose_a_hand(table, balance=500):
    """The player stands on 16 against 17 with everything left on the bet."""
    table.shoe = Shoe(random.Random(1), stacked=cards("10", "10", "6", "7"))
    table.balance = table.bet = balance
    play_hand(table)


def test_it_ends_after_twenty_hands_and_records_the_first_try_only():
    store = MemoryStore()
    table = make_table(store)
    table.start_daily()
    for _ in range(daily.HANDS):
        assert not table.daily.finished
        play_hand(table)
    run = table.daily
    assert run.finished and run.hands == daily.HANDS and run.first
    assert table.daily_scores == {DAY.isoformat(): run.final}
    assert not table.can_deal()
    table.leave_daily()
    table.start_daily()  # Again: whatever comes of it, the first result stands.
    assert not table.daily.first
    table.daily.hands = daily.HANDS - 1
    lose_a_hand(table)
    assert table.daily.finished and table.daily.final == 0
    assert make_table(store).daily_scores == {DAY.isoformat(): run.final}


def test_it_ends_early_when_the_money_runs_out():
    table = make_table()
    table.start_daily()
    lose_a_hand(table)
    assert table.daily.finished and table.daily.final == 0 and table.daily.hands == 1
    assert not table.broke  # No "start over": the challenge is over.


def test_nothing_else_can_be_changed_during_the_challenge():
    table = make_table()
    table.start_daily()
    table.set_mode("simple")
    table.configure("bots", 2)
    table.configure("decks", 1)
    table.reset_bankroll()
    assert (table.mode, table.bots, table.decks) == ("betting", 0, 6)
    assert table.balance == daily.BANKROLL
    assert not table.start_daily()  # Not twice.
    table.deal()
    assert not table.leave_daily()  # Not in the middle of a hand.


def test_the_challenge_needs_its_flag_and_a_finished_hand():
    assert not make_table(flags="-daily_challenge").start_daily()
    table = make_table()
    table.deal()
    assert not table.start_daily()


def test_the_scores_ignore_damage():
    assert daily.clean({"2026-12-01": 90000, "nope": 5, "2026-12-02": -1, "2026-12-03": "x"}) == {
        "2026-12-01": 90000
    }
    assert daily.clean("junk") == {}
    many = {(DAY - timedelta(days=n)).isoformat(): 1 for n in range(100)}
    assert len(daily.clean(many)) == daily.KEEP


def test_streaks_count_days_in_a_row():
    scores = {(DAY - timedelta(days=n)).isoformat(): 1 for n in (1, 2, 3, 5)}
    assert daily.streak(scores, DAY) == 3  # Today isn't over yet.
    scores[DAY.isoformat()] = 1
    assert daily.streak(scores, DAY) == 4
    assert daily.streak({}, DAY) == 0


def test_recent_lists_the_last_days_with_today_last():
    days = daily.recent({DAY.isoformat(): 5}, DAY, 3)
    assert [d for d, _ in days] == [DAY - timedelta(days=2), DAY - timedelta(days=1), DAY]
    assert [s for _, s in days] == [None, None, 5]


def test_the_scores_are_saved():
    store = MemoryStore()
    table = make_table(store)
    table.start_daily()
    for _ in range(daily.HANDS):
        play_hand(table)
    again = make_table(store)
    assert again.daily_scores == table.daily_scores
