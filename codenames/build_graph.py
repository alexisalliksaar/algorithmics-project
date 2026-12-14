"""Build the play graph from a lexicon and an Estonian Wordnet object.

The runtime search never imports this module. ``scripts/build_graph.py`` is the
command that loads ``estnltk`` and writes ``data/graph.json``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from codenames.graph import (
    Edge,
    Node,
    WordGraph,
    default_graph_path,
    default_hand_links_path,
    default_lexicon_path,
    save_graph,
)
from codenames.score import (
    ASSOCIATIVE_WEIGHT,
    SYNONYM_WEIGHT,
    TAXONOMIC_WEIGHT,
    estonian_key,
    relation_weight,
)

_TOKEN = re.compile(r"[0-9A-Za-zÕÄÖÜŠŽõäöüšž]+")


class LexiconError(ValueError):
    """A lexicon lemma is missing or duplicated."""


class GraphShapeError(ValueError):
    """The built graph is too sparse to play the turn the project describes."""


@dataclass(frozen=True)
class Lexeme:
    lemma: str
    theme: str
    pos: str
    gloss: str


def load_lexicon(path) -> list[Lexeme]:
    import json
    from pathlib import Path

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    lexemes: list[Lexeme] = []
    seen: set[str] = set()
    for theme in data["themes"]:
        theme_id = theme["id"]
        for word in theme["words"]:
            lemma = str(word["lemma"]).casefold().strip()
            if not lemma:
                raise LexiconError("empty lemma")
            if lemma in seen:
                raise LexiconError(f"duplicate lemma: {lemma}")
            seen.add(lemma)
            lexemes.append(
                Lexeme(
                    lemma=lemma,
                    theme=theme_id,
                    pos=str(word.get("pos", "n")).strip().lower(),
                    gloss=str(word.get("gloss", "")),
                )
            )
    if not lexemes:
        raise LexiconError("lexicon has no words")
    return lexemes


def build_from_wordnet(lexemes: list[Lexeme], wordnet) -> WordGraph:
    graph, _, _ = _assemble(lexemes, wordnet)
    return graph


def prepare_play_graph(lexemes: list[Lexeme], wordnet, hand_links_path: Path | None = None) -> WordGraph:
    """Keep the lexicon words, their Wordnet links, and the hand-written links.

    Parent heads and private hyponyms are left out. Those were real Wordnet
    words, and many of them are not clues a player would give.
    """

    original = list(lexemes)
    graph, chosen, relations = _assemble(original, wordnet)
    graph = _with_cohyponyms(graph, chosen, relations)
    graph = _lexicon_only(graph, original)
    return _apply_hand_links(graph, hand_links_path or default_hand_links_path())


def _assemble(lexemes: list[Lexeme], wordnet):
    relations = allowed_relations(wordnet)
    cache: dict[str, list[tuple[str, object]]] = {}
    chosen, missing = choose_synsets(lexemes, wordnet, relations, cache)
    if missing:
        raise LexiconError("lemmas missing from Estonian Wordnet: " + ", ".join(missing))
    extra, forced = _shared_parents(lexemes, chosen, relations, cache, wordnet)
    if extra:
        lexemes = list(lexemes) + extra
        cache = {}
        chosen, missing = choose_synsets(lexemes, wordnet, relations, cache, forced)
        if missing:
            raise LexiconError("lemmas missing from Estonian Wordnet: " + ", ".join(missing))
    else:
        forced = {}
    graph = _graph_from_choice(lexemes, chosen, relations, cache)
    thin, thin_forced = _parents_for_thin_themes(lexemes, chosen, graph, relations, cache, wordnet)
    if thin:
        forced.update(thin_forced)
        lexemes = list(lexemes) + thin
        cache = {}
        chosen, missing = choose_synsets(lexemes, wordnet, relations, cache, forced)
        if missing:
            raise LexiconError("lemmas missing from Estonian Wordnet: " + ", ".join(missing))
        graph = _graph_from_choice(lexemes, chosen, relations, cache)
    return graph, chosen, relations


def choose_synsets(lexemes, wordnet, relations, cache, forced=None):
    """Pin each lemma to one synset.

    A gloss match wins, then links to other words in the theme, then the synset
    named for the lemma, then the lower sense number. ``forced`` pins a lemma to
    a synset id (used for hypernym heads added as clue words).
    """

    forced = forced or {}
    by_theme: dict[str, set[str]] = {}
    for lexeme in lexemes:
        by_theme.setdefault(lexeme.theme, set()).add(lexeme.lemma)
    lexicon = {lexeme.lemma for lexeme in lexemes}
    chosen = {}
    missing = []
    for lexeme in lexemes:
        if lexeme.lemma in forced:
            pinned = _find_synset(wordnet, lexeme.lemma, lexeme.pos, forced[lexeme.lemma])
            if pinned is None:
                missing.append(lexeme.lemma)
            else:
                chosen[lexeme.lemma] = pinned
            continue
        options = lookup_synsets(wordnet, lexeme.lemma, lexeme.pos)
        if not options:
            missing.append(lexeme.lemma)
            continue
        gloss_tokens = [token for token in _TOKEN.findall(lexeme.gloss.casefold()) if len(token) >= 4]

        def sort_key(syn, lexeme=lexeme, gloss_tokens=gloss_tokens):
            touched = _touched_lemmas(syn, relations, cache, wordnet) & lexicon
            touched.discard(lexeme.lemma)
            theme_hits = sum(1 for word in touched if word in by_theme[lexeme.theme])
            definition = synset_definition(syn)
            lemmas = synset_lemma_list(syn)
            name = synset_id(syn).casefold()
            gloss_hits = sum(
                1 for token in gloss_tokens if token in definition or token in lemmas or token in name
            )
            # A gloss written for the everyday sense outranks a stray theme link.
            return (gloss_hits, theme_hits, _head_rank(syn, lexeme.lemma), -_sense_number(syn))

        chosen[lexeme.lemma] = max(options, key=sort_key)
    return chosen, missing


def edges_from_choice(lexemes, chosen, relations, cache, wordnet) -> list[Edge]:
    lemmas_for_synset: dict[str, list[str]] = {}
    for lemma, syn in chosen.items():
        lemmas_for_synset.setdefault(synset_id(syn), []).append(lemma)

    edges: list[Edge] = []
    for synset_name, group in lemmas_for_synset.items():
        ordered = sorted(set(group))
        for index, left in enumerate(ordered):
            for right in ordered[index + 1 :]:
                edges.append(Edge(left, right, SYNONYM_WEIGHT, "synonym", synset_name, synset_name))

    for lemma, syn in chosen.items():
        source_id = synset_id(syn)
        for relation, target in related_pairs(syn, relations, cache, wordnet):
            weight = relation_weight(relation)
            if weight is None:
                continue
            target_id = synset_id(target)
            for other in lemmas_for_synset.get(target_id, ()):
                if other == lemma:
                    continue
                edges.append(
                    Edge(lemma, other, weight, relation, source_id, target_id)
                )
    return edges


def validate_play_graph(graph: WordGraph) -> None:
    problems = []
    isolates = [
        word
        for word in graph.words()
        if graph.node(word).in_lexicon and not graph.neighbors(word)
    ]
    if isolates:
        problems.append("isolated nodes: " + ", ".join(isolates))
    for theme in graph.themes():
        if theme == "bridge":
            continue
        members = set(graph.words_in_theme(theme))
        internal = [edge for edge in graph.edges() if edge.source in members and edge.target in members]
        if not internal:
            problems.append(f"theme {theme} has no internal edge")
    cross = [edge for edge in graph.edges() if graph.is_cross_theme(edge.source, edge.target)]
    if not cross:
        problems.append("no cross-theme edge")
    if problems:
        raise GraphShapeError("\n".join(problems))


def graph_stats(graph: WordGraph) -> str:
    cross = [edge for edge in graph.edges() if graph.is_cross_theme(edge.source, edge.target)]
    lines = [
        f"nodes {len(graph.words())}",
        f"edges {len(graph.edges())}",
        f"themes {len(graph.themes())}",
        f"cross-theme edges {len(cross)}",
    ]
    for theme in graph.themes():
        members = set(graph.words_in_theme(theme))
        internal = sum(1 for edge in graph.edges() if edge.source in members and edge.target in members)
        lines.append(f"  {theme}: {len(members)} words, {internal} internal edges")
    return "\n".join(lines)


def lookup_synsets(wordnet, lemma: str, pos: str) -> list:
    found = _get_synsets(wordnet, (lemma, pos))
    if found:
        return found
    found = _get_synsets(wordnet, lemma)
    if pos:
        matched = [syn for syn in found if str(getattr(syn, "pos", "")).lower() == pos]
        if matched:
            return matched
    return found


def allowed_relations(wordnet) -> list[str]:
    return [name for name in _relation_names(wordnet) if relation_weight(name) is not None]


def related_pairs(syn, relations, cache, wordnet) -> list[tuple[str, object]]:
    synset_name = synset_id(syn)
    cached = cache.get(synset_name)
    if cached is not None:
        return cached
    pairs = []
    seen = set()
    for relation in relations:
        try:
            targets = syn.get_related_synset(relation)
        except Exception:
            continue
        for target in _as_synset_list(targets):
            marker = (relation, synset_id(target))
            if marker in seen:
                continue
            seen.add(marker)
            pairs.append((relation, target))
    cache[synset_name] = pairs
    return pairs


def synset_id(syn) -> str:
    name = getattr(syn, "name", "")
    if callable(name):
        name = name()
    text = str(name or "").strip()
    return text or f"object-{id(syn)}"


def synset_definition(syn) -> str:
    raw = getattr(syn, "definition", "")
    if callable(raw):
        raw = raw()
    if isinstance(raw, (list, tuple)):
        raw = " ".join(str(part) for part in raw)
    return str(raw or "").casefold()


def synset_lemma_list(syn) -> list[str]:
    raw = getattr(syn, "lemmas", ())
    if callable(raw):
        raw = raw()
    lemmas = []
    seen = set()
    for item in raw or []:
        if isinstance(item, str):
            text = item
        else:
            text = getattr(item, "name", None)
            if text is None:
                text = getattr(item, "lemma", None)
            if text is None:
                text = str(item)
        text = str(text).casefold().strip()
        if text and text not in seen:
            seen.add(text)
            lemmas.append(text)
    return lemmas


def synset_lemmas(syn) -> set[str]:
    return set(synset_lemma_list(syn))


def _head_rank(syn, lemma: str) -> int:
    name = synset_id(syn).casefold()
    lemmas = synset_lemma_list(syn)
    if name.startswith(lemma + "."):
        return 4
    if lemmas and lemmas[0] == lemma:
        return 3
    if lemma in lemmas[:4]:
        return 1
    return 0


def _sense_number(syn) -> int:
    tail = synset_id(syn).rsplit(".", 1)[-1]
    return int(tail) if tail.isdigit() else 50


_STOP_HEADS = {
    "artefakt",
    "ese",
    "fenomen",
    "hing",
    "indiviid",
    "inimene",
    "moodustis",
    "nähtus",
    "objekt",
    "olek",
    "osa",
    "tegevus",
    "vahend",
}


def _shared_parents(lexemes, chosen, relations, cache, wordnet):
    """Add a hypernym or holonym head when at least two theme words use that synset.

    The head is pinned to that synset, so the clue word is the Wordnet parent
    rather than a multi-hop path.
    """

    groups: dict[str, dict] = {}
    for lexeme in lexemes:
        syn = chosen.get(lexeme.lemma)
        if syn is None:
            continue
        for relation, target in related_pairs(syn, relations, cache, wordnet):
            if "hyper" not in relation or "hypo" in relation:
                continue
            if relation_weight(relation) != TAXONOMIC_WEIGHT:
                continue
            head = _synset_head(target)
            if head is None:
                continue
            bucket = groups.setdefault(
                synset_id(target),
                {"head": head, "themes": {}},
            )
            bucket["themes"].setdefault(lexeme.theme, set()).add(lexeme.lemma)
    existing = {lexeme.lemma for lexeme in lexemes}
    additions = []
    forced = {}
    ranked = sorted(
        groups.items(),
        key=lambda item: -max(len(children) for children in item[1]["themes"].values()),
    )
    for synset_name, info in ranked:
        head = info["head"]
        if head in existing:
            continue
        theme, children = max(info["themes"].items(), key=lambda item: len(item[1]))
        if len(children) < 2:
            continue
        if len(lexemes) + len(additions) >= 200:
            break
        if _find_synset(wordnet, head, "n", synset_name) is None:
            continue
        additions.append(Lexeme(head, theme, "n", ""))
        forced[head] = synset_name
        existing.add(head)
    return additions, forced


def _parents_for_thin_themes(lexemes, chosen, graph, relations, cache, wordnet):
    """Give a theme that would otherwise shrink a direct hypernym for each loose word."""

    connected = {word for word in graph.words() if graph.neighbors(word)}
    by_theme: dict[str, list] = {}
    for lexeme in lexemes:
        by_theme.setdefault(lexeme.theme, []).append(lexeme)
    existing = {lexeme.lemma for lexeme in lexemes}
    additions = []
    forced = {}
    for theme, members in by_theme.items():
        alive = sum(1 for lexeme in members if lexeme.lemma in connected)
        if alive >= 6:
            continue
        for lexeme in members:
            if lexeme.lemma in connected or len(lexemes) + len(additions) >= 200:
                continue
            syn = chosen.get(lexeme.lemma)
            if syn is None:
                continue
            for relation, target in related_pairs(syn, relations, cache, wordnet):
                if "hyper" not in relation or "hypo" in relation:
                    continue
                if relation_weight(relation) != TAXONOMIC_WEIGHT:
                    continue
                head = _synset_head(target)
                if head is None or head in existing or head in forced:
                    continue
                if _find_synset(wordnet, head, "n", synset_id(target)) is None:
                    continue
                additions.append(Lexeme(head, theme, "n", ""))
                forced[head] = synset_id(target)
                existing.add(head)
                break
    return additions, forced


def _usable_head(lemma: str) -> bool:
    if lemma in _STOP_HEADS or " " in lemma or "-" in lemma:
        return False
    return 4 <= len(lemma) <= 14 and lemma.isalpha()


def _synset_head(syn) -> str | None:
    """The clue word for a synset: the name stem when it is one of the lemmas."""

    lemmas = [item for item in synset_lemma_list(syn) if _usable_head(item)]
    stem = synset_id(syn).casefold().split(".")[0]
    if stem in lemmas:
        return stem
    if not lemmas:
        return None
    return min(lemmas, key=lambda item: (len(item), item))


def _find_synset(wordnet, lemma: str, pos: str, synset_name: str):
    for syn in lookup_synsets(wordnet, lemma, pos):
        if synset_id(syn) == synset_name:
            return syn
    getter = getattr(wordnet, "get_synset_by_name", None)
    if getter is None:
        return None
    try:
        found = getter(synset_name)
    except Exception:
        return None
    if found is not None and lemma in synset_lemmas(found):
        return found
    return None


def _lexicon_only(graph: WordGraph, lexemes: list[Lexeme]) -> WordGraph:
    """Drop every node the builder invented. Keep a lexicon word even if it is loose."""

    keep = {lexeme.lemma for lexeme in lexemes}
    nodes = [graph.node(word) for word in graph.words() if word in keep]
    present = {node.word for node in nodes}
    for lexeme in lexemes:
        if lexeme.lemma in present:
            continue
        nodes.append(Node(lexeme.lemma, lexeme.theme, lexeme.pos, "", lexeme.gloss))
    edges = [edge for edge in graph.edges() if edge.source in keep and edge.target in keep]
    return WordGraph(nodes, edges)


def _apply_hand_links(graph: WordGraph, path: Path) -> WordGraph:
    """Connect each theme to its hub, then add the extra links from the file."""

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    nodes = [graph.node(word) for word in graph.words()]
    edges = list(graph.edges())
    linked = {frozenset((edge.source, edge.target)) for edge in edges}
    words = set(graph.words())

    def add(left: str, right: str, weight: int) -> None:
        if left not in words or right not in words or left == right:
            return
        pair = frozenset((left, right))
        if pair in linked:
            return
        linked.add(pair)
        edges.append(Edge(left, right, weight, "hand"))

    for theme, hub in data.get("theme_hubs", {}).items():
        for word in graph.words_in_theme(theme):
            add(str(hub), word, TAXONOMIC_WEIGHT)
    for item in data.get("links", []):
        add(str(item["source"]), str(item["target"]), int(item.get("weight", TAXONOMIC_WEIGHT)))
    return WordGraph(nodes, edges)


def _with_cohyponyms(graph: WordGraph, chosen: dict, relations: list[str]) -> WordGraph:
    """Link same-theme words that share a hypernym and do not already have an edge."""

    present = set(graph.words())
    groups: dict[str, set[str]] = {}
    for lemma, syn in chosen.items():
        if lemma not in present:
            continue
        for relation in relations:
            if "hyper" not in relation or "hypo" in relation:
                continue
            if relation_weight(relation) != TAXONOMIC_WEIGHT:
                continue
            try:
                targets = _as_synset_list(syn.get_related_synset(relation))
            except Exception:
                continue
            for target in targets:
                groups.setdefault(synset_id(target), set()).add(lemma)
    linked = {frozenset((edge.source, edge.target)) for edge in graph.edges()}
    extra: list[Edge] = []
    for members in groups.values():
        ordered = sorted(members, key=estonian_key)
        for index, left in enumerate(ordered):
            for right in ordered[index + 1 :]:
                if graph.theme_of(left) != graph.theme_of(right):
                    continue
                pair = frozenset((left, right))
                if pair in linked:
                    continue
                linked.add(pair)
                extra.append(Edge(left, right, ASSOCIATIVE_WEIGHT, "cohyponym"))
    if not extra:
        return graph
    nodes = [graph.node(word) for word in graph.words()]
    return WordGraph(nodes, list(graph.edges()) + extra)


def probe_report(lexemes: list[Lexeme], wordnet) -> str:
    try:
        graph = prepare_play_graph(lexemes, wordnet)
    except LexiconError as exc:
        return str(exc)
    lines = [graph_stats(graph)]
    cross = [edge for edge in graph.edges() if graph.is_cross_theme(edge.source, edge.target)]
    for edge in cross:
        lines.append(
            f"CROSS {edge.source} [{graph.theme_of(edge.source)}] — {edge.target} "
            f"[{graph.theme_of(edge.target)}] {edge.relation} {edge.weight}"
        )
    return "\n".join(lines)


def open_estonian_wordnet():
    try:
        from estnltk.wordnet import Wordnet
    except ImportError as exc:
        raise SystemExit(
            'estnltk is not installed. Install it with: pip install -e ".[wordnet]"'
        ) from exc
    import builtins

    previous_input = builtins.input
    builtins.input = lambda *args, **kwargs: "y"
    try:
        try:
            from estnltk import download

            download("wordnet")
        except Exception as exc:
            print(f"wordnet download helper skipped: {exc}", file=sys.stderr)
        return Wordnet()
    finally:
        builtins.input = previous_input


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the Codenames word graph from Estonian Wordnet.")
    parser.add_argument("--lexicon", type=str, default=str(default_lexicon_path()))
    parser.add_argument("--out", type=str, default=str(default_graph_path()))
    parser.add_argument("--probe", action="store_true", help="Print synset choices and do not write the graph.")
    args = parser.parse_args(argv)
    lexemes = load_lexicon(args.lexicon)
    wordnet = open_estonian_wordnet()
    if args.probe:
        print(probe_report(lexemes, wordnet))
        return
    try:
        graph = prepare_play_graph(lexemes, wordnet)
        validate_play_graph(graph)
    except (LexiconError, GraphShapeError) as exc:
        print(exc, file=sys.stderr)
        print(probe_report(lexemes, wordnet), file=sys.stderr)
        raise SystemExit(1) from exc
    save_graph(graph, args.out)
    print(graph_stats(graph))
    print(f"wrote {args.out}")


def _graph_from_choice(lexemes, chosen, relations, cache) -> WordGraph:
    # wordnet is only needed when related_pairs has not filled the cache yet.
    # edges_from_choice reads the cache and calls related_pairs, which needs wordnet
    # only on a cache miss. Pass a dummy via the closure already stored in cache.
    nodes = [
        Node(
            word=lexeme.lemma,
            theme=lexeme.theme,
            pos=lexeme.pos,
            synset=synset_id(chosen[lexeme.lemma]),
            gloss=lexeme.gloss,
        )
        for lexeme in lexemes
        if lexeme.lemma in chosen
    ]
    edges = edges_from_choice(lexemes, chosen, relations, cache, wordnet=None)
    return WordGraph(nodes, edges)


def _touched_lemmas(syn, relations, cache, wordnet) -> set[str]:
    touched = set(synset_lemmas(syn))
    for _relation, target in related_pairs(syn, relations, cache, wordnet):
        touched |= synset_lemmas(target)
    return touched


def _relation_names(wordnet) -> list[str]:
    names = getattr(wordnet, "all_relation_types", None)
    if names is None:
        return []
    found = names() if callable(names) else names
    return [str(name) for name in found]


def _get_synsets(wordnet, key) -> list:
    try:
        value = wordnet[key]
    except Exception:
        return []
    return _as_synset_list(value)


def _as_synset_list(value) -> list:
    if value is None or isinstance(value, (str, bytes)):
        return []
    if isinstance(value, (list, tuple)):
        return [item for item in value if _looks_like_synset(item)]
    if _looks_like_synset(value):
        return [value]
    try:
        items = list(value)
    except TypeError:
        return [value] if _looks_like_synset(value) else []
    return [item for item in items if _looks_like_synset(item)]


def _looks_like_synset(value) -> bool:
    return hasattr(value, "get_related_synset") or hasattr(value, "lemmas") or hasattr(value, "pos")
