"""Exhaustive neighborhood scoring for one Codenames clue."""

from __future__ import annotations

import time
from dataclasses import dataclass

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, ROLES, Board
from codenames.graph import WordGraph
from codenames.score import SEARCH_PENALTIES, Penalties, format_number, sort_key


@dataclass(frozen=True)
class BoardLink:
    word: str
    weight: float
    relation: str
    role: str


@dataclass(frozen=True)
class ScoredClue:
    word: str
    k: int
    score: float
    friendly_sum: float
    assassin_penalty: float
    enemy_penalty: float
    neutral_penalty: float
    counted_friendly: tuple[str, ...]
    links: tuple[BoardLink, ...]

    @property
    def touches_assassin(self) -> bool:
        return any(link.role == ASSASSIN for link in self.links)

    def links_for(self, role: str) -> tuple[BoardLink, ...]:
        return tuple(link for link in self.links if link.role == role)

    def arithmetic(self) -> str:
        return (
            f"{format_number(self.friendly_sum)} - {format_number(self.assassin_penalty)} "
            f"- {format_number(self.enemy_penalty)} - {format_number(self.neutral_penalty)} "
            f"= {format_number(self.score)}"
        )

    def grouped_text(self) -> str:
        lines = []
        for role in ROLES:
            parts = []
            for link in self.links_for(role):
                counted = " *" if link.word in self.counted_friendly else ""
                parts.append(f"{link.word} ({format_number(link.weight)}{counted})")
            shown = ", ".join(parts) if parts else "—"
            lines.append(f"{role}: {shown}")
        return "\n".join(lines)


@dataclass(frozen=True)
class ScanResult:
    clue: ScoredClue | None
    legal_count: int
    seconds: float
    legal: tuple[ScoredClue, ...]


def scoring_weight(weight: float, cap: float | None) -> float:
    """Weight used in the score. ``cap`` limits one edge; ``None`` leaves it unchanged."""

    if cap is None:
        return weight
    return min(weight, cap)


def legal_clues(
    graph: WordGraph,
    board: Board,
    penalties: Penalties,
    weight_cap: float | None = None,
) -> tuple[ScoredClue, ...]:
    """Every legal (clue, k) pair. k is 1, 2, or 3 and needs that many friendly neighbors.

    ``weight_cap`` limits each edge before it is added to the friendly sum or to
    a penalty. The stored link still carries the graph weight.
    """

    on_board = set(board.words)
    found: list[ScoredClue] = []
    for clue in graph.words():
        if clue in on_board:
            continue
        grouped: dict[str, list[BoardLink]] = {role: [] for role in ROLES}
        for neighbor in graph.neighbors(clue):
            if neighbor.word not in on_board:
                continue
            role = board.role(neighbor.word)
            grouped[role].append(BoardLink(neighbor.word, neighbor.weight, neighbor.relation, role))
        for role in ROLES:
            grouped[role].sort(
                key=lambda link: (-scoring_weight(link.weight, weight_cap), sort_key(link.word))
            )
        friendly = grouped[FRIENDLY]
        enemy_penalty = penalties.enemy * _weight_sum(grouped[ENEMY], weight_cap)
        neutral_penalty = penalties.neutral * _weight_sum(grouped[NEUTRAL], weight_cap)
        assassin_penalty = penalties.assassin * _weight_sum(grouped[ASSASSIN], weight_cap)
        links = tuple(link for role in ROLES for link in grouped[role])
        for k in (1, 2, 3):
            if len(friendly) < k:
                continue
            counted_links = friendly[:k]
            friendly_sum = _weight_sum(counted_links, weight_cap)
            found.append(
                ScoredClue(
                    word=clue,
                    k=k,
                    score=friendly_sum - assassin_penalty - enemy_penalty - neutral_penalty,
                    friendly_sum=friendly_sum,
                    assassin_penalty=assassin_penalty,
                    enemy_penalty=enemy_penalty,
                    neutral_penalty=neutral_penalty,
                    counted_friendly=tuple(link.word for link in counted_links),
                    links=links,
                )
            )
    return tuple(found)


def search_clues(
    graph: WordGraph,
    board: Board,
    penalties: Penalties = SEARCH_PENALTIES,
    weight_cap: float | None = None,
) -> ScanResult:
    """Pick the legal clue with the best score, then the smaller k, then the earlier lemma.

    The scan is one pass over clue candidates and their neighbor lists. Greedy
    search is this same function with every penalty set to zero.
    """

    start = time.perf_counter()
    legal = legal_clues(graph, board, penalties, weight_cap)
    seconds = time.perf_counter() - start
    clue = min(legal, key=_rank) if legal else None
    return ScanResult(clue=clue, legal_count=len(legal), seconds=seconds, legal=legal)


def _weight_sum(links: list[BoardLink], weight_cap: float | None) -> float:
    return sum(scoring_weight(link.weight, weight_cap) for link in links)


def _rank(clue: ScoredClue) -> tuple[float, int, str]:
    return (-clue.score, clue.k, sort_key(clue.word))
