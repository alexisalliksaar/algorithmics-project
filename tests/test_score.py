from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, Board
from codenames.graph import Edge, Node, WordGraph
from codenames.score import (
    ASSASSIN_FACTOR,
    ASSOCIATIVE_WEIGHT,
    ENEMY_FACTOR,
    GREEDY_PENALTIES,
    NEUTRAL_FACTOR,
    SEARCH_PENALTIES,
    SYNONYM_WEIGHT,
    TAXONOMIC_WEIGHT,
    estonian_key,
    penalties_for,
    relation_weight,
)
from codenames.search import search_clues


def test_penalty_factors_have_the_required_order():
    assert (NEUTRAL_FACTOR, ENEMY_FACTOR, ASSASSIN_FACTOR) == (1, 2, 10)
    assert SEARCH_PENALTIES == penalties_for()
    assert GREEDY_PENALTIES == type(GREEDY_PENALTIES)(0, 0, 0)


def test_relation_weights():
    assert relation_weight("synonym") == SYNONYM_WEIGHT
    assert relation_weight("hypernym") == TAXONOMIC_WEIGHT
    assert relation_weight("has_hyperonym") == TAXONOMIC_WEIGHT
    assert relation_weight("has_xpos_hyponym") == TAXONOMIC_WEIGHT
    assert relation_weight("mero_part") == TAXONOMIC_WEIGHT
    assert relation_weight("has_holo_member") == TAXONOMIC_WEIGHT
    assert relation_weight("involved_agent") == ASSOCIATIVE_WEIGHT
    assert relation_weight("causes") == ASSOCIATIVE_WEIGHT
    assert relation_weight("is_caused_by") == ASSOCIATIVE_WEIGHT
    assert relation_weight("fuzzynym") == ASSOCIATIVE_WEIGHT
    assert relation_weight("be_in_state") == ASSOCIATIVE_WEIGHT
    assert relation_weight("state_of") == ASSOCIATIVE_WEIGHT
    assert relation_weight("antonym") is None
    assert relation_weight("instance_hyponym") is None
    assert relation_weight("belongs_to_class") is None
    assert relation_weight("similar") is None


def test_a_heavier_enemy_edge_costs_more():
    nodes = [Node(word, "theme", "n", "", "") for word in ("light", "heavy", "friend", "foe")]
    edges = [
        Edge("light", "friend", 4, "RelatedTo"),
        Edge("light", "foe", 1, "RelatedTo"),
        Edge("heavy", "friend", 4, "RelatedTo"),
        Edge("heavy", "foe", 3, "RelatedTo"),
    ]
    roles = {"friend": FRIENDLY, "foe": ENEMY}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    result = search_clues(WordGraph(nodes, edges), board)
    assert result.clue is not None
    assert result.clue.word == "light"
    scores = {(clue.word, clue.k): clue.score for clue in result.legal}
    assert scores[("light", 1)] == 4 - ENEMY_FACTOR * 1
    assert scores[("heavy", 1)] == 4 - ENEMY_FACTOR * 3


def test_estonian_alphabet_order():
    assert sorted(["tamm", "žett", "šokk", "saabas", "zebra"], key=estonian_key) == [
        "saabas",
        "šokk",
        "zebra",
        "žett",
        "tamm",
    ]
    assert sorted(["üks", "õun", "äri", "ölg"], key=estonian_key) == ["õun", "äri", "ölg", "üks"]


def test_assassin_penalty_beats_a_perfect_friendly_sum():
    graph, board = _two_clue_board()
    result = search_clues(graph, board, SEARCH_PENALTIES)
    assert result.clue is not None
    assert (result.clue.word, result.clue.k, result.clue.score) == ("üksik", 1, 2)
    by_pair = {(clue.word, clue.k): clue.score for clue in result.legal}
    assert ("katab", 1) not in by_pair
    assert ("katab", 3) not in by_pair
    assert by_pair[("ohutu", 2)] == 2
    assert ("üksik", 2) not in by_pair
    assert ("üksik", 3) not in by_pair


def test_weight_cap_limits_one_edge_in_the_sum_and_the_penalty():
    nodes = [Node(word, "theme", "n", "", "") for word in ("one", "many", "a", "b", "c")]
    edges = [
        Edge("one", "a", 22.891, "RelatedTo"),
        Edge("many", "a", 4, "RelatedTo"),
        Edge("many", "b", 4, "RelatedTo"),
        Edge("many", "c", 4, "RelatedTo"),
    ]
    roles = {"a": FRIENDLY, "b": FRIENDLY, "c": FRIENDLY}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    graph = WordGraph(nodes, edges)
    open_search = search_clues(graph, board)
    assert open_search.clue is not None
    assert (open_search.clue.word, open_search.clue.k) == ("one", 1)
    capped = search_clues(graph, board, weight_cap=5)
    assert capped.clue is not None
    assert (capped.clue.word, capped.clue.k, capped.clue.friendly_sum) == ("many", 3, 12)
    capped_scores = {(clue.word, clue.k): clue.score for clue in capped.legal}
    assert capped_scores[("one", 1)] == 5

    risk_nodes = [Node(word, "theme", "n", "", "") for word in ("risk", "friend", "foe")]
    risk_edges = [
        Edge("risk", "friend", 13, "RelatedTo"),
        Edge("risk", "foe", 12, "RelatedTo"),
    ]
    risk_roles = {"friend": FRIENDLY, "foe": ENEMY}
    risk_board = Board(words=tuple(risk_roles), roles=risk_roles, seed=0)
    risk = WordGraph(risk_nodes, risk_edges)
    open_risk = search_clues(risk, risk_board)
    capped_risk = search_clues(risk, risk_board, weight_cap=5)
    assert open_risk.clue is not None and capped_risk.clue is not None
    assert open_risk.clue.score == 13 - ENEMY_FACTOR * 12
    assert capped_risk.clue.score == 5 - ENEMY_FACTOR * 5


def test_a_friendly_weaker_than_the_enemy_is_left_out_of_k():
    nodes = [Node(word, "theme", "n", "", "") for word in ("clue", "strong", "mid", "weak", "foe")]
    edges = [
        Edge("clue", "strong", 3, "RelatedTo"),
        Edge("clue", "mid", 2, "RelatedTo"),
        Edge("clue", "weak", 0.5, "RelatedTo"),
        Edge("clue", "foe", 1, "RelatedTo"),
    ]
    roles = {"strong": FRIENDLY, "mid": FRIENDLY, "weak": FRIENDLY, "foe": ENEMY}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    result = search_clues(WordGraph(nodes, edges), board)
    assert result.clue is not None
    assert (result.clue.word, result.clue.k) == ("clue", 2)
    assert result.clue.counted_friendly == ("strong", "mid")
    assert ("clue", 3) not in {(clue.word, clue.k) for clue in result.legal}
    greedy = search_clues(WordGraph(nodes, edges), board, GREEDY_PENALTIES)
    assert greedy.clue is not None
    assert (greedy.clue.word, greedy.clue.k) == ("clue", 3)


def test_smaller_k_wins_a_score_tie():
    nodes = [
        Node("mets", "loodus", "n", "", ""),
        Node("puu", "loodus", "n", "", ""),
        Node("f1", "loodus", "n", "", ""),
        Node("f2", "loodus", "n", "", ""),
        Node("f3", "loodus", "n", "", ""),
        Node("f4", "loodus", "n", "", ""),
        Node("f5", "loodus", "n", "", ""),
    ]
    edges = [
        Edge("mets", "f1", 2, "hypernym"),
        Edge("mets", "f2", 2, "hypernym"),
        Edge("puu", "f3", 2, "hypernym"),
        Edge("puu", "f4", 1, "fuzzynym"),
        Edge("puu", "f5", 1, "fuzzynym"),
    ]
    graph = WordGraph(nodes, edges)
    roles = {word: FRIENDLY for word in ("f1", "f2", "f3", "f4", "f5")}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    result = search_clues(graph, board)
    assert result.clue is not None
    assert (result.clue.word, result.clue.k, result.clue.score) == ("mets", 2, 4)
    scores = {(clue.word, clue.k): clue.score for clue in result.legal}
    assert scores[("puu", 3)] == 4
    assert scores[("puu", 2)] == 3


def test_alphabetical_clue_wins_the_next_tie():
    nodes = [Node(word, "toit", "n", "", "") for word in ("apelsin", "banaan", "f1", "f2", "f3", "f4")]
    edges = [
        Edge("apelsin", "f1", 2, "hypernym"),
        Edge("apelsin", "f2", 2, "hypernym"),
        Edge("banaan", "f3", 2, "hypernym"),
        Edge("banaan", "f4", 2, "hypernym"),
    ]
    graph = WordGraph(nodes, edges)
    roles = {word: FRIENDLY for word in ("f1", "f2", "f3", "f4")}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    result = search_clues(graph, board)
    assert result.clue is not None
    assert (result.clue.word, result.clue.k) == ("apelsin", 2)


def test_a_friendly_below_three_times_the_assassin_is_left_out_of_k():
    nodes = [Node(word, "theme", "n", "", "") for word in ("clue", "strong", "mid", "weak", "killer")]
    edges = [
        Edge("clue", "strong", 6, "RelatedTo"),
        Edge("clue", "mid", 4, "RelatedTo"),
        Edge("clue", "weak", 2, "RelatedTo"),
        Edge("clue", "killer", 2, "RelatedTo"),
    ]
    roles = {"strong": FRIENDLY, "mid": FRIENDLY, "weak": FRIENDLY, "killer": ASSASSIN}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    result = search_clues(WordGraph(nodes, edges), board)
    assert result.clue is not None
    assert (result.clue.word, result.clue.k) == ("clue", 1)
    assert result.clue.counted_friendly == ("strong",)
    pairs = {(clue.word, clue.k) for clue in result.legal}
    assert ("clue", 2) not in pairs
    assert ("clue", 3) not in pairs
    greedy = search_clues(WordGraph(nodes, edges), board, GREEDY_PENALTIES)
    assert greedy.clue is not None
    assert (greedy.clue.word, greedy.clue.k) == ("clue", 3)


def test_assassin_factor_can_change_the_winner():
    nodes = [Node(word, "theme", "n", "", "") for word in ("katab", "ohutu", "a1", "a2", "a3", "b1", "x")]
    edges = [
        Edge("katab", "a1", 6, "synonym"),
        Edge("katab", "a2", 6, "synonym"),
        Edge("katab", "a3", 6, "synonym"),
        Edge("katab", "x", 2, "hypernym"),
        Edge("ohutu", "b1", 10, "fuzzynym"),
    ]
    roles = {"a1": FRIENDLY, "a2": FRIENDLY, "a3": FRIENDLY, "b1": FRIENDLY, "x": ASSASSIN}
    board = Board(words=tuple(roles), roles=roles, seed=0)
    graph = WordGraph(nodes, edges)
    low = search_clues(graph, board, penalties_for(1))
    high = search_clues(graph, board, penalties_for(ASSASSIN_FACTOR))
    assert low.clue is not None and low.clue.word == "katab"
    assert high.clue is not None and high.clue.word == "ohutu"


def test_greedy_still_reports_the_assassin():
    graph, board = _two_clue_board()
    greedy = search_clues(graph, board, GREEDY_PENALTIES)
    assert greedy.clue is not None
    assert greedy.clue.word == "katab"
    assert greedy.clue.k == 3
    assert greedy.clue.score == 9
    assert greedy.clue.touches_assassin
    assert greedy.clue.links_for(ASSASSIN)[0].word == "x"


def _two_clue_board():
    friendly = ("a1", "a2", "a3", "b1", "b2")
    nodes = [Node(word, "teema", "n", "", "") for word in ("katab", "ohutu", "üksik", *friendly, "x")]
    edges = [
        Edge("katab", "a1", 3, "synonym"),
        Edge("katab", "a2", 3, "synonym"),
        Edge("katab", "a3", 3, "synonym"),
        Edge("katab", "x", 2, "hypernym"),
        Edge("ohutu", "b1", 1, "fuzzynym"),
        Edge("ohutu", "b2", 1, "fuzzynym"),
        Edge("üksik", "a1", 2, "hypernym"),
    ]
    roles = {word: FRIENDLY for word in friendly}
    roles["x"] = ASSASSIN
    board = Board(words=tuple(roles), roles=roles, seed=0)
    return WordGraph(nodes, edges), board
