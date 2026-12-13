from codenames.hand_check import hand_check_board, hand_check_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES
from codenames.search import search_clues


def test_hand_check_matches_the_written_scores():
    graph = hand_check_graph()
    board = hand_check_board()
    searched = search_clues(graph, board, SEARCH_PENALTIES)
    assert {(clue.word, clue.k): clue.score for clue in searched.legal} == {
        ("loom", 1): -10,
        ("loom", 2): -8,
        ("loom", 3): -6,
        ("lemmikloom", 1): 2,
        ("lemmikloom", 2): 4,
    }
    assert searched.clue is not None
    assert (searched.clue.word, searched.clue.k, searched.clue.score) == ("lemmikloom", 2, 4)
    assert searched.clue.counted_friendly == ("kass", "koer")
    assert searched.clue.touches_assassin is False

    loom_k3 = next(clue for clue in searched.legal if clue.word == "loom" and clue.k == 3)
    assert loom_k3.counted_friendly == ("hobune", "kass", "koer")
    assert loom_k3.arithmetic() == "6 - 10 - 2 - 0 = -6"

    greedy = search_clues(graph, board, GREEDY_PENALTIES)
    assert {(clue.word, clue.k): clue.score for clue in greedy.legal} == {
        ("loom", 1): 2,
        ("loom", 2): 4,
        ("loom", 3): 6,
        ("lemmikloom", 1): 2,
        ("lemmikloom", 2): 4,
    }
    assert greedy.clue is not None
    assert (greedy.clue.word, greedy.clue.k, greedy.clue.score) == ("loom", 3, 6)
    assert greedy.clue.touches_assassin
    assert [link.word for link in greedy.clue.links_for("assassin")] == ["madu"]
    assert [link.word for link in greedy.clue.links_for("enemy")] == ["hunt"]
    assert greedy.legal_count == searched.legal_count == 5
