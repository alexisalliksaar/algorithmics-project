"""Eight-word board whose legal scores can be recomputed by hand."""

from __future__ import annotations

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, Board
from codenames.graph import Edge, Node, WordGraph

# Board words and the three clues that are not on the board.
# Weights are all 2 (a taxonomic Wordnet link).
#
# loom touches koer, kass, hobune (friendly), hunt (enemy), madu (assassin).
# lemmikloom touches koer, kass (friendly) only.
# ilm touches vihm, lumi (neutral) only, so every k is illegal.
#
# Searched penalties 10 / 2 / 1:
#   loom k=1: 2 - 10 - 2 - 0 = -10
#   loom k=2: 4 - 10 - 2 - 0 = -8
#   loom k=3: 6 - 10 - 2 - 0 = -6
#   lemmikloom k=1: 2 - 0 - 0 - 0 = 2
#   lemmikloom k=2: 4 - 0 - 0 - 0 = 4
# Greedy penalties are zero, so loom k=3 scores 6 and wins, still touching madu.
# lemmikloom k=2 still beats its own k=1.


def hand_check_graph() -> WordGraph:
    nodes = [
        Node("loom", "loomad", "n", "loom.n.01", "elusolend"),
        Node("lemmikloom", "loomad", "n", "lemmikloom.n.01", "kodus peetav"),
        Node("ilm", "ilm", "n", "ilm.n.01", "atmosfäär"),
        Node("koer", "loomad", "n", "koer.n.01", "haugub"),
        Node("kass", "loomad", "n", "kass.n.01", "näugub"),
        Node("hobune", "loomad", "n", "hobune.n.01", "kabjaline"),
        Node("hunt", "loomad", "n", "hunt.n.01", "metsik"),
        Node("sai", "toit", "n", "sai.n.01", "nisujahu"),
        Node("vihm", "ilm", "n", "vihm.n.01", "sade"),
        Node("lumi", "ilm", "n", "lumi.n.01", "sade"),
        Node("madu", "loomad", "n", "madu.n.01", "roomaja"),
    ]
    edges = [
        Edge("loom", "koer", 2, "hypernym", "loom.n.01", "koer.n.01"),
        Edge("loom", "kass", 2, "hypernym", "loom.n.01", "kass.n.01"),
        Edge("loom", "hobune", 2, "hypernym", "loom.n.01", "hobune.n.01"),
        Edge("loom", "hunt", 2, "hypernym", "loom.n.01", "hunt.n.01"),
        Edge("loom", "madu", 2, "hypernym", "loom.n.01", "madu.n.01"),
        Edge("lemmikloom", "koer", 2, "hypernym", "lemmikloom.n.01", "koer.n.01"),
        Edge("lemmikloom", "kass", 2, "hypernym", "lemmikloom.n.01", "kass.n.01"),
        Edge("ilm", "vihm", 2, "hypernym", "ilm.n.01", "vihm.n.01"),
        Edge("ilm", "lumi", 2, "hypernym", "ilm.n.01", "lumi.n.01"),
    ]
    return WordGraph(nodes, edges)


def hand_check_board() -> Board:
    words = ("koer", "kass", "hobune", "hunt", "sai", "vihm", "lumi", "madu")
    roles = {
        "koer": FRIENDLY,
        "kass": FRIENDLY,
        "hobune": FRIENDLY,
        "hunt": ENEMY,
        "sai": ENEMY,
        "vihm": NEUTRAL,
        "lumi": NEUTRAL,
        "madu": ASSASSIN,
    }
    return Board(words=words, roles=roles, seed=0)
