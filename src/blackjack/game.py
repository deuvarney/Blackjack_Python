"""Input and the main loop."""

import asyncio
import random
import sys

import pygame

from . import assets, counting, layout, speech, storage, view
from .animation import PACES, REDUCED_PACE, Animator
from .canvas import Canvas
from .cards import Shoe
from .flags import Flags
from .quality import FrameMeter, Quality
from .round import Action
from .rules import RULES
from .strategy import advise
from .table import CHOICES, Table

FRAME_RATE = 60
# The browser draws more slowly than the desktop, so it stops at fewer pixels. At 2 it loses
# about a third of its frame rate.
WEB_MAX_SCALE = 1.5
FULLSCREEN_KEYS = (pygame.K_f, pygame.K_F11)

KEYS = {
    pygame.K_h: "hit",
    pygame.K_s: "stand",
    pygame.K_d: "double",
    pygame.K_p: "split",
    pygame.K_r: "surrender",
    pygame.K_y: "insure",
    pygame.K_i: "insure",
    pygame.K_n: "decline",
    pygame.K_1: "slot0",
    pygame.K_2: "slot1",
    pygame.K_3: "slot2",
    pygame.K_BACKSPACE: "clear",
    pygame.K_RETURN: "deal",
    pygame.K_KP_ENTER: "deal",
    pygame.K_SPACE: "deal",
    pygame.K_c: "coach",
    pygame.K_m: "mode",
    pygame.K_t: "stats",
    pygame.K_g: "count_check",
    pygame.K_MINUS: "count_minus",
    pygame.K_EQUALS: "count_plus",
    pygame.K_PLUS: "count_plus",
    pygame.K_F1: "help",
    pygame.K_QUESTION: "help",
    pygame.K_ESCAPE: "settings",
}


LEVELS = {"off": 0.0, "low": 0.35, "medium": 0.65, "high": 1.0}  # Of each sound's own volume.
MENU_KEYS = {
    pygame.K_LEFT,
    pygame.K_RIGHT,
    pygame.K_UP,
    pygame.K_DOWN,
    pygame.K_TAB,
    pygame.K_RETURN,
    pygame.K_KP_ENTER,
    pygame.K_SPACE,
}


def _prefers_reduced_motion():
    """Whether the browser says its user would rather not have things move."""
    import platform

    return bool(platform.window.matchMedia("(prefers-reduced-motion: reduce)").matches)


def _browser_layout(wide=True):
    """The layout that suits the page's shape."""
    import platform

    page = platform.window
    return layout.for_shape(page.innerWidth, page.innerHeight, wide)


def _browser_size(wide=True):
    """As many pixels as the page can show of the table, so the browser needn't stretch it."""
    import platform

    page = platform.window
    ratio = page.devicePixelRatio
    width, height = _browser_layout(wide).size
    scale = min(page.innerWidth * ratio / width, page.innerHeight * ratio / height)
    scale = max(1.0, min(scale, WEB_MAX_SCALE))
    return round(width * scale), round(height * scale)


class Game:
    def __init__(self, store=None, rng=None, stacked=(), dev=False, flags=None):
        pygame.init()
        store = store or storage.default_store()
        self.flags = flags or Flags()
        self.flags.adopt(store.load().get("flags"))  # What the player switched in Settings.
        self.quality = Quality(self.flags["adaptive_quality"])
        self.meter = FrameMeter()  # Frame rate and frame time, shown in developer mode.
        self.window, self.fullscreen = None, False
        if sys.platform == "emscripten":
            view.use_layout(_browser_layout(self.flags["wide_layout"]))
            screen = pygame.display.set_mode(_browser_size(self.flags["wide_layout"]))
            pygame.display.set_caption("Blackjack")
        else:  # A window that gets every pixel of a high density screen.
            view.use_layout(layout.STANDARD)  # Until the window's shape is known.
            self.window = pygame.Window("Blackjack", view.SIZE, allow_high_dpi=True, resizable=True)
            self.window.minimum_size = (view.SIZE[0] // 2, view.SIZE[1] // 2)
            screen = self.window.get_surface()
        self.canvas = Canvas(screen, view.SIZE)
        self.layout = view.CURRENT
        self.checked_at = 0.0
        shoe = Shoe(rng or random.Random(), RULES.decks, RULES.penetration, stacked)
        self.table = Table(shoe, store, tables=self.flags["high_stakes"], flags=self.flags)
        self.view = view.View(self.canvas, self.flags["portraits_v2"])
        self.volumes = {"hover": 0.3, "deal": 0.6, "chip": 0.6, "shuffle": 0.6, "win": 0.6}
        self.sounds = {name: assets.sound(name, volume) for name, volume in self.volumes.items()}
        self.animator = Animator(view.SHOE_POS)
        self.follow_system_motion()
        self.set_pace()
        self.menu = False
        self.focus = None  # The button the arrow keys are on, in a menu (accessibility).
        self.said, self.said_key, self.said_bet = "", None, None
        self.confirm_reset = False
        self.dev = dev
        self.note = ""  # The coach's last correction.
        self.mistakes = 0
        self.celebrate = False
        self.hovered = None
        self.running = True

    def table_point(self, position):
        """Where on the table a mouse position is."""
        if self.window:  # Positions are in window points, which may hold several pixels.
            ratio = self.canvas.surface.get_width() / self.window.size[0]
            position = (position[0] * ratio, position[1] * ratio)
        return self.canvas.table_point(position)

    def fit(self, dt=0.0):
        """Draw at the new resolution when the window or the page changes size."""
        if self.window:
            screen = self.window.get_surface()
        else:
            self.checked_at += dt
            if self.checked_at < 0.5:  # Asking the page every frame is wasteful.
                return
            self.checked_at = 0.0
            screen = pygame.display.get_surface()
            size = _browser_size(self.flags["wide_layout"])
            if size != screen.get_size():
                screen = pygame.display.set_mode(size)
        changed = self.set_layout(layout.for_shape(*screen.get_size(), self.flags["wide_layout"]))
        if changed or screen is not self.canvas.surface or screen.get_size() != self.canvas.pixels:
            self.canvas.fit(screen)

    def set_layout(self, chosen):
        """Lay the table out for the window's shape. Returns whether anything changed."""
        if chosen is view.CURRENT:
            return False
        view.use_layout(chosen)
        self.layout = chosen
        self.canvas.size = chosen.size
        self.animator.shoe_pos = view.SHOE_POS
        self.view.new_layout()
        if self.table.round:
            self.sync()  # Cards already on the table go to their new places.
        return True

    def toggle_fullscreen(self):
        if sys.platform == "emscripten":  # The page, which hides the browser's own bars.
            import platform

            document = platform.window.document
            try:
                if document.fullscreenElement:
                    document.exitFullscreen()
                else:
                    document.documentElement.requestFullscreen()
            except Exception as problem:  # Some browsers (iPhones) do not allow it.
                print(f"full screen refused: {problem}", file=sys.stderr)
        elif self.window:
            self.fullscreen = not self.fullscreen
            if self.fullscreen:
                self.window.set_fullscreen(True)  # The desktop's own resolution.
            else:
                self.window.set_windowed()

    def buttons(self, remove=False):
        return view.buttons(self.table, remove, self.menu, self.confirm_reset)

    def button_at(self, pos, remove=False):
        for button in self.buttons(remove):
            if button.enabled and button.rect.collidepoint(pos):
                return button.name
        return None

    def play(self, sound):
        level = LEVELS.get(self.table.sound, 0.0)
        if level:
            self.sounds[sound].set_volume(self.volumes[sound] * level)
            self.sounds[sound].play()

    def press(self, name, remove=False):
        """Press a button by name. Does nothing unless it is on screen and enabled.
        remove is Shift: a chip then comes off the bet."""
        table = self.table
        if name == "deal" and table.broke:
            name = "restart"
        if name == "mode":
            name = "mode_betting" if table.simple else "mode_simple"
        if name == "settings" and self.menu or name in ("stats", "help") and self.menu == name:
            name = "close"
        if name == "help" and not self.flags["how_to_play"]:
            return
        if (
            name
            and name.startswith("count_")
            and not (table.counting and table.count == "practice")
        ):
            return
        # The coach has a key but no button, and the statistics a key from the table.
        shortcut = name in ("coach", "stats", "help") and not self.menu
        if name and name.startswith("count_") and not self.menu:
            shortcut = True  # Their buttons are in the top bar; the keys work from the table.
        if not shortcut and name not in {b.name for b in self.buttons(remove) if b.enabled}:
            return
        confirmed, self.confirm_reset = self.confirm_reset, False
        screen = self.menu
        if name in ("settings", "close"):
            self.menu = name == "settings"
        elif name in ("stats", "features", "help", "rules", "daily"):
            self.menu = name
            if name == "help":
                table.saw_help()
        elif name == "fullscreen":
            self.toggle_fullscreen()
        elif name == "daily_play":
            if table.daily:
                table.leave_daily()  # Playing it again starts from the same shuffle.
            if table.start_daily():
                self.menu, self.note, self.celebrate = False, "", False
        elif name == "daily_leave":
            if table.leave_daily():
                self.menu, self.note, self.celebrate = False, "", False
        elif name.startswith("flag_"):
            flag, value = name.removeprefix("flag_").rsplit("_", 1)
            self.set_flag(flag, value == "1")
        elif name == "clear_record":
            if confirmed:
                table.clear_record()
            else:
                self.confirm_reset = True
        elif name.startswith("set_"):
            self.configure(*name.removeprefix("set_").rsplit("_", 1))
        elif name == "reset":
            if confirmed:
                table.reset_bankroll()
                self.menu = False
            else:
                self.confirm_reset = True
        elif name in ("count_minus", "count_plus"):
            table.adjust_count(1 if name == "count_plus" else -1)
        elif name == "count_check":
            if not self.animator.busy:
                table.check_count(self.running_count())
        elif name == "coach":
            self.configure("coach", CHOICES["coach"].index(not table.coach))
        elif name.startswith("mode_"):
            table.set_mode(name.removeprefix("mode_"))
            self.note, self.celebrate = "", False
        elif name.startswith("chip"):
            chip = int(name.removeprefix("chip")) * 100
            if table.remove_chip(chip) if remove else table.add_chip(chip):
                self.play("chip")
        elif name == "clear":
            table.clear_bet()
        elif name == "restart":
            table.start_over()
        elif name == "deal":
            self.note = ""
            table.deal()
            if table.shuffled:
                self.play("shuffle")
            self.celebrate = table.round.over and table.round.outcome == "win"
        else:
            self.check(Action(name))
            table.act(Action(name))
            self.celebrate = table.round.over and table.round.outcome == "win"
        if self.menu != screen:
            self.focus = None  # A new screen starts with nothing chosen.
        self.sync()

    # Accessibility: the table in words, and the menus by keyboard.

    def announce(self, text):
        """Say it to a screen reader: the page has a live region for it. On the desktop the words
        are only kept."""
        if not text or text == self.said:
            return
        self.said = text
        if sys.platform == "emscripten":
            import platform

            try:
                platform.window.document.getElementById("live").textContent = text
            except Exception:  # A page without the region: nothing to tell.
                pass

    def narrate(self):
        """Announce what changed on the table, once the cards have stopped."""
        table, round_ = self.table, self.table.round
        if not self.flags["accessibility"] or self.animator.busy:
            return
        shape = None
        if round_:
            cards = tuple(len(hand.cards) for hand in round_.hands)
            shape = (round_.phase, round_.active, cards, len(round_.dealer.cards), round_.over)
        key = (self.menu, id(round_), shape)
        if key != self.said_key:
            self.said_key, self.said_bet = key, table.bet
            self.announce(speech.describe(table, self.menu))
        elif table.between_hands and not self.menu and table.bet != self.said_bet:
            self.said_bet = table.bet
            self.announce(speech.bet_words(table))

    def move_focus(self, key):
        """Arrow keys and Tab over the enabled buttons of a menu: left and right go along the
        reading order, up and down to the nearest button in the row above or below."""
        found = [b for b in self.buttons() if b.enabled]
        if not found:
            return
        rows = sorted({b.rect.centery for b in found})
        found.sort(key=lambda b: (rows.index(b.rect.centery), b.rect.centerx))
        names = [b.name for b in found]
        here = names.index(self.focus) if self.focus in names else None
        if here is None:
            chosen = found[0]
        elif key in (pygame.K_RIGHT, pygame.K_TAB):
            step = -1 if key == pygame.K_TAB and pygame.key.get_mods() & pygame.KMOD_SHIFT else 1
            chosen = found[(here + step) % len(found)]
        elif key == pygame.K_LEFT:
            chosen = found[(here - 1) % len(found)]
        else:
            now, row = found[here], rows.index(found[here].rect.centery)
            target = rows[(row + (1 if key == pygame.K_DOWN else -1)) % len(rows)]
            beside = [b for b in found if b.rect.centery == target]
            chosen = min(beside, key=lambda b: abs(b.rect.centerx - now.rect.centerx))
        self.focus = chosen.name
        self.said = ""  # The same words may need saying again.
        label = chosen.label or chosen.name.replace("_", " ")
        self.announce(label)

    def running_count(self):
        """The Hi-Lo count of the cards that have been seen: earlier rounds, and the cards of this
        one that have landed and turned over."""
        return counting.running_count(self.table.count_base, self.table.round, self.animator.seen)

    def set_flag(self, name, on):
        """Switch a feature from Settings, and keep the choice."""
        self.flags.set(name, on)
        self.table.chosen_flags[name] = on
        self.apply_flags()
        self.table.save()

    def apply_flags(self):
        """Make the game follow the flags, which can change while it runs."""
        flags, table = self.flags, self.table
        if flags["adaptive_quality"] != self.quality.enabled:
            self.quality = Quality(flags["adaptive_quality"])
        self.fit()  # A change of layout shows at once.
        table.tables = flags["high_stakes"]
        table.refresh_stakes()
        self.view.use_portraits(flags["portraits_v2"])

    def configure(self, setting, index):
        self.table.configure(setting, CHOICES[setting][int(index)])
        self.set_pace()
        if setting == "coach":
            self.note = ""

    def follow_system_motion(self):
        """Until the player has chosen, reduce motion if the browser's user asked for that. It is
        not saved, so a later change of mind in the system settings is followed too."""
        if sys.platform == "emscripten" and "motion" not in self.table.store.load():
            if _prefers_reduced_motion():
                self.table.motion = "reduced"

    def set_pace(self):
        """Cards move at the chosen speed, or all but at once when motion is reduced."""
        self.animator.pace = REDUCED_PACE if self.table.calm else PACES[self.table.speed]

    def check(self, action):
        """With the coach on, note a move that differs from basic strategy."""
        self.note = ""
        if not self.table.coach:
            return
        best = advise(self.table.round)
        if action is not best:
            self.mistakes += 1
            words = {"decline": "no insurance"}.get(best.value, best.value)
            self.note = f"Basic strategy: {words}  ·  mistakes: {self.mistakes}"

    @staticmethod
    def _point(hand):
        """A pointing hand over things that can be clicked, where the system has one."""
        try:
            pygame.mouse.set_cursor(
                pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW
            )
        except pygame.error:
            pass

    def sync(self):
        round_ = self.table.round
        self.animator.sync(round_, view.layout(round_) if round_ else [], self.table.shuffled)

    def advice(self):
        round_ = self.table.round
        if self.table.coach and round_ and not round_.over:
            return advise(round_).value
        return None

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYDOWN and event.key in FULLSCREEN_KEYS:
            self.toggle_fullscreen()
            return
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            remove = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
            name = self.button_at(self.table_point(event.pos), remove)
        elif (
            event.type == pygame.KEYDOWN
            and self.menu
            and self.flags["accessibility"]
            and event.key in MENU_KEYS
        ):
            remove = False
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                name = self.focus
            else:
                self.move_focus(event.key)
                return
        elif event.type == pygame.KEYDOWN and event.key in KEYS:
            remove = bool(getattr(event, "mod", 0) & pygame.KMOD_SHIFT)
            name = KEYS[event.key]
            if name.startswith("slot"):  # The 1, 2 and 3 keys are the table's three chips.
                name = f"chip{self.table.rules.chips[int(name[4:])] // 100}"
        else:
            return
        if self.animator.busy and not self.menu and name not in ("settings", "stats"):
            self.animator.skip()  # The first click or key only hurries the cards.
        else:
            self.press(name, remove)

    def update(self, dt=0.0):
        self.fit(dt)
        self.quality.update(dt)
        if self.dev:
            self.meter.tick(dt)
        for event in pygame.event.get():
            self.handle(event)
        if self.animator.update(dt):
            self.play("deal")
        if self.celebrate and not self.animator.busy:
            self.celebrate = False
            self.play("win")
        mouse = self.table_point(pygame.mouse.get_pos())
        removing = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        hovered = self.button_at(mouse, removing)
        if hovered != self.hovered:
            if hovered:
                self.play("hover")
            self._point(hovered is not None)
        self.hovered = hovered
        self.narrate()
        self.view.draw(
            self.table,
            self.animator,
            hovered,
            self.advice(),
            self.note,
            dev=self.dev,
            dt=dt,
            mouse=mouse,
            held=pygame.mouse.get_pressed()[0],
            menu=self.menu,
            focus=self.focus if self.menu and self.flags["accessibility"] else None,
            removing=removing,
            confirming=self.confirm_reset,
            quality=self.quality,
            perf=self.meter.reading,
        )
        if self.window:
            self.window.flip()
        else:
            pygame.display.update()

    async def run(self):
        clock = pygame.time.Clock()
        # The browser paces frames itself, through the sleep.
        limit = 0 if sys.platform == "emscripten" else FRAME_RATE
        while self.running:
            self.update(clock.tick(limit) / 1000)
            await asyncio.sleep(0)
        pygame.quit()
