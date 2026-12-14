from collections import Counter

import pytest

from codenames.board import ASSASSIN, BOARD_SIZE, ENEMY, FRIENDLY, NEUTRAL, ROLE_COUNTS, make_board
from codenames.graph import Node, WordGraph
from tests.factories import theme_graph


def test_role_counts_and_seed_replay():
    graph = theme_graph()
    board = make_board(graph, seed=5)
    assert len(board.words) == BOARD_SIZE
    assert len(set(board.words)) == BOARD_SIZE
    assert Counter(board.roles.values()) == Counter(ROLE_COUNTS)
    assert make_board(graph, seed=5) == board
    other = make_board(graph, seed=6)
    assert (other.words, dict(other.roles)) != (board.words, dict(board.roles))


def test_stratified_sample_takes_one_or_two_words_per_theme():
    graph = theme_graph()
    board = make_board(graph, seed=2)
    counts = Counter(graph.theme_of(word) for word in board.words)
    assert set(counts) == set(graph.themes())
    assert all(count in (1, 2) for count in counts.values())
    assert sum(1 for count in counts.values() if count == 2) == 10
    assert board.words_with_role(FRIENDLY)
    assert board.words_with_role(ENEMY)
    assert board.words_with_role(NEUTRAL)
    assert len(board.words_with_role(ASSASSIN)) == 1


def test_theme_subset_uses_seven_themes_and_replays():
    graph = theme_graph()
    board = make_board(graph, seed=3, theme_count=7)
    counts = Counter(graph.theme_of(word) for word in board.words)
    assert len(board.words) == BOARD_SIZE
    assert len(counts) == 7
    assert max(counts.values()) - min(counts.values()) <= 1
    assert Counter(board.roles.values()) == Counter(ROLE_COUNTS)
    assert make_board(graph, seed=3, theme_count=7) == board
    full = make_board(graph, seed=3)
    assert len({graph.theme_of(word) for word in full.words}) == len(graph.themes())


def test_board_requires_25_words():
    graph = WordGraph([Node("ainus", "teema", "n", "", "")], [])
    with pytest.raises(ValueError):
        make_board(graph, seed=0)


def test_uniform_draw_can_omit_a_theme_and_replays():
    nodes = [Node(f"w{i:02d}", f"t{i:02d}", "n", "", "") for i in range(30)]
    graph = WordGraph(nodes, [])
    themes = [f"t{i:02d}" for i in range(30)]
    board = make_board(graph, seed=1, themes=themes, even=False)
    present = {graph.theme_of(word) for word in board.words}
    assert len(board.words) == BOARD_SIZE
    assert len(set(board.words)) == BOARD_SIZE
    assert present < set(themes)
    assert Counter(board.roles.values()) == Counter(ROLE_COUNTS)
    assert make_board(graph, seed=1, themes=themes, even=False) == board


def test_explicit_themes_stay_inside_the_list():
    graph = theme_graph()
    themes = [f"teema{index:02d}" for index in range(7)]
    even = make_board(graph, seed=2, themes=themes, even=True)
    counts = Counter(graph.theme_of(word) for word in even.words)
    assert set(counts) == set(themes)
    assert max(counts.values()) - min(counts.values()) <= 1
    random_board = make_board(graph, seed=2, themes=themes, even=False)
    assert {graph.theme_of(word) for word in random_board.words} <= set(themes)
    assert make_board(graph, seed=2, themes=themes, even=False) == random_board
