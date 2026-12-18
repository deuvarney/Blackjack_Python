"""Computer players. They follow basic strategy, without splitting or insurance."""

from .strategy import chart


def play(hand, up_value, deal, simple):
    """Play a hand out. deal() adds a card to it; up_value is the dealer's card."""
    while hand.value < 21:
        code = chart(hand, up_value, can_split=False)
        first = len(hand.cards) == 2 and not simple
        if code == "Rh" and first:
            hand.surrendered = True
            return
        if code in ("D", "Ds") and first:
            deal()
            return
        if code in ("S", "Ds"):
            return
        deal()
