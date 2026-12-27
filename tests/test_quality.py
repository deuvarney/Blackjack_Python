from blackjack import quality
from blackjack.quality import BOTTOM, TOP, Quality


def run(q, seconds, frame):
    for _ in range(round(seconds / frame)):
        q.update(frame)


def test_quality_starts_at_the_top_and_stays_there_while_frames_are_on_time():
    q = Quality()
    run(q, 60, 1 / 60)
    assert q.level == TOP and q.lights and q.face_rate == 30


def test_slow_frames_lower_quality_a_step_at_a_time():
    q = Quality()
    run(q, 5, 1 / 20)
    assert q.level == 1 and not q.lights and q.face_rate == 20
    run(q, 5, 1 / 20)
    assert q.level == BOTTOM and q.face_rate == 12
    run(q, 30, 1 / 20)
    assert q.level == BOTTOM  # And no lower.


def test_a_short_hitch_does_not_lower_it():
    q = Quality()
    run(q, 1, 1 / 15)
    run(q, 10, 1 / 60)
    assert q.level == TOP


def test_a_stall_is_ignored_because_it_is_the_tab_being_away():
    q = Quality()
    for _ in range(100):
        q.update(2.0)
    assert q.level == TOP


def test_quality_comes_back_after_a_long_easy_run():
    q = Quality()
    run(q, 4, 1 / 20)
    assert q.level == 1
    run(q, quality.RAISE_AFTER - 5, 1 / 60)
    assert q.level == 1
    run(q, 10, 1 / 60)
    assert q.level == TOP


def test_a_rise_that_stutters_again_is_not_tried_twice():
    q = Quality()
    run(q, 4, 1 / 20)
    run(q, quality.RAISE_AFTER + 1, 1 / 60)
    assert q.level == TOP
    run(q, 5, 1 / 20)  # Too much, straight away.
    assert q.level == 1 and q.ceiling == 1
    run(q, quality.RAISE_AFTER * 3, 1 / 60)
    assert q.level == 1


def test_switched_off_it_never_changes():
    q = Quality(enabled=False)
    run(q, 30, 1 / 10)
    assert q.level == TOP
