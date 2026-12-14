import pytest

from web.server import turn


def test_public_board_and_reveal():
    board = turn({"seed": 0})
    assert set(board) == {"words", "clue", "k", "defaults", "limits"}
    assert len(board["words"]) == 25
    assert board == turn({"seed": 0, "lang": "en"})
    with pytest.raises(ValueError):
        turn({"seed": 0, "lang": "et"})


def test_penalty_changes_choice_but_preserves_original_turn():
    request = {"seed": 23, "guesses": ["animal", "soup"]}
    original = turn(request)
    changed = turn({**request, "penalties": {"assassin": 0, "neutral": 0, "enemy": 0}})
    assert original["roles"]["sheep"] == "assassin"
    assert original["penalized"]["word"] == "chicken"
    assert changed["penalized"]["word"] == "food"
    for key in ("roles", "targets", "greedy"):
        assert original[key] == changed[key]


@pytest.mark.parametrize("changes", [
    {"seed": -1}, {"seed": True}, {"guesses": []}, {"guesses": ["bear", "bear", "cat"]},
    {"guesses": ["bear", "cat", "missing"]}, {"penalties": {"enemy": 2}},
    {"penalties": {"enemy": 1, "assassin": -1, "neutral": 0}},
])
def test_invalid_turn(changes):
    with pytest.raises(ValueError):
        turn({"seed": 0, "guesses": ["bear", "cat", "pig"], **changes})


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


def test_strategies_share_board_and_preserve_turn():
    base = {"lang": "en", "seed": 1042}
    balanced = turn(base)
    assert (balanced["clue"], balanced["k"]) == ("ocean", 3)
    for strategy in ("greedy", "balanced", "strict"):
        req = dict(base, strategy=strategy)
        board = turn(req)
        assert board["words"] == balanced["words"]
        reveal = turn(dict(req, guesses=list(board["words"][:board["k"]])))
        top = reveal["analyses"][strategy]["top"]
        assert (top[0]["word"], top[0]["k"]) == (board["clue"], board["k"])
        assert len({c["word"] for c in top}) == len(top) == 5
        assert [c["score"] for c in top] == sorted((c["score"] for c in top), reverse=True)
        assert reveal["reverse_words"] <= reveal["full_words"]
        assert reveal["reverse_edges"] < reveal["full_edges"]
        assert reveal["targets"] == top[0]["counted_friendly"]
    assert (board["clue"], board["k"]) != ("ocean", 3)
    with pytest.raises(ValueError):
        turn(dict(base, strategy="unknown"))


@pytest.mark.parametrize("floor", [11, 2])
def test_reverse_reproduces_every_pair(floor):
    from codenames.board import make_board
    from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES
    from codenames.search import search_clues
    from web.server import english_graph, MOST_CONNECTED_TEN

    graph = english_graph(floor)
    for seed in range(20):
        board = make_board(graph, seed, themes=MOST_CONNECTED_TEN, even=False)
        for penalties, strict in [(GREEDY_PENALTIES, False), (SEARCH_PENALTIES, False),
                                  (SEARCH_PENALTIES, True), (GREEDY_PENALTIES, True)]:
            args = dict(strict=strict, weight_cap=5)
            full = search_clues(graph, board, penalties, **args)
            reverse = search_clues(graph, board, penalties, reverse=True, **args)
            assert full.legal == reverse.legal
            assert full.clue == reverse.clue
            if strict:
                for clue in reverse.legal:
                    danger = max((x.weight for x in clue.links if x.role != "friendly"), default=0)
                    assert all(x.weight > danger for x in clue.links if x.word in clue.counted_friendly)


def test_vocabulary_changes_clue_without_redealing():
    base = dict(lang="en", seed=1056)
    standard = turn(base)
    assert standard == turn(dict(base, floor=2, links=2, pool=100))
    expanded = turn(dict(base, floor=1))
    assert standard["words"] == expanded["words"]
    assert standard["clue"] == "eye"
    assert expanded["clue"] == "dairy"
    assert turn(dict(base, floor=11))["words"] == expanded["words"]
    custom = dict(base, floor=1.5, links=3, pool=140)
    board = turn(custom)
    assert board["words"] != standard["words"]
    assert len(set(board["words"])) == 25
    reveal = turn(dict(custom, guesses=list(board["words"][:board["k"]])))
    from web.server import english_graph
    assert reveal["full_words"] == len(english_graph(1.5, 3).words()) - 25
    assert reveal["penalized"]["word"] == board["clue"]
    assert turn(dict(base, pool=70))["words"] != standard["words"]


@pytest.mark.parametrize("changes", [{"floor": 0.9}, {"floor": 12}, {"floor": True},
                                     {"links": 1}, {"links": 6}, {"links": 2.5},
                                     {"pool": 80}, {"pool": "140"}])
def test_invalid_english_vocabulary(changes):
    with pytest.raises(ValueError):
        turn(dict(seed=0, lang="en", **changes))


@pytest.mark.parametrize("floor,links", [(1, 2), (2, 2), (2.001, 2), (1.5, 3), (2, 4), (1, 5), (11, 2)])
def test_vocabulary_preview_matches_admission_rule(floor, links):
    from web.server import BASE, FULL, HISTOGRAMS, english_graph

    expected = set(BASE) | {w for w in FULL.words()
                            if sum(e.weight >= floor for e in FULL.neighbors(w)) >= links}
    assert set(english_graph(floor, links).words()) == expected
    assert len(expected) == len(BASE) + sum(n for w, n in HISTOGRAMS[links] if w >= floor)
