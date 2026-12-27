"""Hi-Lo card counting: the running count of the cards seen since the shoe was shuffled.

Low cards (2 to 6) are +1, 7 to 9 are 0, tens and aces are -1. The count is of cards that have
been seen face up, so the dealer's hole card joins it when it turns over.
"""

HI_LO = {"2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 0, "8": 0, "9": 0}


def value(card):
    """A card's Hi-Lo value: ten, face cards and aces count -1."""
    return HI_LO.get(card.rank, -1)


def running_count(base, round_, seen=lambda card: True):
    """base is the count of earlier rounds. The cards of round_ that seen() says can be seen
    are added."""
    if round_ is None:
        return base
    return base + sum(value(card) for card in round_.dealt if seen(card))


def true_count(running, cards_left):
    """The running count per deck still to be dealt, to one place. Zero with no cards left."""
    if cards_left <= 0:
        return 0.0
    return round(running / (cards_left / 52), 1)


def signed(number):
    """+3, -2 or 0, as counters write it."""
    return f"+{number}" if number > 0 else str(number)
