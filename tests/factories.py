"""Shared graphs for tests that do not need Estonian Wordnet."""

from codenames.graph import Edge, Node, WordGraph


def theme_graph() -> WordGraph:
    """Fifteen themes, four words each, hub linked to the other three."""

    nodes = []
    edges = []
    for index in range(15):
        theme = f"teema{index:02d}"
        words = [f"s{index:02d}{slot}" for slot in range(4)]
        for word in words:
            nodes.append(Node(word, theme, "n", "", ""))
        hub, *rest = words
        for other in rest:
            edges.append(Edge(hub, other, 2, "hypernym"))
    edges.append(Edge("s001", "s011", 1, "causes"))
    return WordGraph(nodes, edges)


def ten_word_slice() -> WordGraph:
    words = ["auto", "buss", "rong", "laev", "lennuk", "jaam", "tee", "pilet", "kaart", "reis"]
    nodes = [Node(word, "transport" if word != "reis" else "reis", "n", "", "") for word in words]
    edges = [
        Edge("auto", "buss", 2, "hypernym"),
        Edge("auto", "rong", 2, "hypernym"),
        Edge("auto", "laev", 2, "hypernym"),
        Edge("auto", "reis", 1, "involved"),
        Edge("jaam", "rong", 2, "holonym"),
        Edge("lennuk", "pilet", 1, "involved"),
        Edge("tee", "auto", 2, "meronym"),
        Edge("kaart", "tee", 1, "fuzzynym"),
        Edge("buss", "pilet", 1, "involved"),
    ]
    return WordGraph(nodes, edges)
