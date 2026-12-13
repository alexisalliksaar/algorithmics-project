"""Weighted word graph loaded from JSON. Search only needs neighbor lists."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from codenames.score import estonian_key


@dataclass(frozen=True)
class Node:
    word: str
    theme: str
    pos: str
    synset: str
    gloss: str


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    weight: int
    relation: str
    source_synset: str = ""
    target_synset: str = ""


@dataclass(frozen=True)
class Neighbor:
    word: str
    weight: int
    relation: str


class WordGraph:
    """Undirected weighted graph. One edge per word pair, at the highest weight."""

    def __init__(self, nodes: list[Node], edges: list[Edge]) -> None:
        words = [node.word for node in nodes]
        if len(words) != len(set(words)):
            raise ValueError("duplicate lemma in the graph")
        self._nodes = {node.word: node for node in nodes}
        best: dict[frozenset[str], Edge] = {}
        for edge in edges:
            if edge.source not in self._nodes or edge.target not in self._nodes:
                raise ValueError(f"edge endpoint is not a node: {edge.source} — {edge.target}")
            if edge.source == edge.target:
                raise ValueError(f"loop at {edge.source}")
            if edge.weight <= 0:
                raise ValueError(f"non-positive weight on {edge.source} — {edge.target}")
            key = frozenset((edge.source, edge.target))
            current = best.get(key)
            if current is None or edge.weight > current.weight or (
                edge.weight == current.weight and edge.relation < current.relation
            ):
                best[key] = edge
        self._edges = tuple(
            sorted(best.values(), key=lambda edge: (estonian_key(edge.source), estonian_key(edge.target), edge.relation))
        )
        adjacency: dict[str, list[Neighbor]] = {word: [] for word in self._nodes}
        for edge in self._edges:
            adjacency[edge.source].append(Neighbor(edge.target, edge.weight, edge.relation))
            adjacency[edge.target].append(Neighbor(edge.source, edge.weight, edge.relation))
        for word in adjacency:
            adjacency[word].sort(key=lambda neighbor: (-neighbor.weight, estonian_key(neighbor.word), neighbor.relation))
        self._adj = {word: tuple(neighbors) for word, neighbors in adjacency.items()}

    def words(self) -> tuple[str, ...]:
        return tuple(sorted(self._nodes, key=estonian_key))

    def node(self, word: str) -> Node:
        return self._nodes[word]

    def theme_of(self, word: str) -> str:
        return self._nodes[word].theme

    def themes(self) -> tuple[str, ...]:
        return tuple(sorted({node.theme for node in self._nodes.values()}))

    def words_in_theme(self, theme: str) -> tuple[str, ...]:
        return tuple(word for word in self.words() if self._nodes[word].theme == theme)

    def neighbors(self, word: str) -> tuple[Neighbor, ...]:
        return self._adj[word]

    def edges(self) -> tuple[Edge, ...]:
        return self._edges

    def is_cross_theme(self, left: str, right: str) -> bool:
        return self.theme_of(left) != self.theme_of(right)


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def default_graph_path() -> Path:
    return project_root() / "data" / "graph.json"


def default_lexicon_path() -> Path:
    return project_root() / "data" / "lexicon.json"


def default_hand_links_path() -> Path:
    return project_root() / "data" / "hand_links.json"


def load_graph(path: str | Path | None = None) -> WordGraph:
    graph_path = Path(path) if path is not None else default_graph_path()
    data = json.loads(graph_path.read_text(encoding="utf-8"))
    nodes = [
        Node(
            word=item["id"],
            theme=item["theme"],
            pos=item["pos"],
            synset=item.get("synset", ""),
            gloss=item.get("gloss", ""),
        )
        for item in data["nodes"]
    ]
    edges = [
        Edge(
            source=item["source"],
            target=item["target"],
            weight=int(item["weight"]),
            relation=item["relation"],
            source_synset=item.get("source_synset", ""),
            target_synset=item.get("target_synset", ""),
        )
        for item in data["edges"]
    ]
    return WordGraph(nodes, edges)


def save_graph(graph: WordGraph, path: str | Path) -> None:
    graph_path = Path(path)
    payload = {
        "nodes": [
            {
                "id": graph.node(word).word,
                "theme": graph.node(word).theme,
                "pos": graph.node(word).pos,
                "synset": graph.node(word).synset,
                "gloss": graph.node(word).gloss,
            }
            for word in graph.words()
        ],
        "edges": [
            {
                "source": edge.source,
                "target": edge.target,
                "weight": edge.weight,
                "relation": edge.relation,
                "source_synset": edge.source_synset,
                "target_synset": edge.target_synset,
            }
            for edge in graph.edges()
        ],
    }
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    graph_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
