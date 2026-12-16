import pytest

from web.server import turn


def test_public_board_and_reveal():
    board = turn({"seed": 0})
    assert set(board) == {"words", "clue", "k", "factors"}
    assert len(board["words"]) == 25
    assert board == turn({"seed": 0, "lang": "en"})
    with pytest.raises(ValueError):
        turn({"seed": 0, "lang": "et"})


def test_penalty_changes_choice_but_preserves_original_turn():
    request = {"seed": 23, "guesses": ["animal", "soup"]}
    original = turn(request)
    changed = turn({**request, "factor": 0.0625})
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
    for factor in board["factors"]:
        scaled = turn(dict(request, factor=factor))
        assert scaled["greedy"] == result["greedy"]
        assert scaled["greedy_adjusted"] is None
        assert result["targets"] == scaled["targets"]


def test_language_validation():
    with pytest.raises(ValueError):
        turn({"lang": "fr", "seed": 0})
    with pytest.raises(ValueError):
        turn({"lang": "en", "seed": 0, "guesses": ["nina", "kõrv", "lehm"]})


def test_strategies_share_board_and_preserve_turn():
    base = {"lang": "en", "seed": 1042}
    searched = turn(base)
    assert (searched["clue"], searched["k"]) == ("ocean", 3)
    for strategy in ("greedy", "searched"):
        req = dict(base, strategy=strategy)
        board = turn(req)
        assert board["words"] == searched["words"]
        reveal = turn(dict(req, guesses=list(board["words"][:board["k"]])))
        top = reveal["analyses"][strategy]["top"]
        assert (top[0]["word"], top[0]["k"]) == (board["clue"], board["k"])
        assert len({c["word"] for c in top}) == len(top) == 5
        assert [c["score"] for c in top] == sorted((c["score"] for c in top), reverse=True)
        assert set(reveal["analyses"]) == {"greedy", "searched"}
        assert "reverse_words" not in reveal
        assert reveal["targets"] == top[0]["counted_friendly"]
    for obsolete in [dict(strategy="strict"), dict(two_hop=True), dict(reverse=True),
                     dict(factor=0), dict(factor=0.3), dict(factor=True)]:
        with pytest.raises(ValueError):
            turn(dict(base, **obsolete))
    with pytest.raises(ValueError):
        turn(dict(base, strategy="unknown"))


@pytest.mark.parametrize("floor", [11, 2])
def test_match_exclusions_only_remove_unavailable_clues(floor):
    from codenames.board import make_board
    from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES, WEIGHT_CAP
    from codenames.search import search_clues
    from web.server import english_graph, MOST_CONNECTED_TEN

    graph = english_graph(floor)
    for seed in range(20):
        board = make_board(graph, seed, themes=MOST_CONNECTED_TEN, even=False)
        for penalties in (GREEDY_PENALTIES, SEARCH_PENALTIES):
            original = search_clues(graph, board, penalties, WEIGHT_CAP)
            used = frozenset([original.clue.word])
            remaining = search_clues(graph, board, penalties, WEIGHT_CAP, excluded=used)
            assert remaining.legal == tuple(c for c in original.legal if c.word not in used)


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


def test_solo_turn_bonus_and_review():
    def play(moves, **kwargs):
        return turn(dict(seed=0, moves=moves, **kwargs))

    first = play([])
    assert "roles" not in first and not first["revealed"]
    assert first["clue"] == "animal"
    with pytest.raises(ValueError):
        play([], review=0)
    hits = ["bear", "cat", "pig"]
    partial = play(hits)
    assert len(partial["rounds"]) == 1
    assert set(partial["revealed"]) == set(hits)
    passed = play(hits + [None])
    assert len(passed["rounds"]) == 2
    assert passed["clue"] != "animal"
    assert passed["revealed"][passed["rounds"][0]["rival"]] == "enemy"
    roles = turn(dict(seed=0, guesses=hits))["roles"]
    rest = [w for w, role in roles.items() if role == "friendly" and w not in hits]
    bonus = play(hits + rest[:1])
    assert len(bonus["rounds"]) == 2
    assert len(bonus["rounds"][0]["picks"]) == 4
    won = play(hits + rest)
    assert won["outcome"] == "win" and won["roles"] == roles
    review = play(hits + rest, review=1)
    assert review["penalized"]["word"] == won["rounds"][1]["clue"]
    assert not set(hits).intersection(review["roles"])
    assert all(c["word"] not in {*roles, "animal"} for a in review["analyses"].values()
               for c in a["top"])


def test_solo_misses_and_terminal_states():
    roles = turn(dict(seed=23, guesses=["animal", "soup"]))["roles"]
    enemy = next(w for w in roles if roles[w] == "enemy")
    neutral = next(w for w in roles if roles[w] == "neutral")
    for word, points in [(enemy, 2), (neutral, 1)]:
        state = turn(dict(seed=23, moves=[word]))
        assert len(state["rounds"]) == 2
        assert list(state["revealed"].values()).count("enemy") == points
    assert turn(dict(seed=23, moves=["sheep"]))["outcome"] == "assassin"
    assert turn(dict(seed=23, moves=[None]*8))["outcome"] == "rival"
    for moves in ([None]*9, ["sheep", None], [neutral, neutral], ["missing"], [1], {}):
        with pytest.raises(ValueError):
            turn(dict(seed=23, moves=moves))


def test_solo_isolated_target_has_no_invented_hint():
    from codenames.board import Board
    from web.match import replay

    deal = Board(("pear",), {"pear": "friendly"}, 0)
    state, _ = replay(deal, [], lambda *args: None)
    assert state["k"] == 0
    assert state["clue"] == "No clue"


def test_web_matches_experiment_notebook():
    from codenames.experiment import MOST_CONNECTED_TEN, run_experiment
    from codenames.graph import load_graph
    from codenames.score import WEIGHT_CAP

    report = run_experiment(load_graph(), seeds=range(23, 43), weight_cap=WEIGHT_CAP,
                            themes=MOST_CONNECTED_TEN, even=False)
    for row in report.turns:
        for name in ("greedy", "searched"):
            game = turn(dict(seed=row.seed, strategy=name))
            assert game["clue"] == getattr(row, name + "_clue")
            assert game["k"] == getattr(row, name + "_k")


def test_web_uses_smaller_count_on_equal_scores():
    board = turn(dict(seed=204))
    assert (board["clue"], board["k"]) == ("blow", 1)
    reveal = turn(dict(seed=204, guesses=[board["words"][0]]))
    first, second = reveal["analyses"]["searched"]["top"][:2]
    assert first["score"] == second["score"] and first["k"] < second["k"]
