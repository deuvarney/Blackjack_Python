from blackjack import quality
from blackjack.quality import BOTTOM, TOP, FrameMeter, Quality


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


def test_the_frame_meter_waits_for_a_full_window_then_reports_rate_and_time():
    meter = FrameMeter()
    assert meter.reading is None
    for _ in range(20):
        assert not meter.tick(1 / 60)
    assert meter.reading is None
    for _ in range(11):
        meter.tick(1 / 60)
    assert meter.reading == "60.0 fps  ·  16.7 ms"


def test_the_frame_meter_reports_slow_frames():
    meter = FrameMeter()
    for _ in range(30):
        meter.tick(1 / 20)
    assert meter.reading == "20.0 fps  ·  50.0 ms"


def test_a_stall_restarts_the_frame_meter_instead_of_counting_as_a_slow_frame():
    meter = FrameMeter()
    for _ in range(20):
        meter.tick(1 / 60)
    meter.tick(2.0)  # The tab was away.
    for _ in range(60):
        meter.tick(1 / 60)
    assert meter.reading == "60.0 fps  ·  16.7 ms"


def test_the_frame_meter_ignores_frames_with_no_time_passing():
    meter = FrameMeter()
    for _ in range(100):
        assert not meter.tick(0.0)
    assert meter.reading is None
