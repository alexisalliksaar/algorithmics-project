from collections import Counter

from codenames.board import BOARD_SIZE, ROLE_COUNTS, make_board
from codenames.build_graph import load_lexicon, validate_play_graph
from codenames.experiment import run_experiment
from codenames.graph import default_lexicon_path, load_graph


def test_play_graph_is_playable_and_the_experiment_is_stable():
    graph = load_graph()
    validate_play_graph(graph)
    lexicon = {lexeme.lemma for lexeme in load_lexicon(default_lexicon_path())}
    words = set(graph.words())
    assert lexicon <= words
    assert all(graph.node(word).in_lexicon for word in lexicon)
    assert any(not graph.node(word).in_lexicon for word in words)
    assert all(graph.neighbors(word) for word in graph.words())

    board = make_board(graph, seed=0)
    assert len(board.words) == BOARD_SIZE
    assert set(board.words) <= lexicon
    assert Counter(board.roles.values()) == Counter(ROLE_COUNTS)
    lexicon_themes = {graph.theme_of(word) for word in lexicon}
    theme_counts = Counter(graph.theme_of(word) for word in board.words)
    assert set(theme_counts) == lexicon_themes
    assert all(count in (1, 2) for count in theme_counts.values())

    report = run_experiment(graph, seeds=range(20))
    assert len(report.turns) == 20
    assert report.searched_covers_at_least_two == sum(turn.searched_friendly >= 2 for turn in report.turns)
    again = run_experiment(graph, seeds=range(20))
    assert [(turn.searched_clue, turn.greedy_clue) for turn in again.turns] == [
        (turn.searched_clue, turn.greedy_clue) for turn in report.turns
    ]
