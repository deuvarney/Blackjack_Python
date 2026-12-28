"""The table in words, for a screen reader: what is dealt, what can be done and what happened."""

from .round import Action, Phase, explain
from .rules import money

RANKS = {"A": "ace", "J": "jack", "Q": "queen", "K": "king"}
SUITS = {"C": "clubs", "S": "spades", "H": "hearts", "D": "diamonds"}
SCREENS = {
    True: "Settings",
    "stats": "Statistics",
    "features": "Features",
    "rules": "Rules",
    "help": "How to play",
    "daily": "Daily challenge",
}
ORDER = (
    Action.HIT,
    Action.STAND,
    Action.DOUBLE,
    Action.SPLIT,
    Action.SURRENDER,
    Action.INSURE,
    Action.DECLINE,
)


def card_name(card):
    return f"{RANKS.get(card.rank, card.rank)} of {SUITS[card.suit]}"


def cards_in_words(cards):
    return ", ".join(card_name(card) for card in cards)


def describe(table, menu=False):
    """A sentence or two for the state of the table, or what to do next between hands. Only what
    the player could see."""
    if menu:
        return (
            f"{SCREENS.get(menu, 'Settings')} open. Move with the arrow keys, choose with Enter "
            "and close with Escape."
        )
    round_ = table.round
    if round_ is None:
        return bet_words(table)
    if round_.over:
        return _result(table, round_)
    return _in_play(round_)


def _in_play(round_):
    seen = round_.dealer_showing
    words = [f"Dealer shows {cards_in_words(seen.cards)}."]
    if round_.phase is Phase.INSURANCE:
        words.append("Insurance? Yes or no.")
    else:
        hand = round_.hand
        which = (
            f"Hand {round_.active + 1} of {len(round_.hands)}: " if len(round_.hands) > 1 else ""
        )
        words.append(f"{which}You have {cards_in_words(hand.cards)}, {hand.total}.")
    allowed = [action.value for action in ORDER if action in round_.actions()]
    if allowed:
        words.append("You can " + ", ".join(allowed) + ".")
    return " ".join(words)


def _result(table, round_):
    words = [f"Dealer has {cards_in_words(round_.dealer.cards)}, {round_.dealer.total}."]
    for number, hand in enumerate(round_.hands, 1):
        which = f"Hand {number}: " if len(round_.hands) > 1 else ""
        words.append(f"{which}{explain(hand, round_.dealer)}.")
    if not round_.simple:
        net = round_.net
        outcome = "You won " + money(net) if net > 0 else "You lost " + money(-net)
        words.append(
            (outcome if net else "You got your bet back") + f". Bankroll {money(table.balance)}."
        )
    return " ".join(words)


def bet_words(table):
    """Between hands: what to do next."""
    if table.simple:
        return "Press Deal to play."
    return f"Place your bet. Bankroll {money(table.balance)}, bet {money(table.bet)}."
