import pytest

from codenames.build_graph import (
    GraphShapeError,
    Lexeme,
    LexiconError,
    build_from_wordnet,
    prepare_play_graph,
    validate_play_graph,
)
from codenames.graph import Edge, Node, WordGraph


class FakeSynset:
    def __init__(self, name, pos, definition, lemmas, relations):
        self.name = name
        self.pos = pos
        self.definition = definition
        self.lemmas = list(lemmas)
        self.relations = relations

    def get_related_synset(self, relation):
        return list(self.relations.get(relation, []))


class FakeWordnet:
    def __init__(self, by_lemma):
        self.by_lemma = by_lemma
        names = set()
        for synsets in by_lemma.values():
            for synset in synsets:
                names.update(synset.relations)
        self.names = sorted(names)

    def __getitem__(self, key):
        if isinstance(key, tuple):
            lemma, pos = key
            return [synset for synset in self.by_lemma.get(lemma, []) if synset.pos == pos]
        return list(self.by_lemma.get(key, []))

    def all_relation_types(self):
        return list(self.names)


def test_builder_pins_the_theme_sense_and_drops_antonyms():
    graph = build_from_wordnet(_animal_lexemes(), _animal_wordnet())
    assert graph.node("koer").synset == "koer.n.01"
    assert _link(graph, "koer", "peni") == (3, "synonym")
    assert _link(graph, "koer", "koduloom")[0] == 2
    assert _link(graph, "koer", "kass") is None
    assert _link(graph, "vihm", "vesi") == (1, "causes")
    assert graph.is_cross_theme("vihm", "vesi")


def test_gloss_selects_the_sense_when_nothing_else_in_the_theme_matches():
    vessel = FakeSynset("klaas.n.01", "n", "jooginõu vedeliku jaoks", ["klaas"], {})
    material = FakeSynset("klaas.n.02", "n", "kõva läbipaistev materjal", ["klaas"], {})
    wordnet = FakeWordnet({"klaas": [material, vessel]})
    graph = build_from_wordnet([Lexeme("klaas", "köök", "n", "jooginõu")], wordnet)
    assert graph.node("klaas").synset == "klaas.n.01"


def test_missing_lemma_is_an_error():
    with pytest.raises(LexiconError):
        build_from_wordnet([Lexeme("olematu", "loomad", "n", "")], FakeWordnet({}))


def test_prepare_keeps_lexicon_words_and_drops_invented_ones():
    parent = FakeSynset("loom.n.01", "n", "elusolend", ["loom"], {})
    koer = FakeSynset("koer.n.01", "n", "haugub", ["koer"], {"hypernym": [parent]})
    kass = FakeSynset("kass.n.01", "n", "näugub", ["kass"], {"hypernym": [parent]})
    jahikoer = FakeSynset("jahikoer.n.01", "n", "jahib", ["jahikoer"], {})
    koer.relations["hyponym"] = [jahikoer]
    wordnet = FakeWordnet(
        {"loom": [parent], "koer": [koer], "kass": [kass], "jahikoer": [jahikoer]}
    )
    lexemes = [Lexeme(word, "loomad", "n", "") for word in ("loom", "koer", "kass")]
    graph = prepare_play_graph(lexemes, wordnet)
    assert set(graph.words()) == {"loom", "koer", "kass"}
    assert _link(graph, "koer", "kass") == (1, "cohyponym")
    assert _link(graph, "loom", "koer")[0] == 2


def test_prepare_does_not_add_a_synonym_outside_the_lexicon():
    syn = FakeSynset("koer.n.01", "n", "koduloom", ["koer", "peni"], {})
    wordnet = FakeWordnet({"koer": [syn]})
    graph = prepare_play_graph([Lexeme("koer", "loomad", "n", "hundist")], wordnet)
    assert set(graph.words()) == {"koer"}


def test_validator_rejects_a_theme_with_no_internal_edge():
    graph = build_from_wordnet(_animal_lexemes(), _animal_wordnet())
    with pytest.raises(GraphShapeError):
        validate_play_graph(graph)


def test_validator_accepts_internal_edges_and_one_cross_edge():
    nodes = [
        Node("a", "üks", "n", "", ""),
        Node("b", "üks", "n", "", ""),
        Node("c", "kaks", "n", "", ""),
        Node("d", "kaks", "n", "", ""),
    ]
    edges = [
        Edge("a", "b", 2, "hypernym"),
        Edge("c", "d", 2, "hypernym"),
        Edge("b", "c", 1, "causes"),
    ]
    validate_play_graph(WordGraph(nodes, edges))


def _link(graph, left, right):
    for neighbor in graph.neighbors(left):
        if neighbor.word == right:
            return neighbor.weight, neighbor.relation
    return None


def _animal_wordnet():
    loom = FakeSynset("loom.n.01", "n", "elusolend", ["loom"], {})
    koduloom = FakeSynset(
        "koduloom.n.01",
        "n",
        "loom keda inimene peab",
        ["koduloom"],
        {"hypernym": [loom]},
    )
    kass = FakeSynset("kass.n.01", "n", "koduloom kes näugub", ["kass"], {"hypernym": [koduloom]})
    koer_animal = FakeSynset(
        "koer.n.01",
        "n",
        "koduloom kes haugub",
        ["koer", "peni"],
        {"hypernym": [koduloom]},
    )
    koer_stars = FakeSynset("koer.n.02", "n", "tähtkuju taevas", ["koer"], {})
    koer_animal.relations["antonym"] = [kass]
    vesi = FakeSynset("vesi.n.01", "n", "vedelik", ["vesi"], {})
    vihm = FakeSynset("vihm.n.01", "n", "taevast langev vesi", ["vihm"], {"causes": [vesi]})
    return FakeWordnet(
        {
            "loom": [loom],
            "koduloom": [koduloom],
            "koer": [koer_stars, koer_animal],
            "peni": [koer_animal],
            "kass": [kass],
            "vihm": [vihm],
            "vesi": [vesi],
        }
    )


def _animal_lexemes():
    animals = ["loom", "koduloom", "koer", "peni", "kass"]
    lexemes = [Lexeme(lemma, "loomad", "n", "") for lemma in animals]
    lexemes.append(Lexeme("vihm", "ilm", "n", "taevast"))
    lexemes.append(Lexeme("vesi", "loodus", "n", "vedelik"))
    return lexemes
