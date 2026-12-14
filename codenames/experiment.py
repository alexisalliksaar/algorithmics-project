"""Seeded boards: greedy coverage against the penalized search."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, make_board
from codenames.graph import WordGraph
from codenames.score import (
    ASSASSIN_RATIO,
    ENEMY_RATIO,
    GREEDY_PENALTIES,
    NON_FRIENDLY_FACTORS,
    SEARCH_PENALTIES,
    Penalties,
    format_factor,
    format_number,
    non_friendly_penalties,
)
from codenames.search import ScoredClue, scoring_weight, search_clues

CONNECTED_THEMES = 7
# The sets with the most edges inside and between them. See local_examples.txt.
MOST_CONNECTED_SEVEN = (
    "animals",
    "body",
    "clothes",
    "food",
    "home",
    "kitchen",
    "nature",
)
MOST_CONNECTED_TEN = (
    "animals",
    "body",
    "clothes",
    "food",
    "home",
    "kitchen",
    "music",
    "nature",
    "school",
    "weather",
)
LEXICON_THEMES = (
    "animals",
    "body",
    "clothes",
    "food",
    "home",
    "kitchen",
    "music",
    "nature",
    "school",
    "sport",
    "transport",
    "travel",
    "weather",
    "work",
)
_LINK_ROLES = (FRIENDLY, ASSASSIN, ENEMY, NEUTRAL)


@dataclass(frozen=True)
class TurnRecord:
    seed: int
    greedy_clue: str | None
    greedy_k: int | None
    greedy_friendly: int
    greedy_touches_assassin: bool
    greedy_touches_enemy: bool
    greedy_touches_neutral: bool
    searched_clue: str | None
    searched_k: int | None
    searched_friendly: int
    searched_touches_assassin: bool
    searched_touches_enemy: bool
    searched_touches_neutral: bool
    searched_assassin_weight: float | None
    searched_enemy_weight: float | None
    searched_neutral_weight: float | None
    searched_sum: float | None
    greedy_assassin_weight: float | None
    greedy_enemy_weight: float | None
    greedy_neutral_weight: float | None
    greedy_sum: float | None
    searched_seconds: float
    greedy_seconds: float


@dataclass(frozen=True)
class ExperimentReport:
    turns: tuple[TurnRecord, ...]
    weight_cap: float | None = None

    @property
    def greedy_hits_assassin_searched_does_not(self) -> int:
        """Boards where a found greedy clue hits the assassin and the searched clue does not."""

        return sum(
            1
            for turn in self.turns
            if turn.greedy_clue is not None
            and turn.searched_clue is not None
            and turn.greedy_touches_assassin
            and not turn.searched_touches_assassin
        )

    @property
    def searched_covers_at_least_two(self) -> int:
        return sum(1 for turn in self.turns if turn.searched_friendly >= 2)


def run_experiment(
    graph: WordGraph,
    seeds: Iterable[int] = range(20),
    penalties: Penalties = SEARCH_PENALTIES,
    weight_cap: float | None = None,
    themes: Iterable[str] | None = None,
    even: bool = True,
) -> ExperimentReport:
    """Score each seed. ``weight_cap`` limits one edge in the friendly sum and in each penalty.

    ``themes`` draws every board from that fixed list. With ``even`` false the
    25 words are a uniform draw, so a theme may be absent.
    """

    pool = None if themes is None else tuple(themes)
    turns: list[TurnRecord] = []
    for seed in seeds:
        board = _board_for(graph, seed, pool, even)
        searched = search_clues(graph, board, penalties, weight_cap)
        greedy = search_clues(graph, board, GREEDY_PENALTIES, weight_cap)
        greedy_pairs = {(clue.word, clue.k) for clue in greedy.legal}
        if any((clue.word, clue.k) not in greedy_pairs for clue in searched.legal):
            raise RuntimeError(f"seed {seed}: the searched scan invented a clue the greedy scan lacks")
        turns.append(
            TurnRecord(
                seed=seed,
                greedy_clue=None if greedy.clue is None else greedy.clue.word,
                greedy_k=None if greedy.clue is None else greedy.clue.k,
                greedy_friendly=0 if greedy.clue is None else greedy.clue.k,
                greedy_touches_assassin=bool(greedy.clue and greedy.clue.touches_assassin),
                greedy_touches_enemy=_touches(greedy.clue, ENEMY),
                greedy_touches_neutral=_touches(greedy.clue, NEUTRAL),
                searched_clue=None if searched.clue is None else searched.clue.word,
                searched_k=None if searched.clue is None else searched.clue.k,
                searched_friendly=0 if searched.clue is None else searched.clue.k,
                searched_touches_assassin=bool(searched.clue and searched.clue.touches_assassin),
                searched_touches_enemy=_touches(searched.clue, ENEMY),
                searched_touches_neutral=_touches(searched.clue, NEUTRAL),
                searched_assassin_weight=_top_weight(searched.clue, ASSASSIN),
                searched_enemy_weight=_top_weight(searched.clue, ENEMY),
                searched_neutral_weight=_top_weight(searched.clue, NEUTRAL),
                searched_sum=None if searched.clue is None else searched.clue.friendly_sum,
                greedy_assassin_weight=_top_weight(greedy.clue, ASSASSIN),
                greedy_enemy_weight=_top_weight(greedy.clue, ENEMY),
                greedy_neutral_weight=_top_weight(greedy.clue, NEUTRAL),
                greedy_sum=None if greedy.clue is None else greedy.clue.friendly_sum,
                searched_seconds=searched.seconds,
                greedy_seconds=greedy.seconds,
            )
        )
    return ExperimentReport(tuple(turns), weight_cap=weight_cap)


@dataclass(frozen=True)
class FactorRecord:
    """One non-friendly multiplier. Neutral costs x, enemy 2x, assassin 10x."""

    factor: float
    greedy_assassin: int
    optimal_assassin: int
    greedy_enemy: int
    optimal_enemy: int
    greedy_neutral: int
    optimal_neutral: int
    mean_k_greedy: float
    mean_k_optimal: float
    differs_from_greedy: int
    boards: int


def run_factor_analysis(
    graph: WordGraph,
    factors: Iterable[float] = NON_FRIENDLY_FACTORS,
    seeds: Iterable[int] = range(20),
    weight_cap: float | None = None,
    themes: Iterable[str] | None = None,
    even: bool = True,
) -> tuple[FactorRecord, ...]:
    """Rescore the boards at each non-friendly multiplier.

    ``weight_cap`` is the same cap as the main scan. Greedy penalties stay zero,
    so its hit counts do not change with the multiplier. ``themes`` and ``even``
    match ``run_experiment``.
    """

    seed_list = tuple(seeds)
    rows: list[FactorRecord] = []
    for factor in factors:
        report = run_experiment(
            graph,
            seed_list,
            non_friendly_penalties(factor),
            weight_cap,
            themes,
            even,
        )
        turns = report.turns
        differs = sum(
            1
            for turn in turns
            if (turn.searched_clue, turn.searched_k) != (turn.greedy_clue, turn.greedy_k)
        )
        rows.append(
            FactorRecord(
                factor=float(factor),
                greedy_assassin=_count(turns, "greedy_touches_assassin"),
                optimal_assassin=_count(turns, "searched_touches_assassin"),
                greedy_enemy=_count(turns, "greedy_touches_enemy"),
                optimal_enemy=_count(turns, "searched_touches_enemy"),
                greedy_neutral=_count(turns, "greedy_touches_neutral"),
                optimal_neutral=_count(turns, "searched_touches_neutral"),
                mean_k_greedy=_mean_k(turns, "greedy_k"),
                mean_k_optimal=_mean_k(turns, "searched_k"),
                differs_from_greedy=differs,
                boards=len(turns),
            )
        )
    return tuple(rows)


def format_factor_analysis(rows: Iterable[FactorRecord]) -> str:
    header = (
        f"{'x':>8}  {'assassin':^13}  {'enemy':^13}  {'neutral':^13}  "
        f"{'mean k':^13}  {'differs':>7}"
    )
    sub = (
        f"{'':>8}  {'greedy':>6} {'optimal':>6}  {'greedy':>6} {'optimal':>6}  "
        f"{'greedy':>6} {'optimal':>6}  {'greedy':>6} {'optimal':>6}"
    )
    lines = [
        f"Neutral costs x, enemy costs {ENEMY_RATIO}x, assassin costs {ASSASSIN_RATIO}x. Each row halves x.",
        header,
        sub,
    ]
    for row in rows:
        lines.append(
            f"{format_factor(row.factor):>8}  "
            f"{_pair(row.greedy_assassin, row.boards):>6} {_pair(row.optimal_assassin, row.boards):>6}  "
            f"{_pair(row.greedy_enemy, row.boards):>6} {_pair(row.optimal_enemy, row.boards):>6}  "
            f"{_pair(row.greedy_neutral, row.boards):>6} {_pair(row.optimal_neutral, row.boards):>6}  "
            f"{row.mean_k_greedy:>6.2f} {row.mean_k_optimal:>6.2f}  "
            f"{_pair(row.differs_from_greedy, row.boards):>7}"
        )
    return "\n".join(lines)


def format_summary(report: ExperimentReport) -> str:
    """One row per seed. Sum is the counted friendly weight. Enemy and neutral show the heaviest edge."""

    header = (
        f"{'seed':>4}  {'searched':<16} {'k':>2}  {'assassin':<14}  "
        f"{'enemy':<14}  {'neutral':<14}  {'sum':>7}  "
        f"{'greedy':<16} {'k':>2}  {'assassin':<14}  "
        f"{'enemy':<14}  {'neutral':<14}  {'sum':>7}  {'differ':<6}  {'ms':>8}"
    )
    lines = [
        "assassin, enemy, and neutral are no, or yes and the heaviest edge to that role. "
        "sum is the weight of the friendly words the clue counts. "
        "differ is yes when the searched word or count is not the greedy one."
    ]
    if report.weight_cap is not None:
        lines.append(f"Each edge contributes at most {format_number(report.weight_cap)}.")
    lines.append(header)
    for turn in report.turns:
        lines.append(
            f"{turn.seed:>4}  {_cell(turn.searched_clue):<16} {_k(turn.searched_k):>2}  "
            f"{_hit(turn.searched_assassin_weight):<14}  {_hit(turn.searched_enemy_weight):<14}  "
            f"{_hit(turn.searched_neutral_weight):<14}  {_sum(turn.searched_sum):>7}  "
            f"{_cell(turn.greedy_clue):<16} {_k(turn.greedy_k):>2}  "
            f"{_hit(turn.greedy_assassin_weight):<14}  {_hit(turn.greedy_enemy_weight):<14}  "
            f"{_hit(turn.greedy_neutral_weight):<14}  {_sum(turn.greedy_sum):>7}  "
            f"{_differ(turn):<6}  {turn.searched_seconds * 1000:>8.2f}"
        )
    total_ms = sum(turn.searched_seconds for turn in report.turns) * 1000
    lines.append(
        "Boards where the greedy clue touches the assassin and the searched clue does not: "
        f"{report.greedy_hits_assassin_searched_does_not} / {len(report.turns)}"
    )
    lines.append(
        "Boards where the searched clue covers at least two friendly words: "
        f"{report.searched_covers_at_least_two} / {len(report.turns)}"
    )
    lines.append(f"Searched scans total: {total_ms:.2f} ms")
    return "\n".join(lines)


@dataclass(frozen=True)
class ConnectedTurn:
    seed: int
    themes: tuple[str, ...]
    searched: ScoredClue | None
    greedy: ScoredClue | None


@dataclass(frozen=True)
class ConnectedReport:
    """Boards drawn from a few lexicon themes, so more of the cards share edges."""

    theme_count: int
    turns: tuple[ConnectedTurn, ...]
    weight_cap: float | None = None
    uniform: bool = False


def run_connected_experiment(
    graph: WordGraph,
    seeds: Iterable[int] = range(20),
    theme_count: int = CONNECTED_THEMES,
    penalties: Penalties = SEARCH_PENALTIES,
    weight_cap: float | None = None,
    themes: Iterable[str] | None = None,
    even: bool = True,
) -> ConnectedReport:
    """Same search as the full experiment, on boards from a few lexicon themes.

    ``weight_cap`` limits each edge in the score. The listed ConceptNet weight
    stays visible when it is higher than the cap. ``themes`` keeps that exact
    list for every seed. With ``even`` false the words are a uniform draw.
    """

    pool = None if themes is None else tuple(themes)
    turns: list[ConnectedTurn] = []
    for seed in seeds:
        board = _board_for(graph, seed, pool, even, theme_count)
        searched = search_clues(graph, board, penalties, weight_cap)
        greedy = search_clues(graph, board, GREEDY_PENALTIES, weight_cap)
        present = tuple(sorted({graph.theme_of(word) for word in board.words}))
        turns.append(
            ConnectedTurn(
                seed=seed,
                themes=present,
                searched=searched.clue,
                greedy=greedy.clue,
            )
        )
    counted = theme_count if pool is None else len(pool)
    return ConnectedReport(
        theme_count=counted,
        turns=tuple(turns),
        weight_cap=weight_cap,
        uniform=pool is not None and not even,
    )


def format_connected(report: ConnectedReport) -> str:
    """Friendly sums, then the friendly, assassin, enemy, and neutral edges of both clues."""

    if report.uniform:
        opening = (
            f"Each board draws 25 lexicon words at random from {report.theme_count} themes. "
            "A theme may contribute no cards. "
        )
    else:
        opening = f"Each board uses {report.theme_count} lexicon themes. "
    lines = [
        opening
        + "sum is the weight of the friendly words the clue counts. "
        "A star marks a friendly word counted in that sum.",
    ]
    if report.weight_cap is not None:
        lines.append(
            f"Each edge contributes at most {format_number(report.weight_cap)}. "
            "A heavier edge is shown as that cap, then its ConceptNet weight."
        )
    lines.extend(_connected_summary(report))
    lines.append("")
    for turn in report.turns:
        lines.append(f"seed {turn.seed}  themes: {', '.join(turn.themes)}")
        lines.extend(_clue_block("searched", turn.searched, report.weight_cap))
        lines.extend(_clue_block("greedy", turn.greedy, report.weight_cap))
        lines.append("")
    return "\n".join(lines).rstrip()


def _connected_summary(report: ConnectedReport) -> list[str]:
    boards = len(report.turns)
    lines = [
        "",
        "k distribution",
        f"{'k':<8}  {'searched':>8}  {'greedy':>8}",
    ]
    for k in (1, 2, 3):
        searched = sum(1 for turn in report.turns if turn.searched is not None and turn.searched.k == k)
        greedy = sum(1 for turn in report.turns if turn.greedy is not None and turn.greedy.k == k)
        lines.append(f"{k:<8}  {searched:>8}  {greedy:>8}")
    lines.append("")
    lines.append("Greedy clues with a neighbor of that role:")
    for role in (ASSASSIN, ENEMY, NEUTRAL):
        count = sum(
            1
            for turn in report.turns
            if turn.greedy is not None and turn.greedy.links_for(role)
        )
        lines.append(f"  {role:<8}  {count} / {boards}")
    return lines


def _clue_block(label: str, clue: ScoredClue | None, weight_cap: float | None) -> list[str]:
    if clue is None:
        return [f"  {label:<8}  —"]
    lines = [f"  {label:<8}  {clue.word} {clue.k}  sum {format_number(clue.friendly_sum)}"]
    for role in _LINK_ROLES:
        lines.append(f"    {role:<8}  {_role_links(clue, role, weight_cap)}")
    return lines


def _role_links(clue: ScoredClue, role: str, weight_cap: float | None) -> str:
    links = clue.links_for(role)
    if not links:
        return "—"
    parts = []
    for link in links:
        mark = " *" if link.word in clue.counted_friendly else ""
        used = scoring_weight(link.weight, weight_cap)
        if weight_cap is not None and link.weight > weight_cap:
            shown = f"{format_number(used)} from {format_number(link.weight)}"
        else:
            shown = format_number(link.weight)
        parts.append(f"{link.word} ({shown}{mark})")
    return ", ".join(parts)


def _board_for(
    graph: WordGraph,
    seed: int,
    themes: tuple[str, ...] | None,
    even: bool,
    theme_count: int | None = None,
):
    if themes is None:
        if theme_count is None:
            return make_board(graph, seed)
        return make_board(graph, seed, theme_count=theme_count)
    return make_board(graph, seed, themes=themes, even=even)


def _touches(clue: ScoredClue | None, role: str) -> bool:
    return bool(clue and clue.links_for(role))


def _top_weight(clue: ScoredClue | None, role: str) -> float | None:
    if clue is None:
        return None
    weights = [link.weight for link in clue.links_for(role)]
    if not weights:
        return None
    return max(weights)


def _count(turns: tuple[TurnRecord, ...], name: str) -> int:
    return sum(1 for turn in turns if getattr(turn, name))


def _mean_k(turns: tuple[TurnRecord, ...], name: str) -> float:
    values = [getattr(turn, name) for turn in turns if getattr(turn, name) is not None]
    if not values:
        return 0.0
    return sum(values) / len(values)


def _pair(count: int, boards: int) -> str:
    return f"{count}/{boards}"


def _cell(word: str | None) -> str:
    return word if word is not None else "-"


def _k(value: int | None) -> str:
    return "-" if value is None else str(value)


def _differ(turn: TurnRecord) -> str:
    same = (turn.searched_clue, turn.searched_k) == (turn.greedy_clue, turn.greedy_k)
    return "no" if same else "yes"


def _hit(weight: float | None) -> str:
    if weight is None:
        return "no"
    return f"yes {format_number(weight)}"


def _sum(value: float | None) -> str:
    return "-" if value is None else format_number(value)
