from collections import Counter

import pytest

from codenames.board import ASSASSIN, BOARD_SIZE, ENEMY, FRIENDLY, NEUTRAL, ROLE_COUNTS, make_board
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
    from codenames.graph import Node, WordGraph

    graph = WordGraph([Node("ainus", "teema", "n", "", "")], [])
    with pytest.raises(ValueError):
        make_board(graph, seed=0)
