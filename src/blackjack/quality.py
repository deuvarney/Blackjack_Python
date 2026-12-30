"""Drawing quality that follows how well the game is keeping up. Behind the adaptive_quality flag.

Frames that keep coming too late make the game stutter, which feels worse than plainer drawing.
Quality steps down when they do, and comes back only after a long run of easy frames. A step
that is undone by a stutter is not tried again that session.
"""

TOP, BOTTOM = 2, 0
SLOW = 1 / 36  # Seconds a frame may take on average before quality drops.
EASY = 1 / 50  # And how quickly they come when there is room to spare.
DROP_AFTER = 3.0  # Seconds of slow frames before quality drops.
RAISE_AFTER = 40.0  # Seconds of easy frames before it comes back.
STALL = 0.5  # A longer frame is the browser tab being away or the window being dragged.
SMOOTHING = 0.1


class Quality:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.level = TOP
        self.ceiling = TOP  # A level above this was tried and was too much.
        self.average = 1 / 60
        self.slow_for = self.easy_for = 0.0
        self.raised_at = None  # How long ago the last rise was, while it is still on trial.

    def update(self, dt):
        """Take one frame's length in seconds. Returns the level to draw at."""
        if not self.enabled or dt <= 0 or dt > STALL:
            return self.level
        self.average += (dt - self.average) * SMOOTHING
        if self.raised_at is not None:
            self.raised_at += dt
            if self.raised_at > 20:
                self.raised_at = None  # It held, so the rise is kept.
        if self.average > SLOW:
            self.slow_for, self.easy_for = self.slow_for + dt, 0.0
            if self.slow_for >= DROP_AFTER and self.level > BOTTOM:
                if self.raised_at is not None:
                    self.ceiling = self.level - 1  # That rise was too much.
                    self.raised_at = None
                self.level -= 1
                self.slow_for = 0.0
        elif self.average < EASY:
            self.slow_for, self.easy_for = 0.0, self.easy_for + dt
            if self.easy_for >= RAISE_AFTER and self.level < self.ceiling:
                self.level += 1
                self.easy_for, self.raised_at = 0.0, 0.0
        else:
            self.slow_for = self.easy_for = 0.0
        return self.level

    @property
    def lights(self):
        """The light show, dust and confetti only at the top."""
        return self.level == TOP

    @property
    def face_rate(self):
        """How often faces are redrawn each second."""
        return {2: 30, 1: 20, 0: 12}[self.level]


class FrameMeter:
    """The frame rate and average frame time over a short window, for developer mode.

    A frame longer than STALL is the tab being away or the window being dragged, not a frame
    rate: it starts the window again instead of being counted.
    """

    def __init__(self, window=0.5):
        self.window = window
        self.elapsed = 0.0
        self.frames = 0
        self.fps = 0.0
        self.ms = 0.0
        self.measured = False

    def tick(self, dt):
        """Take one frame's length in seconds. Returns True when a reading has been updated."""
        if dt <= 0:
            return False
        if dt > STALL:
            self.elapsed, self.frames = 0.0, 0
            return False
        self.elapsed += dt
        self.frames += 1
        if self.elapsed < self.window:
            return False
        self.fps = self.frames / self.elapsed
        self.ms = 1000 * self.elapsed / self.frames
        self.elapsed, self.frames = 0.0, 0
        self.measured = True
        return True

    @property
    def reading(self):
        """What developer mode shows, or None until the first window has been measured."""
        if not self.measured:
            return None
        return f"{self.fps:.1f} fps  ·  {self.ms:.1f} ms"
