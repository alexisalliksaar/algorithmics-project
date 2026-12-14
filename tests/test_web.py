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


def test_english_turn_and_cap():
    board = turn({"seed": 0, "lang": "en"})
    assert board["clue"] == "animal" and board["k"] == 3
    assert len(set(board["words"])) == 25
    reveal = turn({"seed": 0, "lang": "en", "guesses": ["bear", "cat", "pig"]})
    assert reveal["penalized"]["friendly_sum"] == 15
    assert reveal["penalized"]["enemy_penalty"] == pytest.approx(0.448)
    assert reveal["targets"] == ("bear", "cat", "pig")


def test_english_greedy_can_be_ineligible():
    request = {"seed": 34, "lang": "en"}
    board = turn(request)
    request["guesses"] = list(board["words"][:board["k"]])
    result = turn(request)
    assert result["greedy_adjusted"] is None
    zero = turn({**request, "penalties": dict.fromkeys(board["defaults"], 0)})
    assert zero["greedy"] == zero["penalized"]
    assert result["targets"] == zero["targets"]


def test_language_validation():
    with pytest.raises(ValueError):
        turn({"lang": "fr", "seed": 0})
    with pytest.raises(ValueError):
        turn({"lang": "en", "seed": 0, "guesses": ["nina", "kõrv", "lehm"]})
