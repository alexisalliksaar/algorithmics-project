"""Write the demonstration notebooks. Run once from the project root."""

import sys
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent / "notebooks"
ROOT.mkdir(exist_ok=True)


def notebook(cells):
    book = nbf.v4.new_notebook()
    book.cells = cells
    return book


def md(source):
    return nbf.v4.new_markdown_cell(source)


def code(source):
    return nbf.v4.new_code_cell(source)


graph_slice = notebook(
    [
        md(
            """# Eleven slices of the word graph

Same-theme edges are drawn in gray. One cross-theme edge, taken from ConceptNet, is drawn in red. Every edge is labeled with its ConceptNet weight, and the red edge also shows the relation.

Each picture keeps the endpoint in the richer theme, up to five of its same-theme neighbors, and the other end of the cross-theme edge. The eleven pairs are the ones whose two themes together hold the most edges inside those themes. The first picture is saved to `figures/graph_slice.png`. The next ten are `figures/graph_slice_02.png` through `figures/graph_slice_11.png`."""
        ),
        code(
            """import matplotlib.pyplot as plt
import networkx as nx

from codenames.graph import load_graph, project_root
from codenames.score import format_number

graph = load_graph()
SLICE_COUNT = 11


def theme_richness(graph):
    richness = {theme: 0 for theme in graph.themes()}
    for edge in graph.edges():
        if graph.theme_of(edge.source) == graph.theme_of(edge.target):
            richness[graph.theme_of(edge.source)] += 1
    return richness


def ranked_cross_edges(graph, richness, count):
    \"\"\"One cross-theme edge per theme pair, richest pairs first.

    Inside a pair every edge has the same score, so the edge that appears
    first in the stored edge list is kept. That is the same tie the single
    slice used.
    \"\"\"

    first = {}
    for edge in graph.edges():
        if not graph.is_cross_theme(edge.source, edge.target):
            continue
        pair = tuple(sorted((graph.theme_of(edge.source), graph.theme_of(edge.target))))
        if pair not in first:
            first[pair] = (richness[pair[0]] + richness[pair[1]], edge)
    ranked = sorted(first.items(), key=lambda item: (-item[1][0], item[0]))
    return [edge for _pair, (_score, edge) in ranked[:count]]


def choose_nodes(graph, cross, richness):
    def theme_score(word):
        return richness[graph.theme_of(word)]

    anchor = max((cross.source, cross.target), key=theme_score)
    other = cross.target if anchor == cross.source else cross.source
    nodes = [anchor]
    for edge in graph.edges():
        if graph.is_cross_theme(edge.source, edge.target):
            continue
        if anchor not in (edge.source, edge.target):
            continue
        neighbor = edge.target if edge.source == anchor else edge.source
        if neighbor not in nodes:
            nodes.append(neighbor)
        if len(nodes) >= 6:
            break
    if other not in nodes:
        nodes.append(other)
    return graph.theme_of(anchor), nodes


def draw_slice(graph, cross, richness, path):
    theme, nodes = choose_nodes(graph, cross, richness)
    selected = set(nodes)
    same_edges = []
    cross_edges = []
    for edge in graph.edges():
        if edge.source not in selected or edge.target not in selected:
            continue
        if graph.is_cross_theme(edge.source, edge.target):
            cross_edges.append(edge)
        else:
            same_edges.append(edge)

    drawing = nx.Graph()
    drawing.add_nodes_from(nodes)
    drawing.add_edges_from((edge.source, edge.target) for edge in same_edges)
    drawing.add_edges_from((edge.source, edge.target) for edge in cross_edges)
    position = nx.spring_layout(drawing, seed=3, k=2.6)
    colors = ["#1565c0" if graph.theme_of(word) == theme else "#c62828" for word in drawing.nodes]
    label_box = {"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.9}

    plt.figure(figsize=(8, 6))
    nx.draw_networkx_nodes(drawing, position, node_color=colors, node_size=1600)
    nx.draw_networkx_labels(drawing, position, font_size=9, font_color="white")
    nx.draw_networkx_edges(
        drawing,
        position,
        edgelist=[(edge.source, edge.target) for edge in same_edges],
        width=1.6,
        edge_color="#5c6b7a",
    )
    nx.draw_networkx_edge_labels(
        drawing,
        position,
        edge_labels={(edge.source, edge.target): format_number(edge.weight) for edge in same_edges},
        font_size=8,
        font_color="#243140",
        bbox=label_box,
    )
    if cross_edges:
        nx.draw_networkx_edges(
            drawing,
            position,
            edgelist=[(edge.source, edge.target) for edge in cross_edges],
            width=2.4,
            edge_color="#c62828",
        )
        nx.draw_networkx_edge_labels(
            drawing,
            position,
            edge_labels={
                (edge.source, edge.target): f"{edge.relation} {format_number(edge.weight)}"
                for edge in cross_edges
            },
            font_size=8,
            font_color="#c62828",
            bbox=label_box,
        )
    other = cross.target if graph.theme_of(cross.source) == theme else cross.source
    plt.title(f"Same-theme edges in “{theme}”, cross-theme edge to {graph.theme_of(other)}")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.show()
    print(path)
    print(
        f"cross edge: {cross.source} ({graph.theme_of(cross.source)}) — "
        f"{cross.target} ({graph.theme_of(cross.target)}) "
        f"[{cross.relation} {format_number(cross.weight)}]"
    )


richness = theme_richness(graph)
cross_edges = ranked_cross_edges(graph, richness, SLICE_COUNT)
if not cross_edges:
    raise RuntimeError("the graph has no cross-theme edge")

figures = project_root() / "figures"
figures.mkdir(exist_ok=True)
for index, cross in enumerate(cross_edges, start=1):
    name = "graph_slice.png" if index == 1 else f"graph_slice_{index:02d}.png"
    draw_slice(graph, cross, richness, figures / name)
"""
        ),
    ]
)

hand_check = notebook(
    [
        md(
            """# Hand check on eight words

Friendly words: dog, cat, horse. Enemy: wolf, bread. Neutral: rain, snow. Assassin: snake.

`animal` touches the three friendly words (weight 2 each), wolf, and the assassin.
`pet` touches only dog and cat.
`weather` touches only the two neutral words, so both of its counts are illegal.

Score = friendly sum − assassin factor × assassin edge − enemy factor × each enemy edge − neutral factor × each neutral edge.

The factors are 10, 2, and 1, the non-friendly factor x = 1. Every edge on this board weighs 2, so those subtractions are 20, 4, and 2. Greedy factors are all zero.
Ties would prefer the smaller count, then alphabetical order."""
        ),
        code(
            """from codenames.hand_check import hand_check_board, hand_check_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES
from codenames.search import search_clues

graph = hand_check_graph()
board = hand_check_board()
print("Board")
for word in board.words:
    print(f"  {word}: {board.role(word)}")


def show(title, penalties):
    result = search_clues(graph, board, penalties)
    print()
    print(title)
    print(f"{'clue':<12} {'k':>2}  arithmetic")
    for clue in result.legal:
        print(f"{clue.word:<12} {clue.k:>2}  {clue.arithmetic()}")
    winner = result.clue
    print(f"winner: {winner.word} {winner.k}")
    print(winner.grouped_text())


show("Searched", SEARCH_PENALTIES)
show("Greedy", GREEDY_PENALTIES)
"""
        ),
    ]
)

one_turn = notebook(
    [
        md(
            """# One turn

The field operative is a person. Roles stay hidden until the guesses are in.
The board is a random draw from the ten most connected themes, the same baseline as the experiment. The searched clue uses the non-friendly factor x = 1: a neutral edge costs its weight, an enemy costs twice that, and the assassin costs ten times. Each edge contributes at most 5.
The greedy clue only maximizes the friendly sum; the reveal still shows which dangerous words it touches.

Replace the guess list with your own words, then run the later cells again."""
        ),
        code(
            """from IPython.display import HTML, display

from codenames.board import make_board
from codenames.display import board_html, comparison_html, guess_html
from codenames.experiment import MOST_CONNECTED_TEN
from codenames.graph import load_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES, WEIGHT_CAP
from codenames.search import search_clues

graph = load_graph()
penalties = SEARCH_PENALTIES
picked = None
for seed in range(20):
    candidate = make_board(graph, seed, themes=MOST_CONNECTED_TEN, even=False)
    searched = search_clues(graph, candidate, penalties, WEIGHT_CAP)
    greedy = search_clues(graph, candidate, GREEDY_PENALTIES, WEIGHT_CAP)
    if (
        searched.clue
        and greedy.clue
        and greedy.clue.touches_assassin
        and not searched.clue.touches_assassin
    ):
        picked = (seed, candidate, searched, greedy)
        break
if picked is None:
    for seed in range(20):
        candidate = make_board(graph, seed, themes=MOST_CONNECTED_TEN, even=False)
        searched = search_clues(graph, candidate, penalties, WEIGHT_CAP)
        if searched.clue is None:
            continue
        greedy = search_clues(graph, candidate, GREEDY_PENALTIES, WEIGHT_CAP)
        picked = (seed, candidate, searched, greedy)
        break
if picked is None:
    raise RuntimeError("none of seeds 0..19 has a legal clue")

seed, board, searched, greedy = picked
print(f"seed {seed}")
print(f"legal (clue, count) pairs: {searched.legal_count}")
print(f"searched scan: {searched.seconds * 1000:.2f} ms")
clue = searched.clue
print(f"clue: {clue.word} {clue.k}")
display(HTML(board_html(board, reveal=False)))
"""
        ),
        md("Type the words you want to uncover. The list below is only a starting example: the friendly words the searched clue counted."),
        code(
            """guesses = list(searched.clue.counted_friendly)
guesses
"""
        ),
        code(
            """display(HTML(guess_html(board, guesses)))
"""
        ),
        md("Reveal the roles, the greedy clue, and both neighbor lists. A star marks a friendly word that was counted in the sum."),
        code(
            """display(HTML(board_html(board, reveal=True)))
display(HTML(comparison_html(searched.clue, greedy.clue)))
"""
        ),
    ]
)

experiment = notebook(
    [
        md(
            """# Ten themes, non-friendly factor 1

Each board draws 25 lexicon words at random from the ten most connected themes: animals, body, clothes, food, home, kitchen, music, nature, school, and weather. A theme may contribute no cards. The seeds are 23–42, the first block of 20 in which at least three greedy clues touch the assassin. This is the baseline for the game and for the comparison with the greedy clue.

The searched clue uses the non-friendly factor x = 1. A neutral edge costs 1 times its weight, an enemy costs 2, and the assassin costs 10. The second table halves x from that baseline. For each seed the first table records the searched clue and the greedy clue, the heaviest assassin, enemy, and neutral edges, the sum of the friendly words it counts, whether the two clues differ, and the measured search time. The two counts are how often the greedy clue touches the assassin while the searched clue does not, and how often the searched clue still covers at least two friendly words. Each edge contributes at most 5. The graph still stores the ConceptNet weight."""
        ),
        code(
            """from codenames.experiment import (
    MOST_CONNECTED_TEN,
    format_factor_analysis,
    format_summary,
    run_experiment,
    run_factor_analysis,
)
from codenames.graph import load_graph
from codenames.score import WEIGHT_CAP

graph = load_graph()
report = run_experiment(
    graph, seeds=range(23, 43), weight_cap=WEIGHT_CAP, themes=MOST_CONNECTED_TEN, even=False
)
print(format_summary(report))
print()
print(
    format_factor_analysis(
        run_factor_analysis(
            graph, seeds=range(23, 43), weight_cap=WEIGHT_CAP, themes=MOST_CONNECTED_TEN, even=False
        )
    )
)
"""
        ),
        md(
            """# Same boards, clue by clue

These are the same boards as the table above: seeds 23–42, each a random draw of 25 lexicon words from the ten most connected themes. A theme may contribute no cards. The search is the same, and each edge still contributes at most 5. When a weight is above 5, the line shows the capped value, then the original weight.

`sum` is the capped total of the friendly words the clue counts. Under each clue, the friendly, assassin, enemy, and neutral neighbors are listed with the weight of the edge that reaches them. A star marks a friendly word counted in the sum. The counts above the boards are how often each clue says 1, 2, or 3, and how often the greedy clue has an assassin, enemy, or neutral neighbor."""
        ),
        code(
            """from codenames.experiment import MOST_CONNECTED_TEN, format_connected, run_connected_experiment
from codenames.graph import load_graph
from codenames.score import WEIGHT_CAP

graph = load_graph()
print(
    format_connected(
        run_connected_experiment(
            graph,
            seeds=range(23, 43),
            weight_cap=WEIGHT_CAP,
            themes=MOST_CONNECTED_TEN,
            even=False,
        )
    )
)
"""
        ),
    ]
)

books = (
    ("graph_slice.ipynb", graph_slice),
    ("hand_check.ipynb", hand_check),
    ("one_turn.ipynb", one_turn),
    ("experiment.ipynb", experiment),
)
chosen = set(sys.argv[1:])
for name, book in books:
    if chosen and name not in chosen:
        continue
    path = ROOT / name
    nbf.write(book, path)
    print(path)
