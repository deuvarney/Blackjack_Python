"""Where each card is while it is being dealt, moved or turned over. No drawing here."""

import math
from dataclasses import dataclass
from typing import NamedTuple

# Seconds at normal speed. The turn is slow enough to watch.
DEAL, FLIP, SLIDE = 0.34, 0.6, 0.25
THINK = 0.3  # A computer player's pause before taking another card.
SHUFFLE = 1.5  # The discards riffling back into the shoe, before the first card is dealt.
FLIP_FROM = 0.8  # A face-up card starts turning this far into its flight.
PACES = {"slow": 1.6, "normal": 1.0, "fast": 0.5}
REDUCED_PACE = 0.04  # Reduced motion: cards land almost at once. Not 0, which no sprite can take.


class Look(NamedTuple):
    pos: tuple
    turn: float = 1.0  # 0 is face down, 1 face up, between is turning over.
    lift: float = 0.0  # How far off the table, 0 to 1.
    spin: float = 0.0  # Degrees.
    scale: float = 1.0  # Computer players' cards are smaller.

    @property
    def face_up(self):
        return self.turn >= 0.5


@dataclass
class Sprite:
    origin: tuple
    target: tuple
    start: float
    duration: float
    face_up: bool
    origin_scale: float = 1.0
    scale: float = 1.0
    origin_angle: float = 0.0
    angle: float = 0.0  # How it lies once there: fanned cards are tilted.
    flip_at: float | None = None
    flip_time: float = FLIP
    dealing: bool = True  # Not on the table until it starts.

    def travelled(self, now):
        t = min(max((now - self.start) / self.duration, 0.0), 1.0)
        return 1 - (1 - t) ** 3

    def position(self, now):
        eased = self.travelled(now)
        return tuple(a + (b - a) * eased for a, b in zip(self.origin, self.target, strict=True))

    def size(self, now):
        return self.origin_scale + (self.scale - self.origin_scale) * self.travelled(now)

    def tilt(self, now):
        return self.origin_angle + (self.angle - self.origin_angle) * self.travelled(now)


class Animator:
    def __init__(self, shoe_pos):
        self.shoe_pos = shoe_pos
        self.pace = PACES["normal"]
        self.now = 0.0
        self.busy_until = 0.0
        self.next_start = 0.0  # When the next card may leave the shoe.
        self.round = None
        self.sprites = {}
        self.deals = []  # Start times of cards not yet heard.
        self.shuffle_at, self.shuffle_for = 0.0, 0.0

    @property
    def busy(self):
        return self.now < self.busy_until

    @property
    def waiting(self):
        """Cards the round has dealt that have not left the shoe yet, as seen."""
        return sum(s.dealing and self.now < s.start for s in self.sprites.values())

    def shuffling(self):
        """How far the shuffle has got, 0 to 1, or None when the shoe is not being shuffled."""
        if not self.shuffle_for:
            return None
        done = (self.now - self.shuffle_at) / self.shuffle_for
        return done if 0 <= done < 1 else None

    def sync(self, round_, placed, shuffled=False):
        """Queue whatever changed. placed is (card, position, face up, scale, angle) for every
        card; the angle may be left off. shuffled says the shoe was shuffled for a new round,
        which then waits for the shuffle before the first card leaves it."""
        if round_ is not self.round:
            self.round, self.sprites, self.deals = round_, {}, []
            self.busy_until = self.next_start = self.now
            self.shuffle_at, self.shuffle_for = self.now, 0.0
            if shuffled and round_ is not None:
                self.shuffle_for = SHUFFLE * self.pace
                self.busy_until = self.next_start = self.now + self.shuffle_for
        if round_ is None:
            return
        targets = {
            id(card): (pos, face_up, scale, angle[0] if angle else 0.0)
            for card, pos, face_up, scale, *angle in placed
        }
        for key, sprite in self.sprites.items():
            pos, _, scale, angle = targets[key]
            if pos != sprite.target or scale != sprite.scale or angle != sprite.angle:
                if self.now >= sprite.start:
                    sprite.origin, sprite.origin_scale, sprite.origin_angle = (
                        sprite.position(self.now),
                        sprite.size(self.now),
                        sprite.tilt(self.now),
                    )
                    sprite.start, sprite.duration = self.now, SLIDE * self.pace
                    sprite.dealing = False
                    self.busy_until = max(self.busy_until, self.now + sprite.duration)
                sprite.target, sprite.scale, sprite.angle = pos, scale, angle
        drawn_by_dealer = {id(card) for card in round_.dealer.cards[2:]}
        hit_by_bot = {id(card) for hand in round_.others for card in hand.cards[2:]}
        for card in round_.dealt:
            key = id(card)
            if key in self.sprites:
                continue
            if key in drawn_by_dealer:
                self._reveal(targets)  # The hole card turns over before the dealer draws.
            pos, face_up, scale, angle = targets[key]
            start = max(self.now, self.next_start)
            if key in hit_by_bot:
                start += THINK * self.pace
            sprite = Sprite(self.shoe_pos, pos, start, DEAL * self.pace, face_up, scale=scale)
            sprite.angle = angle
            sprite.flip_time = FLIP * self.pace
            self.next_start = end = start + sprite.duration
            if face_up:
                sprite.flip_at = start + sprite.duration * FLIP_FROM
                end = max(end, sprite.flip_at + sprite.flip_time)
            self.sprites[key] = sprite
            self.deals.append(start)
            self.busy_until = max(self.busy_until, end)
        self._reveal(targets)

    def _reveal(self, targets):
        for key, sprite in self.sprites.items():
            if not sprite.face_up and targets[key][1]:
                sprite.face_up = True
                sprite.flip_at = max(self.now, self.busy_until)
                sprite.flip_time = FLIP * self.pace
                self.busy_until = self.next_start = sprite.flip_at + sprite.flip_time

    def update(self, dt):
        """Advance, and return how many cards left the shoe in this step."""
        self.now += dt
        heard = sum(start <= self.now for start in self.deals)
        self.deals = [start for start in self.deals if start > self.now]
        return heard

    def skip(self):
        self.now = self.busy_until
        self.next_start = min(self.next_start, self.now)
        self.deals = []

    def settled(self, card):
        """Whether a card has landed and finished turning, so its value can be shown."""
        sprite = self.sprites[id(card)]
        if sprite.dealing and self.now < sprite.start + sprite.duration:
            return False
        return sprite.flip_at is None or self.now >= sprite.flip_at + sprite.flip_time

    def seen(self, card):
        """Whether a card is face up and has finished turning: what a player could count."""
        sprite = self.sprites.get(id(card))
        return sprite is not None and sprite.face_up and self.settled(card)

    def at_rest(self, card):
        """Settled and not sliding to a new place, so a label beside it won't run ahead."""
        sprite = self.sprites[id(card)]
        return self.settled(card) and (sprite.dealing or self.now >= sprite.start + sprite.duration)

    def look(self, card):
        """How a card looks now, or None if it has not been dealt yet."""
        sprite = self.sprites[id(card)]
        if sprite.dealing and self.now < sprite.start:
            return None
        flying = sprite.travelled(self.now) if sprite.dealing else 1.0
        lift = math.sin(math.pi * flying) if flying < 1 else 0.0
        spin = -24 * (1 - flying) + sprite.tilt(self.now)
        turn = 1.0 if sprite.face_up else 0.0
        if sprite.face_up and sprite.flip_at is not None:
            turn = min(max((self.now - sprite.flip_at) / sprite.flip_time, 0.0), 1.0)
            if 0 < turn < 1:
                lift = max(lift, math.sin(math.pi * turn))
        return Look(sprite.position(self.now), turn, lift, spin, sprite.size(self.now))
