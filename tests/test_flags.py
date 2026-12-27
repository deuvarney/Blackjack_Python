import pytest

from blackjack import devmode
from blackjack.flags import FLAGS, Flags


def test_flags_start_at_their_defaults():
    flags = Flags()
    for name, flag in FLAGS.items():
        assert flags[name] is flag.default


def test_a_flag_is_switched_on_and_off_by_name():
    assert Flags(["high_stakes"])["high_stakes"]
    assert not Flags(["-portraits_v2"])["portraits_v2"]
    assert not Flags(["no-portraits_v2"])["portraits_v2"]
    assert not Flags(["no_portraits_v2"])["portraits_v2"]


def test_hyphens_and_underscores_mean_the_same():
    assert Flags(["high-stakes"])["high_stakes"]


def test_the_last_mention_wins():
    assert not Flags.parse("high_stakes,-high_stakes")["high_stakes"]
    assert Flags.parse("-high_stakes,high_stakes")["high_stakes"]


def test_unknown_flags_are_kept_for_a_warning_and_change_nothing():
    flags = Flags.parse("hgh_stakes, ,-,high_stakes")
    assert flags.unknown == ["hgh_stakes"]
    assert flags["high_stakes"]


def test_asking_for_a_flag_that_does_not_exist_is_an_error():
    with pytest.raises(KeyError):
        Flags()["not_a_flag"]


def test_flags_come_from_the_command_line_and_the_address():
    assert devmode.from_args(["--flags", "high_stakes"]).flags == "high_stakes"
    assert (
        devmode.from_query("?flags=high_stakes,-portraits_v2").flags == "high_stakes,-portraits_v2"
    )
    assert devmode.from_args([]).flags == ""
    assert devmode.from_query("").flags == ""


def test_flags_alone_do_not_turn_developer_mode_on():
    assert not devmode.from_args(["--flags", "high_stakes"]).on
    assert not devmode.from_query("?flags=high_stakes").on


def test_every_flag_names_its_issue_and_says_what_it_does():
    for name, flag in FLAGS.items():
        assert flag.summary and flag.issue > 0, name


def test_the_readme_lists_every_flag_with_its_default():
    from pathlib import Path

    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text()
    for name, flag in FLAGS.items():
        row = next((line for line in readme.splitlines() if line.startswith(f"| `{name}`")), None)
        assert row, f"{name} is not in the README's table"
        assert ("| on |" if flag.default else "| off |") in row
        assert f"#{flag.issue}" in row


def test_main_reads_flags_from_the_environment_and_the_address_wins(monkeypatch):
    import sys

    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "src"))
    import main

    monkeypatch.setenv("BLACKJACK_FLAGS", "high_stakes,-portraits_v2")
    game = main.create_game(devmode.from_query("?flags=portraits_v2"))
    assert game.flags["high_stakes"] and game.flags["portraits_v2"]
