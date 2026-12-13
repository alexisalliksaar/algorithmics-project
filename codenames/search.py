"""Exhaustive neighborhood scoring for one Codenames clue."""

from __future__ import annotations

import time
from dataclasses import dataclass

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, ROLES, Board
from codenames.graph import WordGraph
from codenames.score import SEARCH_PENALTIES, Penalties, estonian_key


@dataclass(frozen=True)
class BoardLink:
    word: str
    weight: int
    relation: str
    role: str


@dataclass(frozen=True)
class ScoredClue:
    word: str
    k: int
    score: int
    friendly_sum: int
    assassin_penalty: int
    enemy_penalty: int
    neutral_penalty: int
    counted_friendly: tuple[str, ...]
    links: tuple[BoardLink, ...]

    @property
    def touches_assassin(self) -> bool:
        return any(link.role == ASSASSIN for link in self.links)

    def links_for(self, role: str) -> tuple[BoardLink, ...]:
        return tuple(link for link in self.links if link.role == role)

    def arithmetic(self) -> str:
        return (
            f"{self.friendly_sum} - {self.assassin_penalty} - {self.enemy_penalty} "
            f"- {self.neutral_penalty} = {self.score}"
        )

    def grouped_text(self) -> str:
        lines = []
        for role in ROLES:
            parts = []
            for link in self.links_for(role):
                counted = " *" if link.word in self.counted_friendly else ""
                parts.append(f"{link.word} ({link.weight}{counted})")
            shown = ", ".join(parts) if parts else "—"
            lines.append(f"{role}: {shown}")
        return "\n".join(lines)


@dataclass(frozen=True)
class ScanResult:
    clue: ScoredClue | None
    legal_count: int
    seconds: float
    legal: tuple[ScoredClue, ...]


def legal_clues(graph: WordGraph, board: Board, penalties: Penalties) -> tuple[ScoredClue, ...]:
    """Every legal (clue, k) pair. k is 1, 2, or 3 and needs that many friendly neighbors."""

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
            grouped[role].sort(key=lambda link: (-link.weight, estonian_key(link.word)))
        friendly = grouped[FRIENDLY]
        enemy_penalty = len(grouped[ENEMY]) * penalties.enemy
        neutral_penalty = len(grouped[NEUTRAL]) * penalties.neutral
        assassin_penalty = penalties.assassin if grouped[ASSASSIN] else 0
        links = tuple(link for role in ROLES for link in grouped[role])
        for k in (1, 2, 3):
            if len(friendly) < k:
                continue
            counted_links = friendly[:k]
            friendly_sum = sum(link.weight for link in counted_links)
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
) -> ScanResult:
    """Pick the legal clue with the best score, then the smaller k, then the earlier lemma.

    The scan is one pass over clue candidates and their neighbor lists. Greedy
    search is this same function with every penalty set to zero.
    """

    start = time.perf_counter()
    legal = legal_clues(graph, board, penalties)
    seconds = time.perf_counter() - start
    clue = min(legal, key=_rank) if legal else None
    return ScanResult(clue=clue, legal_count=len(legal), seconds=seconds, legal=legal)


def _rank(clue: ScoredClue) -> tuple[int, int, tuple[int, ...]]:
    return (-clue.score, clue.k, estonian_key(clue.word))
