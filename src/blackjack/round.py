"""One round of play, as a state machine. No pygame here."""

from enum import Enum

from .hand import Hand
from .rules import RULES


class Phase(Enum):
    INSURANCE = "insurance"
    PLAYER = "player"
    OVER = "over"


class Action(Enum):
    HIT = "hit"
    STAND = "stand"
    DOUBLE = "double"
    SPLIT = "split"
    SURRENDER = "surrender"
    INSURE = "insure"
    DECLINE = "decline"


class Result(Enum):
    BLACKJACK = "blackjack"
    WIN = "win"
    DEALER_BUST = "dealer bust"
    PUSH = "push"
    LOSS = "loss"
    BUST = "bust"
    SURRENDER = "surrender"
    DEALER_BLACKJACK = "dealer blackjack"


def explain(hand, dealer):
    """A plain reason for a settled hand's result."""
    return {
        Result.BLACKJACK: "Blackjack pays 3:2",
        Result.WIN: f"Your {hand.value} beats {dealer.value}",
        Result.DEALER_BUST: f"Dealer busts with {dealer.value}",
        Result.PUSH: "Push: both blackjack" if hand.natural else f"Push at {hand.value}",
        Result.LOSS: f"Dealer's {dealer.value} beats {hand.value}",
        Result.BUST: f"You bust with {hand.value}",
        Result.SURRENDER: "Surrendered: half back",
        Result.DEALER_BLACKJACK: "Dealer has blackjack",
    }[hand.result]


class Round:
    def __init__(self, shoe, bet, wallet, rules=RULES):
        """Take the bet from wallet.balance and deal."""
        if not 0 < bet <= wallet.balance:
            raise ValueError("the bet must be covered by the bankroll")
        self.shoe, self.wallet, self.rules = shoe, wallet, rules
        wallet.balance -= bet
        self.staked = bet
        self.returned = 0
        self.insurance = 0
        self.hands = [Hand(bet=bet)]
        self.dealer = Hand()
        self.dealt = []  # Every card in the order it left the shoe.
        self.active = 0
        for _ in range(2):
            self._deal(self.hands[0])
            self._deal(self.dealer)
        if self.dealer.cards[0].rank == "A" and wallet.balance >= bet // 2:
            self.phase = Phase.INSURANCE
        else:
            self._peek()

    @property
    def over(self):
        return self.phase is Phase.OVER

    @property
    def hand(self):
        return self.hands[self.active]

    @property
    def net(self):
        """What the round won or lost, once it is over."""
        return self.returned - self.staked

    @property
    def dealer_showing(self):
        """The dealer's total as far as the player can see it."""
        if self.over:
            return self.dealer
        return Hand(self.dealer.cards[:1])

    def actions(self):
        """Exactly what the player may do now."""
        if self.phase is Phase.INSURANCE:
            return {Action.INSURE, Action.DECLINE}
        if self.over:
            return set()
        hand, allowed = self.hand, {Action.HIT, Action.STAND}
        if len(hand.cards) == 2:
            covered = self.wallet.balance >= hand.bet
            if covered:
                allowed.add(Action.DOUBLE)
                if (
                    hand.cards[0].rank == hand.cards[1].rank
                    and len(self.hands) < self.rules.max_hands
                ):
                    allowed.add(Action.SPLIT)
            if len(self.hands) == 1:
                allowed.add(Action.SURRENDER)
        return allowed

    def act(self, action):
        """Do one of actions(). Anything else is ignored, so stray input is harmless."""
        if action not in self.actions():
            return False
        getattr(self, "_" + action.value)()
        return True

    def _deal(self, hand):
        card = self.shoe.deal()
        hand.add(card)
        self.dealt.append(card)

    def _stake(self, amount):
        self.wallet.balance -= amount
        self.staked += amount

    def _insure(self):
        self.insurance = self.hands[0].bet // 2
        self._stake(self.insurance)
        self._peek()

    def _decline(self):
        self._peek()

    def _peek(self):
        # A natural on either side ends the round before anyone acts.
        if self.dealer.natural or self.hands[0].natural:
            self._settle()
        else:
            self.phase = Phase.PLAYER

    def _hit(self):
        self._deal(self.hand)
        if self.hand.value >= 21:
            self._advance()

    def _stand(self):
        self._advance()

    def _double(self):
        self._stake(self.hand.bet)
        self.hand.bet *= 2
        self._deal(self.hand)
        self._advance()

    def _split(self):
        hand = self.hand
        self._stake(hand.bet)
        other = Hand([hand.cards.pop()], bet=hand.bet, from_split=True)
        hand.from_split = True
        self.hands.insert(self.active + 1, other)
        aces = other.cards[0].rank == "A"
        self._deal(hand)
        if aces:
            # One card each, and no more decisions on either.
            self._deal(other)
            self.active += 1
            self._advance()
        elif hand.value == 21:
            self._advance()

    def _surrender(self):
        self.hand.surrendered = True
        self._advance()

    def _advance(self):
        """Move to the next hand that needs a decision, or to the dealer."""
        while self.active + 1 < len(self.hands):
            self.active += 1
            if len(self.hand.cards) == 1:
                self._deal(self.hand)
                if self.hand.value < 21:
                    return
        self._dealer_turn()

    def _dealer_turn(self):
        if any(not hand.bust and not hand.surrendered for hand in self.hands):
            while self.dealer.value < 17:
                self._deal(self.dealer)
        self._settle()

    def _settle(self):
        self.phase = Phase.OVER
        for hand in self.hands:
            hand.result, back = self._judge(hand)
            self.returned += back
        if self.dealer.natural:
            self.returned += self.insurance * 3  # Pays 2:1, plus the stake.
        self.wallet.balance += self.returned

    def _judge(self, hand):
        """The result of a hand and what goes back to the player."""
        bet, dealer = hand.bet, self.dealer
        if hand.surrendered:
            return Result.SURRENDER, bet // 2
        if hand.bust:
            return Result.BUST, 0
        if hand.natural:
            if dealer.natural:
                return Result.PUSH, bet
            return Result.BLACKJACK, bet + bet * 3 // 2
        if dealer.natural:
            return Result.DEALER_BLACKJACK, 0
        if dealer.bust:
            return Result.DEALER_BUST, bet * 2
        if hand.value > dealer.value:
            return Result.WIN, bet * 2
        if hand.value < dealer.value:
            return Result.LOSS, 0
        return Result.PUSH, bet
