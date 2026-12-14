"""Eight-word board whose legal scores can be recomputed by hand."""

from __future__ import annotations

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, Board
from codenames.graph import Edge, Node, WordGraph

# Board words and the three clues that are not on the board.
# Weights are all 2.
#
# animal touches dog, cat, horse (friendly), wolf (enemy), snake (assassin).
# pet touches dog, cat (friendly) only.
# weather touches rain, snow (neutral) only, so every k is illegal.
#
# Factors are 5, 2, and 0.5, each times the edge weight. Every edge weighs 2,
# so the subtractions are 10, 4, and 1:
#   animal k=1: 2 - 10 - 4 - 0 = -12
#   animal k=2: 4 - 10 - 4 - 0 = -10
#   animal k=3: 6 - 10 - 4 - 0 = -8
#   pet k=1: 2 - 0 - 0 - 0 = 2
#   pet k=2: 4 - 0 - 0 - 0 = 4
# Greedy penalties are zero, so animal k=3 scores 6 and wins, still touching snake.
# pet k=2 still beats its own k=1.


def hand_check_graph() -> WordGraph:
    nodes = [
        Node("animal", "animals", "n", "", "living being"),
        Node("pet", "animals", "n", "", "kept at home"),
        Node("weather", "weather", "n", "", "atmosphere"),
        Node("dog", "animals", "n", "", "barks"),
        Node("cat", "animals", "n", "", "meows"),
        Node("horse", "animals", "n", "", "hoofed"),
        Node("wolf", "animals", "n", "", "wild"),
        Node("bread", "food", "n", "", "baked"),
        Node("rain", "weather", "n", "", "falling water"),
        Node("snow", "weather", "n", "", "winter"),
        Node("snake", "animals", "n", "", "reptile"),
    ]
    edges = [
        Edge("animal", "dog", 2, "IsA"),
        Edge("animal", "cat", 2, "IsA"),
        Edge("animal", "horse", 2, "IsA"),
        Edge("animal", "wolf", 2, "IsA"),
        Edge("animal", "snake", 2, "IsA"),
        Edge("pet", "dog", 2, "IsA"),
        Edge("pet", "cat", 2, "IsA"),
        Edge("weather", "rain", 2, "IsA"),
        Edge("weather", "snow", 2, "IsA"),
    ]
    return WordGraph(nodes, edges)


def hand_check_board() -> Board:
    words = ("dog", "cat", "horse", "wolf", "bread", "rain", "snow", "snake")
    roles = {
        "dog": FRIENDLY,
        "cat": FRIENDLY,
        "horse": FRIENDLY,
        "wolf": ENEMY,
        "bread": ENEMY,
        "rain": NEUTRAL,
        "snow": NEUTRAL,
        "snake": ASSASSIN,
    }
    return Board(words=words, roles=roles, seed=0)
