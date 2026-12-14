"""Write the demonstration notebooks. Run once from the project root."""

import nbformat as nbf
from pathlib import Path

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
            """# A slice of the word graph

Same-theme edges are drawn in gray. One cross-theme edge, taken from ConceptNet, is drawn in red and labeled with the relation. The picture is saved to `figures/graph_slice.png`."""
        ),
        code(
            """from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx

from codenames.graph import load_graph, project_root

graph = load_graph()


def choose_slice(graph):
    cross_edges = [edge for edge in graph.edges() if graph.is_cross_theme(edge.source, edge.target)]
    if not cross_edges:
        raise RuntimeError("the graph has no cross-theme edge")

    richness = {theme: 0 for theme in graph.themes()}
    for edge in graph.edges():
        if graph.theme_of(edge.source) == graph.theme_of(edge.target):
            richness[graph.theme_of(edge.source)] += 1

    def theme_richness(word):
        return richness[graph.theme_of(word)]

    cross = max(cross_edges, key=lambda edge: theme_richness(edge.source) + theme_richness(edge.target))
    anchor = max((cross.source, cross.target), key=theme_richness)
    other = cross.target if anchor == cross.source else cross.source
    theme = graph.theme_of(anchor)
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
    return theme, nodes, cross


theme, nodes, cross = choose_slice(graph)
selected = set(nodes)
same_edges = []
cross_edges = []
for edge in graph.edges():
    if edge.source not in selected or edge.target not in selected:
        continue
    if graph.is_cross_theme(edge.source, edge.target):
        cross_edges.append((edge.source, edge.target, edge.relation))
    else:
        same_edges.append((edge.source, edge.target))

drawing = nx.Graph()
drawing.add_nodes_from(nodes)
drawing.add_edges_from((left, right) for left, right in same_edges)
drawing.add_edges_from((left, right) for left, right, _relation in cross_edges)
position = nx.spring_layout(drawing, seed=3, k=2.4)
colors = ["#1565c0" if graph.theme_of(word) == theme else "#c62828" for word in drawing.nodes]

plt.figure(figsize=(8, 6))
nx.draw_networkx_nodes(drawing, position, node_color=colors, node_size=1600)
nx.draw_networkx_labels(drawing, position, font_size=9, font_color="white")
nx.draw_networkx_edges(drawing, position, edgelist=same_edges, width=1.6, edge_color="#5c6b7a")
if cross_edges:
    nx.draw_networkx_edges(
        drawing,
        position,
        edgelist=[(left, right) for left, right, _relation in cross_edges],
        width=2.4,
        edge_color="#c62828",
    )
    nx.draw_networkx_edge_labels(
        drawing,
        position,
        edge_labels={(left, right): relation for left, right, relation in cross_edges},
        font_color="#c62828",
    )
plt.title(f"Same-theme edges in “{theme}”, cross-theme edge in red")
plt.axis("off")
plt.tight_layout()
figures = project_root() / "figures"
figures.mkdir(exist_ok=True)
output = figures / "graph_slice.png"
plt.savefig(output, dpi=150)
plt.show()
print(output)
if cross is not None:
    print(
        f"cross edge: {cross.source} ({graph.theme_of(cross.source)}) — "
        f"{cross.target} ({graph.theme_of(cross.target)}) [{cross.relation}]"
    )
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

The factors are 5, 2, and 0.5. Every edge on this board weighs 2, so those subtractions are 10, 4, and 1. Greedy factors are all zero.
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
The searched clue is the one that pays the assassin, enemy, and neutral penalties.
The greedy clue only maximizes the friendly sum; the reveal still shows which dangerous words it touches.

Replace the guess list with your own words, then run the later cells again."""
        ),
        code(
            """from IPython.display import HTML, display

from codenames.board import make_board
from codenames.display import board_html, comparison_html, guess_html
from codenames.graph import load_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES
from codenames.search import search_clues

graph = load_graph()
penalties = SEARCH_PENALTIES
picked = None
for seed in range(20):
    candidate = make_board(graph, seed)
    searched = search_clues(graph, candidate, penalties)
    greedy = search_clues(graph, candidate, GREEDY_PENALTIES)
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
        candidate = make_board(graph, seed)
        searched = search_clues(graph, candidate, penalties)
        if searched.clue is None:
            continue
        greedy = search_clues(graph, candidate, GREEDY_PENALTIES)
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
            """# Twenty seeded boards

For each seed the table records the searched clue and the greedy clue, whether each touches the assassin, how many friendly words it covers, how many `(clue, count)` pairs were legal, and the measured search time.

The two poster counts are how often the greedy clue touches the assassin while the searched clue does not, and how often the searched clue still covers at least two friendly words. The second table rescores the same boards with one multiplier x: a neutral edge costs x, an enemy costs 2x, and the assassin costs 10x. x starts at 0.5 and each row halves it. Each role shows how often the greedy clue and the optimal clue touch a card of that role. Mean k is the average count each clue gives. Differs is how often the two clues are not the same word and count. Each edge contributes at most 5 to the friendly sum and to the penalties. The graph still stores the ConceptNet weight."""
        ),
        code(
            """from codenames.experiment import format_factor_analysis, format_summary, run_experiment, run_factor_analysis
from codenames.graph import load_graph
from codenames.score import WEIGHT_CAP

graph = load_graph()
report = run_experiment(graph, seeds=range(20), weight_cap=WEIGHT_CAP)
print(format_summary(report))
print()
print(format_factor_analysis(run_factor_analysis(graph, seeds=range(20), weight_cap=WEIGHT_CAP)))
"""
        ),
        md(
            """# Seven lexicon themes

Each board below is drawn from 7 of the 14 lexicon themes, chosen by the seed. A theme then contributes three or four cards, so more of the words share an edge. Each edge contributes at most 5, the same cap as the twenty-board table. When a weight is above 5, the line shows the capped value, then the original weight.

`sum` is the capped total of the friendly words the clue counts. Under each clue, the friendly, assassin, enemy, and neutral neighbors are listed with the weight of the edge that reaches them. A star marks a friendly word counted in the sum. The counts above the boards are how often each clue says 1, 2, or 3, and how often the greedy clue has an assassin, enemy, or neutral neighbor."""
        ),
        code(
            """from codenames.experiment import format_connected, run_connected_experiment
from codenames.graph import load_graph
from codenames.score import WEIGHT_CAP

graph = load_graph()
print(format_connected(run_connected_experiment(graph, seeds=range(20), weight_cap=WEIGHT_CAP)))
"""
        ),
    ]
)

experiment_cap = notebook(
    [
        md(
            """# Seven lexicon themes, edge cap 5

The boards are the same seven-theme boards as in `experiment.ipynb`. Each edge contributes at most 5 to the friendly sum and to the assassin, enemy, and neutral penalties. The graph still stores the ConceptNet weight. When that weight is above 5, the line shows the capped value, then the original weight.

`sum` is the capped total of the friendly words the clue counts. A star marks a friendly word counted in that sum. The counts above the boards are how often each clue says 1, 2, or 3, and how often the greedy clue has an assassin, enemy, or neutral neighbor."""
        ),
        code(
            """from codenames.experiment import format_connected, run_connected_experiment
from codenames.graph import load_graph
from codenames.score import WEIGHT_CAP

graph = load_graph()
print(format_connected(run_connected_experiment(graph, seeds=range(20), weight_cap=WEIGHT_CAP)))
"""
        ),
    ]
)

for name, book in (
    ("graph_slice.ipynb", graph_slice),
    ("hand_check.ipynb", hand_check),
    ("one_turn.ipynb", one_turn),
    ("experiment.ipynb", experiment),
    ("experiment_cap.ipynb", experiment_cap),
):
    path = ROOT / name
    nbf.write(book, path)
    print(path)
