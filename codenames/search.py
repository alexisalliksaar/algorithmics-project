"""Exhaustive and reverse neighborhood scoring for one Codenames clue."""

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


def _neighborhoods(graph: WordGraph, board: Board, reverse: bool):
    """Yield off-board clues with their incident board links in either direction."""
    on_board = set(board.words)
    if not reverse:
        for clue in graph.words():
            if clue not in on_board:
                yield clue, [BoardLink(n.word, n.weight, n.relation, board.role(n.word))
                             for n in graph.neighbors(clue) if n.word in on_board]
        return

    # Every legal clue touches a friendly card. Since the graph is undirected,
    # seed that union first, then attach the other roles only to those clues.
    candidates: dict[str, list[BoardLink]] = {}
    for role in (FRIENDLY, ENEMY, NEUTRAL, ASSASSIN):
        for word in board.words_with_role(role):
            for n in graph.neighbors(word):
                if role == FRIENDLY and n.word not in on_board:
                    candidates.setdefault(n.word, [])
                if n.word in candidates:
                    candidates[n.word].append(BoardLink(word, n.weight, n.relation, role))
    for clue in sorted(candidates, key=sort_key):
        yield clue, candidates[clue]


def ranking_key(clue: ScoredClue, estonian: bool):
    key = estonian_key if estonian else sort_key
    return -clue.score, clue.k, key(clue.word)


def legal_clues(
    graph: WordGraph,
    board: Board,
    penalties: Penalties,
    weight_cap: float | None = None,
    *, estonian: bool = False, strict: bool = False, reverse: bool = False,
) -> tuple[ScoredClue, ...]:
    """Every legal (clue, k) pair. k is 1, 2, or 3 and needs that many friendly neighbors.

    ``weight_cap`` limits each edge before it is added to the friendly sum or to
    a penalty. The stored link still carries the graph weight. Greedy search,
    with every penalty at zero, may count any friendly neighbor. The optimal
    search counts a friendly neighbor only when its weight is strictly above
    the heaviest enemy link and at least three times the heaviest assassin link.
    """

    word_key = estonian_key if estonian else sort_key
    found: list[ScoredClue] = []
    for clue, adjacent in _neighborhoods(graph, board, reverse):
        grouped: dict[str, list[BoardLink]] = {role: [] for role in ROLES}
        for link in adjacent:
            grouped[link.role].append(link)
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
        if strict:
            # Use raw associations, even when score contributions are capped.
            danger = max((x.weight for x in adjacent if x.role != FRIENDLY), default=0)
            countable = [x for x in countable if x.weight > danger]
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
    *, estonian: bool = False, strict: bool = False, reverse: bool = False,
) -> ScanResult:
    """Pick the legal clue with the best score, then the smaller k, then the earlier lemma.

    The scan is one pass over clue candidates and their neighbor lists. Greedy
    search is this same function with every penalty set to zero.
    """

    start = time.perf_counter()
    legal = legal_clues(graph, board, penalties, weight_cap, estonian=estonian,
                        strict=strict, reverse=reverse)
    clue = min(legal, key=lambda c: ranking_key(c, estonian), default=None)
    seconds = time.perf_counter() - start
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
