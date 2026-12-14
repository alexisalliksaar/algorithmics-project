import gzip

from codenames.build_conceptnet import (
    assertion_weight,
    build_conceptnet_graph,
    collect_edges,
    english_lemma,
    relation_name,
    trim_extra_nodes,
)
from codenames.build_graph import Lexeme, validate_play_graph
from codenames.graph import Edge, Node, WordGraph


def test_english_lemma_keeps_a_single_word():
    assert english_lemma("/c/en/dog") == "dog"
    assert english_lemma("/c/en/dog/n") == "dog"
    assert english_lemma("/c/en/hot_dog") is None
    assert english_lemma("/c/fr/chien") is None
    assert english_lemma("/c/en/a") is None


def test_relation_and_weight_parsers():
    assert relation_name("/r/IsA") == "IsA"
    assert relation_name("/r/Antonym") is None
    assert assertion_weight('{"dataset": "/d/wordnet", "weight": 1.5}') == 1.5
    assert assertion_weight('{"weight": 0.25, "dataset": "x"}') == 0.25


def test_builder_keeps_decimal_weights_and_shared_hubs(tmp_path):
    path = _gzip(
        tmp_path,
        [
            _row("/r/IsA", "/c/en/dog", "/c/en/animal", 2),
            _row("/r/RelatedTo", "/c/en/cat", "/c/en/animal", 1),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/cat", 1.5),
            _row("/r/Antonym", "/c/en/dog", "/c/en/cat", 4),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/hot_dog", 3),
            _row("/r/UsedFor", "/c/en/dog", "/c/en/pet", 1),
            _row("/r/RelatedTo", "/c/en/cat", "/c/en/pet", 0.4),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/bark", 2),
            _row("/r/IsA", "/c/en/dog", "/c/en/cat", 0.2),
            _row("/r/RelatedTo", "/c/en/car", "/c/en/bus", 1),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/car", 1),
        ],
    )
    lexemes = [
        Lexeme("dog", "animals", "n", "barks"),
        Lexeme("cat", "animals", "n", "meows"),
        Lexeme("car", "transport", "n", "vehicle"),
        Lexeme("bus", "transport", "n", "riders"),
    ]
    raw = collect_edges(path, {lexeme.lemma for lexeme in lexemes})
    graph, notes = build_conceptnet_graph(lexemes, raw)
    assert notes == []
    assert graph.node("animal").in_lexicon is False
    assert graph.node("animal").theme == "animals"
    assert "pet" not in graph.words()
    assert "bark" not in graph.words()
    assert "hot_dog" not in graph.words()
    dog_cat = _link(graph, "dog", "cat")
    assert dog_cat == (1.5, "RelatedTo")
    assert _link(graph, "animal", "dog") == (2, "IsA")
    assert graph.node("dog").in_lexicon is True
    validate_play_graph(graph)


def test_bridge_theme_when_weight_is_split(tmp_path):
    path = _gzip(
        tmp_path,
        [
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/cat", 1),
            _row("/r/RelatedTo", "/c/en/car", "/c/en/bus", 1),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/hub", 2),
            _row("/r/RelatedTo", "/c/en/car", "/c/en/hub", 2),
        ],
    )
    lexemes = [
        Lexeme("dog", "animals", "n", ""),
        Lexeme("cat", "animals", "n", ""),
        Lexeme("car", "transport", "n", ""),
        Lexeme("bus", "transport", "n", ""),
    ]
    raw = collect_edges(path, {lexeme.lemma for lexeme in lexemes})
    graph, notes = build_conceptnet_graph(lexemes, raw)
    assert graph.node("hub").theme == "bridge"
    assert graph.node("hub").in_lexicon is False
    validate_play_graph(graph)
    assert notes == []


def test_thin_theme_lowers_the_extra_word_floor(tmp_path):
    path = _gzip(
        tmp_path,
        [
            _row("/r/RelatedTo", "/c/en/car", "/c/en/bus", 1),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/car", 1),
            _row("/r/RelatedTo", "/c/en/dog", "/c/en/mammal", 0.4),
            _row("/r/RelatedTo", "/c/en/cat", "/c/en/mammal", 0.4),
        ],
    )
    lexemes = [
        Lexeme("dog", "animals", "n", ""),
        Lexeme("cat", "animals", "n", ""),
        Lexeme("car", "transport", "n", ""),
        Lexeme("bus", "transport", "n", ""),
    ]
    raw = collect_edges(path, {lexeme.lemma for lexeme in lexemes})
    graph, notes = build_conceptnet_graph(lexemes, raw)
    assert any("animals" in note for note in notes)
    assert graph.node("mammal").in_lexicon is False
    assert graph.node("mammal").theme == "animals"
    assert _link(graph, "mammal", "dog")[0] == 0.4
    validate_play_graph(graph)


def test_trim_keeps_an_extra_word_with_two_strong_edges():
    nodes = [
        Node("dog", "animals", "n", "", "", True),
        Node("cat", "animals", "n", "", "", True),
        Node("car", "transport", "n", "", "", True),
        Node("pet", "animals", "n", "", "", False),
        Node("weak", "animals", "n", "", "", False),
    ]
    edges = [
        Edge("dog", "cat", 2, "RelatedTo"),
        Edge("dog", "car", 1, "RelatedTo"),
        Edge("pet", "dog", 2, "UsedFor"),
        Edge("pet", "cat", 2, "RelatedTo"),
        Edge("pet", "car", 0.5, "RelatedTo"),
        Edge("weak", "dog", 2, "RelatedTo"),
        Edge("weak", "cat", 1, "RelatedTo"),
    ]
    trimmed = trim_extra_nodes(WordGraph(nodes, edges), 2)
    assert set(trimmed.words()) == {"dog", "cat", "car", "pet"}
    assert _link(trimmed, "pet", "car")[0] == 0.5


def test_validator_accepts_a_bridge_without_an_internal_edge():
    nodes = [
        Node("a", "one", "n", "", "", True),
        Node("b", "one", "n", "", "", True),
        Node("c", "two", "n", "", "", True),
        Node("d", "two", "n", "", "", True),
        Node("hub", "bridge", "n", "", "", False),
    ]
    edges = [
        Edge("a", "b", 1, "RelatedTo"),
        Edge("c", "d", 1, "RelatedTo"),
        Edge("hub", "a", 1, "RelatedTo"),
        Edge("hub", "c", 1, "RelatedTo"),
    ]
    validate_play_graph(WordGraph(nodes, edges))


def _row(relation: str, start: str, end: str, weight: float) -> str:
    return f"/a/[]\t{relation}\t{start}\t{end}\t" + '{"weight": ' + str(weight) + "}"


def _gzip(tmp_path, rows: list[str]):
    path = tmp_path / "assertions.csv.gz"
    with gzip.open(path, "wt", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(rows) + "\n")
    return path


def _link(graph, left, right):
    for neighbor in graph.neighbors(left):
        if neighbor.word == right:
            return neighbor.weight, neighbor.relation
    return None
