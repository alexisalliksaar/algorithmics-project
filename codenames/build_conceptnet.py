"""Build the play graph from the local ConceptNet 5.7 assertions file.

Search never imports this module. ``scripts/build_graph.py`` downloads the gzip
if it is missing, streams it, writes the uncut graph to
``data/graph_conceptnet_full.json``, and writes the floor-2 play graph to
``data/graph.json``.
"""

from __future__ import annotations

import argparse
import gzip
import urllib.request
from pathlib import Path

from codenames.build_graph import GraphShapeError, Lexeme, load_lexicon, validate_play_graph
from codenames.graph import (
    Edge,
    Node,
    WordGraph,
    comparison_path,
    conceptnet_full_path,
    default_graph_path,
    default_lexicon_path,
    estonian_graph_path,
    load_graph,
    project_root,
    save_graph,
    write_comparison,
)

ASSERTIONS_URL = "https://s3.amazonaws.com/conceptnet/downloads/2019/edges/conceptnet-assertions-5.7.0.csv.gz"
ASSERTIONS_NAME = "conceptnet-assertions-5.7.0.csv.gz"
EXTRA_FLOOR = 1.0
PLAY_FLOOR = 2.0

# Clue-like relations. Antonyms, etymology, inflection, and external links are dropped.
_ALLOWED = frozenset(
    {
        "relatedto",
        "isa",
        "partof",
        "hasa",
        "usedfor",
        "atlocation",
        "capableof",
        "synonym",
        "similarto",
        "madeof",
        "hasproperty",
        "causes",
        "desires",
        "createdby",
    }
)


def assertions_path() -> Path:
    return project_root() / "data" / "conceptnet" / ASSERTIONS_NAME


def ensure_assertions(path: Path | None = None) -> Path:
    """Download the assertions gzip into data/conceptnet when it is not already there."""

    destination = Path(path) if path is not None else assertions_path()
    if destination.is_file() and destination.stat().st_size > 0:
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".partial")
    print(f"downloading {ASSERTIONS_URL}")
    urllib.request.urlretrieve(ASSERTIONS_URL, partial)
    partial.replace(destination)
    print(f"saved {destination}")
    return destination


def english_lemma(uri: str) -> str | None:
    """Single English word from a ConceptNet URI, or None for phrases and other languages."""

    prefix = "/c/en/"
    if not uri.startswith(prefix):
        return None
    term = uri[len(prefix) :].split("/", 1)[0]
    if len(term) < 2 or not term.isascii() or not term.isalpha():
        return None
    return term.casefold()


def relation_name(field: str) -> str | None:
    if not field.startswith("/r/"):
        return None
    name = field[3:]
    if name.casefold() not in _ALLOWED:
        return None
    return name


def assertion_weight(metadata: str) -> float | None:
    key = '"weight":'
    start = metadata.find(key)
    if start < 0:
        return None
    start += len(key)
    end = start
    while end < len(metadata) and metadata[end] in " 0123456789.eE+-":
        end += 1
    token = metadata[start:end].strip()
    if not token:
        return None
    try:
        return float(token)
    except ValueError:
        return None


def collect_edges(path: Path, lexicon: set[str]) -> dict[tuple[str, str], tuple[float, str]]:
    """One pass over the gzip. Keep the strongest allowed edge that touches the lexicon."""

    best: dict[tuple[str, str], tuple[float, str]] = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        for line_number, line in enumerate(handle, start=1):
            if line_number % 5_000_000 == 0:
                print(f"read {line_number} assertions, kept {len(best)} edges")
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            relation = relation_name(parts[1])
            if relation is None:
                continue
            left = english_lemma(parts[2])
            right = english_lemma(parts[3])
            if left is None or right is None or left == right:
                continue
            if left not in lexicon and right not in lexicon:
                continue
            weight = assertion_weight(parts[4])
            if weight is None or weight <= 0:
                continue
            key = (left, right) if left < right else (right, left)
            current = best.get(key)
            if current is None or weight > current[0] or (weight == current[0] and relation < current[1]):
                best[key] = (weight, relation)
    return best


def build_conceptnet_graph(
    lexemes: list[Lexeme],
    edges: dict[tuple[str, str], tuple[float, str]],
) -> tuple[WordGraph, list[str]]:
    """Lexicon edges keep every positive weight. Extra words need two links of weight at least 1.

    A theme that would otherwise have no internal edge is retried with any positive
    weight on its extra-word links. That exception is returned as a note.
    """

    notes: list[str] = []
    graph = _assemble(lexemes, edges, lowered=frozenset())
    thin = _thin_themes(graph)
    if thin:
        notes.append(
            "Lowered the extra-word weight floor from 1 to any positive weight for: "
            + ", ".join(thin)
        )
        graph = _assemble(lexemes, edges, lowered=thin)
    return graph, notes


def _assemble(
    lexemes: list[Lexeme],
    edges: dict[tuple[str, str], tuple[float, str]],
    lowered: frozenset[str],
) -> WordGraph:
    by_lemma = {lexeme.lemma: lexeme for lexeme in lexemes}
    lexicon = set(by_lemma)
    lexicon_edges: list[Edge] = []
    outside: dict[str, list[tuple[str, float, str]]] = {}
    for (left, right), (weight, relation) in edges.items():
        left_in = left in lexicon
        right_in = right in lexicon
        if left_in and right_in:
            lexicon_edges.append(Edge(left, right, weight, relation))
            continue
        hub, board = (right, left) if left_in else (left, right)
        outside.setdefault(hub, []).append((board, weight, relation))

    nodes = [
        Node(lexeme.lemma, lexeme.theme, lexeme.pos, "", lexeme.gloss, True) for lexeme in lexemes
    ]
    extra_edges: list[Edge] = []
    for hub, links in outside.items():
        counted = {
            board
            for board, weight, _relation in links
            if weight >= EXTRA_FLOOR or by_lemma[board].theme in lowered
        }
        if len(counted) < 2:
            continue
        theme = _theme_for(links, by_lemma)
        nodes.append(Node(hub, theme, "n", "", "", False))
        for board, weight, relation in links:
            extra_edges.append(Edge(hub, board, weight, relation))
    return WordGraph(nodes, lexicon_edges + extra_edges)


def trim_extra_nodes(graph: WordGraph, floor: float = PLAY_FLOOR, min_links: int = 2) -> WordGraph:
    """Drop an extra word unless at least ``min_links`` edges weigh at least ``floor``.

    Every lexicon word stays. Edges among the remaining words stay, including
    edges lighter than the floor.
    """

    strong: dict[str, int] = {}
    for edge in graph.edges():
        if edge.weight >= floor:
            strong[edge.source] = strong.get(edge.source, 0) + 1
            strong[edge.target] = strong.get(edge.target, 0) + 1
    nodes = [
        graph.node(word)
        for word in graph.words()
        if graph.node(word).in_lexicon or strong.get(word, 0) >= min_links
    ]
    kept = {node.word for node in nodes}
    edges = [edge for edge in graph.edges() if edge.source in kept and edge.target in kept]
    return WordGraph(nodes, edges)


def _theme_for(links: list[tuple[str, float, str]], by_lemma: dict[str, Lexeme]) -> str:
    totals: dict[str, float] = {}
    for board, weight, _relation in links:
        theme = by_lemma[board].theme
        totals[theme] = totals.get(theme, 0.0) + weight
    best = max(totals, key=lambda theme: (totals[theme], theme))
    if totals[best] >= (2 / 3) * sum(totals.values()):
        return best
    return "bridge"


def _thin_themes(graph: WordGraph) -> tuple[str, ...]:
    thin = []
    for theme in graph.themes():
        if theme == "bridge":
            continue
        members = set(graph.words_in_theme(theme))
        lexicon_members = {word for word in members if graph.node(word).in_lexicon}
        if not lexicon_members:
            continue
        internal = [
            edge
            for edge in graph.edges()
            if edge.source in members and edge.target in members
        ]
        isolated = any(not graph.neighbors(word) for word in lexicon_members)
        if isolated or not internal:
            thin.append(theme)
    return tuple(sorted(thin))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the Codenames word graph from ConceptNet 5.7.")
    parser.add_argument("--lexicon", type=str, default=str(default_lexicon_path()))
    parser.add_argument("--assertions", type=str, default="")
    parser.add_argument("--out", type=str, default=str(default_graph_path()))
    args = parser.parse_args(argv)
    lexemes = load_lexicon(args.lexicon)
    source = Path(args.assertions) if args.assertions else ensure_assertions()
    print(f"reading {source}")
    raw = collect_edges(source, {lexeme.lemma for lexeme in lexemes})
    print(f"kept {len(raw)} edges that touch the lexicon")
    graph, notes = build_conceptnet_graph(lexemes, raw)
    full_path = conceptnet_full_path()
    save_graph(graph, full_path)
    print(f"wrote {full_path}")
    play = trim_extra_nodes(graph, PLAY_FLOOR)
    try:
        validate_play_graph(play)
    except GraphShapeError as exc:
        notes.append(str(exc))
        print(exc)
    save_graph(play, args.out)
    print(f"wrote {args.out}")
    archive = estonian_graph_path()
    if archive.is_file():
        destination = write_comparison(load_graph(archive), play, notes, comparison_path(), graph)
        print(f"wrote {destination}")
        for note in notes:
            print(note)
