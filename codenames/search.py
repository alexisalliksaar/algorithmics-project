"""Exhaustive neighborhood scoring for one Codenames clue."""

from __future__ import annotations

import time
from dataclasses import dataclass

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, ROLES, Board
from codenames.graph import WordGraph
from codenames.score import SEARCH_PENALTIES, Penalties, estonian_key, format_number, sort_key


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
    *, estonian: bool = False,
) -> tuple[ScoredClue, ...]:
    """Every legal (clue, k) pair. k is 1, 2, or 3 and needs that many friendly neighbors.

    ``weight_cap`` limits each edge before it is added to the friendly sum or to
    a penalty. The stored link still carries the graph weight. Greedy search,
    with every penalty at zero, may count any friendly neighbor. The optimal
    search counts a friendly neighbor only when its weight is strictly above
    the heaviest enemy link and at least three times the heaviest assassin link.
    """

    word_key = estonian_key if estonian else sort_key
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
                key=lambda link: (-scoring_weight(link.weight, weight_cap), word_key(link.word))
            )
        friendly = grouped[FRIENDLY]
        if estonian:
            # Original Wordnet rules charge per linked card, without a weight gate.
            countable = friendly
            enemy_penalty = penalties.enemy * len(grouped[ENEMY])
            neutral_penalty = penalties.neutral * len(grouped[NEUTRAL])
            assassin_penalty = penalties.assassin * len(grouped[ASSASSIN])
        else:
            countable = _countable_friendly(friendly, grouped[ENEMY], grouped[ASSASSIN], penalties)
            enemy_penalty = penalties.enemy * _weight_sum(grouped[ENEMY], weight_cap)
            neutral_penalty = penalties.neutral * _weight_sum(grouped[NEUTRAL], weight_cap)
            assassin_penalty = penalties.assassin * _weight_sum(grouped[ASSASSIN], weight_cap)
        links = tuple(link for role in ROLES for link in grouped[role])
        for k in (1, 2, 3):
            if len(countable) < k:
                continue
            counted_links = countable[:k]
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
    *, estonian: bool = False,
) -> ScanResult:
    """Pick the legal clue with the best score, then the smaller k, then the earlier lemma.

    The scan is one pass over clue candidates and their neighbor lists. Greedy
    search is this same function with every penalty set to zero.
    """

    start = time.perf_counter()
    legal = legal_clues(graph, board, penalties, weight_cap, estonian=estonian)
    seconds = time.perf_counter() - start
    word_key = estonian_key if estonian else sort_key
    clue = min(legal, key=lambda c: (-c.score, c.k, word_key(c.word)), default=None)
    return ScanResult(clue=clue, legal_count=len(legal), seconds=seconds, legal=legal)


def _countable_friendly(
    friendly: list[BoardLink],
    enemies: list[BoardLink],
    assassins: list[BoardLink],
    penalties: Penalties,
) -> list[BoardLink]:
    """Friendlies the clue may count, heaviest first.

    Greedy search counts every friendly neighbor. The optimal search keeps a
    friendly link only when it is strictly heavier than the heaviest enemy
    link, and at least three times the heaviest assassin link. A clue that
    wanted k = 3 then says 2 when the third friendly weight fails either test.
    """

    if penalties.assassin == 0 and penalties.enemy == 0 and penalties.neutral == 0:
        return friendly
    enemy_weight = max((link.weight for link in enemies), default=None)
    assassin_weight = max((link.weight for link in assassins), default=None)
    assassin_bar = None if assassin_weight is None else 3 * assassin_weight
    kept: list[BoardLink] = []
    for link in friendly:
        if enemy_weight is not None and link.weight <= enemy_weight:
            continue
        if assassin_bar is not None and link.weight < assassin_bar:
            continue
        kept.append(link)
    return kept


def _weight_sum(links: list[BoardLink], weight_cap: float | None) -> float:
    return sum(scoring_weight(link.weight, weight_cap) for link in links)
