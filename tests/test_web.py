import pytest

from web.server import turn


def test_public_board_and_reveal():
    board = turn({"seed": 0})
    assert set(board) == {"words", "clue", "k", "defaults", "limits"}
    assert len(board["words"]) == 25
    reveal = turn({"seed": 0, "guesses": ["nina", "kõrv"]})
    assert set(reveal["targets"]) == {"nina", "kõrv"}
    assert reveal["greedy"]["score"] == 5
    assert reveal["greedy_adjusted"] == reveal["penalized"]["score"] == 4


def test_penalty_changes_choice_but_preserves_original_turn():
    request = {"seed": 904, "guesses": ["buss"]}
    original = turn(request)
    changed = turn({**request, "penalties": {"assassin": 0, "neutral": 1, "enemy": 2}})
    assert original["roles"]["buss"] == "assassin"
    assert original["penalized"]["word"] == "giid"
    assert changed["penalized"]["word"] == "pilet"
    for key in ("roles", "targets", "greedy"):
        assert original[key] == changed[key]


@pytest.mark.parametrize("changes", [
    {"seed": -1}, {"seed": True}, {"guesses": []}, {"guesses": ["nina", "nina"]},
    {"guesses": ["nina", "missing"]}, {"penalties": {"enemy": 2}},
    {"penalties": {"enemy": 1, "assassin": -1, "neutral": 0}},
])
def test_invalid_turn(changes):
    with pytest.raises(ValueError):
        turn({"seed": 0, "guesses": ["nina", "kõrv"], **changes})
