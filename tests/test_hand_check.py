from codenames.hand_check import hand_check_board, hand_check_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES
from codenames.search import search_clues


def test_hand_check_matches_the_written_scores():
    graph = hand_check_graph()
    board = hand_check_board()
    searched = search_clues(graph, board, SEARCH_PENALTIES)
    assert {(clue.word, clue.k): clue.score for clue in searched.legal} == {
        ("pet", 1): 2,
        ("pet", 2): 4,
    }
    assert searched.clue is not None
    assert (searched.clue.word, searched.clue.k, searched.clue.score) == ("pet", 2, 4)
    assert searched.clue.counted_friendly == ("cat", "dog")
    assert searched.clue.touches_assassin is False
    assert all(clue.word != "animal" for clue in searched.legal)

    greedy = search_clues(graph, board, GREEDY_PENALTIES)
    assert {(clue.word, clue.k): clue.score for clue in greedy.legal} == {
        ("animal", 1): 2,
        ("animal", 2): 4,
        ("animal", 3): 6,
        ("pet", 1): 2,
        ("pet", 2): 4,
    }
    assert greedy.clue is not None
    assert (greedy.clue.word, greedy.clue.k, greedy.clue.score) == ("animal", 3, 6)
    assert greedy.clue.touches_assassin
    assert [link.word for link in greedy.clue.links_for("assassin")] == ["snake"]
    assert [link.word for link in greedy.clue.links_for("enemy")] == ["wolf"]
    assert greedy.legal_count == 5
    assert searched.legal_count == 2
    animal_k3 = next(clue for clue in greedy.legal if clue.word == "animal" and clue.k == 3)
    assert animal_k3.counted_friendly == ("cat", "dog", "horse")
