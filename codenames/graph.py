"""Weighted word graph loaded from JSON. Search only needs neighbor lists."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from codenames.score import format_number, sort_key


@dataclass(frozen=True)
class Node:
    word: str
    theme: str
    pos: str
    synset: str
    gloss: str
    in_lexicon: bool = True


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    weight: float
    relation: str
    source_synset: str = ""
    target_synset: str = ""


@dataclass(frozen=True)
class Neighbor:
    word: str
    weight: float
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
            weight = float(edge.weight)
            if weight <= 0:
                raise ValueError(f"non-positive weight on {edge.source} — {edge.target}")
            stored = Edge(
                edge.source,
                edge.target,
                weight,
                edge.relation,
                edge.source_synset,
                edge.target_synset,
            )
            key = frozenset((stored.source, stored.target))
            current = best.get(key)
            if current is None or stored.weight > current.weight or (
                stored.weight == current.weight and stored.relation < current.relation
            ):
                best[key] = stored
        self._edges = tuple(
            sorted(best.values(), key=lambda item: (sort_key(item.source), sort_key(item.target), item.relation))
        )
        adjacency: dict[str, list[Neighbor]] = {word: [] for word in self._nodes}
        for edge in self._edges:
            adjacency[edge.source].append(Neighbor(edge.target, edge.weight, edge.relation))
            adjacency[edge.target].append(Neighbor(edge.source, edge.weight, edge.relation))
        for word in adjacency:
            adjacency[word].sort(key=lambda neighbor: (-neighbor.weight, sort_key(neighbor.word), neighbor.relation))
        self._adj = {word: tuple(neighbors) for word, neighbors in adjacency.items()}

    def words(self) -> tuple[str, ...]:
        return tuple(sorted(self._nodes, key=sort_key))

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


def estonian_graph_path() -> Path:
    return project_root() / "data" / "graph_estonian_wordnet.json"


def conceptnet_full_path() -> Path:
    return project_root() / "data" / "graph_conceptnet_full.json"


def comparison_path() -> Path:
    return project_root() / "graph_comparison.md"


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
            in_lexicon=bool(item.get("in_lexicon", True)),
        )
        for item in data["nodes"]
    ]
    edges = [
        Edge(
            source=item["source"],
            target=item["target"],
            weight=float(item["weight"]),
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
                "in_lexicon": graph.node(word).in_lexicon,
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


def graph_metrics(graph: WordGraph) -> dict[str, object]:
    """Structural counts shared by the Estonian and ConceptNet comparison."""

    nodes = graph.words()
    edges = graph.edges()
    lexicon_nodes = sum(1 for word in nodes if graph.node(word).in_lexicon)
    degrees = [len(graph.neighbors(word)) for word in nodes]
    weights = [edge.weight for edge in edges]
    parent = {word: word for word in nodes}

    def find(word: str) -> str:
        while parent[word] != word:
            parent[word] = parent[parent[word]]
            word = parent[word]
        return word

    for edge in edges:
        left, right = find(edge.source), find(edge.target)
        if left != right:
            parent[right] = left
    components = len({find(word) for word in nodes}) if nodes else 0
    relations: dict[str, int] = {}
    for edge in edges:
        relations[edge.relation] = relations.get(edge.relation, 0) + 1
    theme_rows = []
    for theme in graph.themes():
        members = set(graph.words_in_theme(theme))
        internal = sum(1 for edge in edges if edge.source in members and edge.target in members)
        theme_rows.append({"theme": theme, "words": len(members), "internal_edges": internal})
    count = len(nodes)
    density = 0.0 if count < 2 else (2 * len(edges)) / (count * (count - 1))
    return {
        "nodes": count,
        "edges": len(edges),
        "themes": len(graph.themes()),
        "lexicon_nodes": lexicon_nodes,
        "extra_nodes": count - lexicon_nodes,
        "cross_theme_edges": sum(1 for edge in edges if graph.is_cross_theme(edge.source, edge.target)),
        "degree_min": min(degrees) if degrees else 0,
        "degree_median": _median(degrees),
        "degree_mean": (sum(degrees) / len(degrees)) if degrees else 0.0,
        "degree_max": max(degrees) if degrees else 0,
        "isolates": sum(1 for degree in degrees if degree == 0),
        "components": components,
        "weight_min": min(weights) if weights else 0.0,
        "weight_median": _median(weights),
        "weight_mean": (sum(weights) / len(weights)) if weights else 0.0,
        "weight_max": max(weights) if weights else 0.0,
        "relations": tuple(sorted(relations.items(), key=lambda item: (-item[1], item[0]))),
        "themes_detail": tuple(theme_rows),
        "density": density,
        "degree_at_least_2": sum(1 for degree in degrees if degree >= 2),
    }


def comparison_document(
    estonian: WordGraph,
    conceptnet: WordGraph | None = None,
    notes: list[str] | None = None,
    full: WordGraph | None = None,
) -> str:
    """Markdown comparison. The ConceptNet section stays empty until that graph exists."""

    lines = [
        "# Graph comparison",
        "",
        "The same counts are taken from each graph. The Estonian graph is the WordNet graph archived in `data/graph_estonian_wordnet.json`. The uncut ConceptNet graph is `data/graph_conceptnet_full.json`. The play graph is `data/graph.json`: an extra word is kept only when two of its edges weigh at least 2.",
        "",
    ]
    if conceptnet is None:
        lines.append(_metrics_section("Estonian WordNet", estonian))
        lines.append("## ConceptNet")
        lines.append("")
        lines.append("Not built yet.")
        lines.append("")
    else:
        columns = [("Estonian WordNet", estonian)]
        if full is not None:
            columns.append(("ConceptNet full", full))
        columns.append(("ConceptNet floor 2", conceptnet))
        lines.append(_summary_table(columns))
        lines.append(_metrics_section("Estonian WordNet", estonian))
        if full is not None:
            lines.append(_metrics_section("ConceptNet full", full))
        lines.append(_metrics_section("ConceptNet floor 2", conceptnet))
        lines.append(_delta_section(estonian, conceptnet, full))
    if notes:
        lines.append("## Build notes")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines)


def write_comparison(
    estonian: WordGraph,
    conceptnet: WordGraph | None = None,
    notes: list[str] | None = None,
    path: str | Path | None = None,
    full: WordGraph | None = None,
) -> Path:
    destination = Path(path) if path is not None else comparison_path()
    destination.write_text(comparison_document(estonian, conceptnet, notes, full), encoding="utf-8")
    return destination


def _summary_table(columns: list[tuple[str, WordGraph]]) -> str:
    metrics = [(title, graph_metrics(graph)) for title, graph in columns]
    keys = [
        ("nodes", "nodes"),
        ("edges", "edges"),
        ("themes", "themes"),
        ("lexicon nodes", "lexicon_nodes"),
        ("extra nodes", "extra_nodes"),
        ("cross-theme edges", "cross_theme_edges"),
        ("degree min", "degree_min"),
        ("degree median", "degree_median"),
        ("degree mean", "degree_mean"),
        ("degree max", "degree_max"),
        ("isolates", "isolates"),
        ("components", "components"),
        ("weight min", "weight_min"),
        ("weight median", "weight_median"),
        ("weight mean", "weight_mean"),
        ("weight max", "weight_max"),
        ("density", "density"),
        ("nodes with degree at least 2", "degree_at_least_2"),
    ]
    lines = [
        "## Summary",
        "",
        "| Metric | " + " | ".join(title for title, _metrics in metrics) + " |",
        "| --- | " + " | ".join("---:" for _title, _metrics in metrics) + " |",
    ]
    for label, key in keys:
        cells = " | ".join(_cell(item[key]) for _title, item in metrics)
        lines.append(f"| {label} | {cells} |")
    lines.append("")
    return "\n".join(lines)


def _metrics_section(heading: str, graph: WordGraph) -> str:
    metrics = graph_metrics(graph)
    lines = [
        f"## {heading}",
        "",
        f"- Nodes: {_cell(metrics['nodes'])} ({_cell(metrics['lexicon_nodes'])} lexicon, {_cell(metrics['extra_nodes'])} outside the lexicon)",
        f"- Edges: {_cell(metrics['edges'])}",
        f"- Themes: {_cell(metrics['themes'])}",
        f"- Cross-theme edges: {_cell(metrics['cross_theme_edges'])}",
        f"- Degree min / median / mean / max: {_cell(metrics['degree_min'])} / {_cell(metrics['degree_median'])} / {_cell(metrics['degree_mean'])} / {_cell(metrics['degree_max'])}",
        f"- Isolates: {_cell(metrics['isolates'])}",
        f"- Components: {_cell(metrics['components'])}",
        f"- Weight min / median / mean / max: {_cell(metrics['weight_min'])} / {_cell(metrics['weight_median'])} / {_cell(metrics['weight_mean'])} / {_cell(metrics['weight_max'])}",
        f"- Density: {_cell(metrics['density'])}",
        f"- Nodes with degree at least 2: {_cell(metrics['degree_at_least_2'])}",
        "",
        "### Edges by relation",
        "",
    ]
    relations = metrics["relations"]
    if relations:
        for name, count in relations:
            lines.append(f"- {name}: {count}")
    else:
        lines.append("- none")
    lines.extend(["", "### Themes", ""])
    for row in metrics["themes_detail"]:
        lines.append(f"- {row['theme']}: {row['words']} words, {row['internal_edges']} internal edges")
    lines.append("")
    return "\n".join(lines)


def _delta_section(estonian: WordGraph, conceptnet: WordGraph, full: WordGraph | None = None) -> str:
    left = graph_metrics(estonian)
    right = graph_metrics(conceptnet)
    lines = [
        "## Delta",
        "",
        f"- The floor-2 play graph has {_cell(right['nodes'])} nodes against {_cell(left['nodes'])} in the Estonian graph, {_cell(right['extra_nodes'])} of them outside the lexicon.",
        f"- It has {_cell(right['edges'])} edges against {_cell(left['edges'])}, and {_cell(right['cross_theme_edges'])} cross-theme edges against {_cell(left['cross_theme_edges'])}.",
    ]
    if full is not None:
        source = graph_metrics(full)
        lines.append(
            f"- Against the uncut ConceptNet graph, the floor drops {_cell(source['nodes'])} nodes to {_cell(right['nodes'])} and {_cell(source['edges'])} edges to {_cell(right['edges'])}."
        )
    lines.append(
        f"- Mean degree is {_cell(right['degree_mean'])}. Density is {_cell(right['density'])}. The heaviest edge weighs {_cell(right['weight_max'])}."
    )
    lines.append("")
    return "\n".join(lines)


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[mid])
    return (float(ordered[mid - 1]) + float(ordered[mid])) / 2


def _cell(value: object) -> str:
    if isinstance(value, float):
        return format_number(value) if abs(value) >= 0.0001 or value == 0 else f"{value:.4e}"
    return str(value)
