"""A player's record: hands won and lost, and in betting mode the bankroll's path."""

from dataclasses import dataclass, field

HISTORY = 200  # Balances kept for the chart: one after each hand, the latest ones.
COUNTS = ("hands", "wins", "losses", "pushes", "blackjacks")


def _count(value):
    return value if type(value) is int and value >= 0 else 0


@dataclass
class Stats:
    hands: int = 0
    wins: int = 0
    losses: int = 0
    pushes: int = 0
    blackjacks: int = 0  # Hands dealt a natural, whether or not it won.
    biggest_win: int = 0  # In cents.
    net: int = 0  # Won minus lost, in cents.
    history: list[int] = field(default_factory=list)

    def record(self, net, blackjack, balance):
        """Add a finished hand. net is what it won or lost in cents, balance what is left."""
        if not self.history:
            self.history.append(balance - net)  # Where the chart starts.
        self.hands += 1
        self.blackjacks += blackjack
        if net > 0:
            self.wins += 1
            self.biggest_win = max(self.biggest_win, net)
        elif net < 0:
            self.losses += 1
        else:
            self.pushes += 1
        self.net += net
        self.note_balance(balance)

    def record_outcome(self, outcome, blackjack):
        """Add a finished simple-mode hand: outcome is 'win', 'loss' or 'push'."""
        self.hands += 1
        self.blackjacks += blackjack
        if outcome == "win":
            self.wins += 1
        elif outcome == "loss":
            self.losses += 1
        else:
            self.pushes += 1

    def note_balance(self, balance):
        """Add a point to the chart, for example after the bankroll is reset."""
        self.history.append(balance)
        del self.history[:-HISTORY]

    @property
    def win_rate(self):
        """Wins as a share of all hands, or None before the first hand."""
        return self.wins / self.hands if self.hands else None

    def to_dict(self):
        data = {name: getattr(self, name) for name in COUNTS}
        return {**data, "biggest_win": self.biggest_win, "net": self.net, "history": self.history}

    @classmethod
    def from_dict(cls, data):
        """Whatever was saved, or an empty record if it is damaged. Never raises."""
        if not isinstance(data, dict):
            return cls()
        counts = {name: _count(data.get(name)) for name in COUNTS}
        if counts["wins"] + counts["losses"] + counts["pushes"] != counts["hands"]:
            return cls()  # The counts disagree, so none of them can be trusted.
        history = data.get("history")
        history = (
            [b for b in history if type(b) is int and b >= 0] if isinstance(history, list) else []
        )
        net = data.get("net")
        return cls(
            **counts,
            biggest_win=_count(data.get("biggest_win")),
            net=net if type(net) is int else 0,
            history=history[-HISTORY:],
        )
