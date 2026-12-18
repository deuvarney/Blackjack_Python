"""Where each card is while it is being dealt, moved or turned over. No drawing here."""

from dataclasses import dataclass

DEAL, FLIP, SLIDE = 0.22, 0.2, 0.2  # Seconds.


@dataclass
class Sprite:
    origin: tuple
    target: tuple
    start: float
    duration: float
    face_up: bool
    flip_at: float | None = None
    dealing: bool = True  # Not on the table until it starts.

    def position(self, now):
        t = min(max((now - self.start) / self.duration, 0.0), 1.0)
        eased = 1 - (1 - t) ** 2
        return tuple(a + (b - a) * eased for a, b in zip(self.origin, self.target, strict=True))


class Animator:
    def __init__(self, shoe_pos):
        self.shoe_pos = shoe_pos
        self.now = 0.0
        self.busy_until = 0.0
        self.round = None
        self.sprites = {}
        self.deals = []  # Start times of cards not yet heard.

    @property
    def busy(self):
        return self.now < self.busy_until

    def sync(self, round_, placed):
        """Queue whatever changed. placed is (card, position, face up) for every card."""
        if round_ is not self.round:
            self.round, self.sprites, self.deals = round_, {}, []
            self.busy_until = self.now
        if round_ is None:
            return
        targets = {id(card): (pos, face_up) for card, pos, face_up in placed}
        for key, sprite in self.sprites.items():
            pos = targets[key][0]
            if pos != sprite.target:
                if self.now >= sprite.start:
                    sprite.origin = sprite.position(self.now)
                    sprite.start, sprite.duration = self.now, SLIDE
                    sprite.dealing = False
                    self.busy_until = max(self.busy_until, self.now + SLIDE)
                sprite.target = pos
        drawn_by_dealer = {id(card) for card in round_.dealer.cards[2:]}
        for card in round_.dealt:
            key = id(card)
            if key in self.sprites:
                continue
            if key in drawn_by_dealer:
                self._reveal(targets)  # The hole card turns over before the dealer draws.
            pos, face_up = targets[key]
            start = max(self.now, self.busy_until)
            self.sprites[key] = Sprite(self.shoe_pos, pos, start, DEAL, face_up)
            self.deals.append(start)
            self.busy_until = start + DEAL
        self._reveal(targets)

    def _reveal(self, targets):
        for key, sprite in self.sprites.items():
            if not sprite.face_up and targets[key][1]:
                sprite.face_up = True
                sprite.flip_at = max(self.now, self.busy_until)
                self.busy_until = sprite.flip_at + FLIP

    def update(self, dt):
        """Advance, and return how many cards left the shoe in this step."""
        self.now += dt
        heard = sum(start <= self.now for start in self.deals)
        self.deals = [start for start in self.deals if start > self.now]
        return heard

    def skip(self):
        self.now = self.busy_until
        self.deals = []

    def look(self, card):
        """(position, face up, width as a share) of a card, or None if not dealt yet."""
        sprite = self.sprites[id(card)]
        if sprite.dealing and self.now < sprite.start:
            return None
        face_up, width = sprite.face_up, 1.0
        if sprite.flip_at is not None:
            progress = (self.now - sprite.flip_at) / FLIP
            if progress < 1:
                face_up = progress >= 0.5
                width = abs(1 - 2 * max(progress, 0.0))
        return sprite.position(self.now), face_up, width
