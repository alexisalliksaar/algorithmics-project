from codenames.graph import Edge, Neighbor, Node, WordGraph, load_graph, save_graph
from tests.factories import ten_word_slice


def test_ten_word_slice_neighbors_are_symmetric():
    graph = ten_word_slice()
    assert len(graph.words()) == 10
    auto = {neighbor.word: neighbor.weight for neighbor in graph.neighbors("auto")}
    assert auto == {"buss": 2, "laev": 2, "reis": 1, "rong": 2, "tee": 2}
    for neighbor in graph.neighbors("auto"):
        back = {item.word: item.weight for item in graph.neighbors(neighbor.word)}
        assert back["auto"] == neighbor.weight


def test_parallel_relations_keep_the_higher_weight():
    nodes = [Node("a", "teema", "n", "", ""), Node("b", "teema", "n", "", "")]
    graph = WordGraph(
        nodes,
        [Edge("a", "b", 1, "fuzzynym"), Edge("b", "a", 2, "hypernym")],
    )
    assert graph.neighbors("a") == (Neighbor("b", 2, "hypernym"),)
    assert graph.neighbors("b") == (Neighbor("a", 2, "hypernym"),)
    assert len(graph.edges()) == 1


def test_equal_weight_keeps_the_earlier_relation_name():
    nodes = [Node("a", "teema", "n", "", ""), Node("b", "teema", "n", "", "")]
    graph = WordGraph(
        nodes,
        [Edge("a", "b", 1, "fuzzynym"), Edge("a", "b", 1, "causes")],
    )
    assert graph.edges()[0].relation == "causes"


def test_decimal_weight_roundtrip(tmp_path):
    nodes = [Node("dog", "animals", "n", "", ""), Node("pet", "animals", "n", "", "", False)]
    graph = WordGraph(nodes, [Edge("dog", "pet", 1.25, "RelatedTo")])
    path = tmp_path / "graph.json"
    save_graph(graph, path)
    loaded = load_graph(path)
    assert loaded.node("pet").in_lexicon is False
    assert loaded.neighbors("dog") == graph.neighbors("dog")
    assert loaded.neighbors("dog")[0].weight == 1.25


def test_json_roundtrip(tmp_path):
    graph = ten_word_slice()
    path = tmp_path / "graph.json"
    save_graph(graph, path)
    loaded = load_graph(path)
    assert loaded.words() == graph.words()
    assert loaded.neighbors("auto") == graph.neighbors("auto")
    assert loaded.theme_of("reis") == "reis"
    assert loaded.is_cross_theme("auto", "reis")
