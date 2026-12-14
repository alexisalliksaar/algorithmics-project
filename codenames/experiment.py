"""Seeded boards: greedy coverage against the penalized search."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, NEUTRAL, make_board
from codenames.graph import WordGraph
from codenames.score import (
    ASSASSIN_FACTORS,
    ENEMY_FACTOR,
    GREEDY_PENALTIES,
    NEUTRAL_FACTOR,
    SEARCH_PENALTIES,
    Penalties,
    format_number,
    penalties_for,
)
from codenames.search import ScoredClue, scoring_weight, search_clues

CONNECTED_THEMES = 7
_LINK_ROLES = (FRIENDLY, ASSASSIN, ENEMY, NEUTRAL)


@dataclass(frozen=True)
class TurnRecord:
    seed: int
    greedy_clue: str | None
    greedy_k: int | None
    greedy_friendly: int
    greedy_touches_assassin: bool
    searched_clue: str | None
    searched_k: int | None
    searched_friendly: int
    searched_touches_assassin: bool
    legal_count: int
    searched_seconds: float
    greedy_seconds: float


@dataclass(frozen=True)
class ExperimentReport:
    turns: tuple[TurnRecord, ...]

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
) -> ExperimentReport:
    turns: list[TurnRecord] = []
    for seed in seeds:
        board = make_board(graph, seed)
        searched = search_clues(graph, board, penalties)
        greedy = search_clues(graph, board, GREEDY_PENALTIES)
        if searched.legal_count != greedy.legal_count:
            raise RuntimeError(f"seed {seed}: penalties changed which clues are legal")
        turns.append(
            TurnRecord(
                seed=seed,
                greedy_clue=None if greedy.clue is None else greedy.clue.word,
                greedy_k=None if greedy.clue is None else greedy.clue.k,
                greedy_friendly=0 if greedy.clue is None else greedy.clue.k,
                greedy_touches_assassin=bool(greedy.clue and greedy.clue.touches_assassin),
                searched_clue=None if searched.clue is None else searched.clue.word,
                searched_k=None if searched.clue is None else searched.clue.k,
                searched_friendly=0 if searched.clue is None else searched.clue.k,
                searched_touches_assassin=bool(searched.clue and searched.clue.touches_assassin),
                legal_count=searched.legal_count,
                searched_seconds=searched.seconds,
                greedy_seconds=greedy.seconds,
            )
        )
    return ExperimentReport(tuple(turns))


@dataclass(frozen=True)
class FactorRecord:
    """One assassin factor on the same boards. Enemy and neutral factors stay fixed."""

    assassin_factor: float
    avoids_assassin: int
    covers_at_least_two: int
    differs_from_greedy: int
    boards: int


def run_factor_analysis(
    graph: WordGraph,
    factors: Iterable[float] = ASSASSIN_FACTORS,
    seeds: Iterable[int] = range(20),
) -> tuple[FactorRecord, ...]:
    """Rescore the boards at each assassin factor."""

    seed_list = tuple(seeds)
    rows: list[FactorRecord] = []
    for factor in factors:
        report = run_experiment(graph, seed_list, penalties_for(factor))
        differs = sum(
            1
            for turn in report.turns
            if (turn.searched_clue, turn.searched_k) != (turn.greedy_clue, turn.greedy_k)
        )
        rows.append(
            FactorRecord(
                assassin_factor=float(factor),
                avoids_assassin=report.greedy_hits_assassin_searched_does_not,
                covers_at_least_two=report.searched_covers_at_least_two,
                differs_from_greedy=differs,
                boards=len(report.turns),
            )
        )
    return tuple(rows)


def format_factor_analysis(rows: Iterable[FactorRecord]) -> str:
    header = (
        f"{'factor':>6}  {'avoids assassin':>16}  {'covers at least 2':>18}  {'differs':>7}"
    )
    lines = [
        f"Enemy factor {format_number(ENEMY_FACTOR)}, neutral factor {format_number(NEUTRAL_FACTOR)}. "
        "Only the assassin factor changes.",
        header,
    ]
    for row in rows:
        lines.append(
            f"{format_number(row.assassin_factor):>6}  "
            f"{row.avoids_assassin:>7} / {row.boards:<7}  "
            f"{row.covers_at_least_two:>9} / {row.boards:<7}  "
            f"{row.differs_from_greedy:>3} / {row.boards}"
        )
    return "\n".join(lines)


def format_summary(report: ExperimentReport) -> str:
    header = (
        f"{'seed':>4}  {'searched':<16} {'k':>2}  {'assassin':<8}  "
        f"{'greedy':<16} {'k':>2}  {'assassin':<8}  {'legal':>5}  {'ms':>8}"
    )
    lines = [header]
    for turn in report.turns:
        lines.append(
            f"{turn.seed:>4}  {_cell(turn.searched_clue):<16} {_k(turn.searched_k):>2}  "
            f"{_yes(turn.searched_touches_assassin):<8}  {_cell(turn.greedy_clue):<16} "
            f"{_k(turn.greedy_k):>2}  {_yes(turn.greedy_touches_assassin):<8}  "
            f"{turn.legal_count:>5}  {turn.searched_seconds * 1000:>8.2f}"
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


def run_connected_experiment(
    graph: WordGraph,
    seeds: Iterable[int] = range(20),
    theme_count: int = CONNECTED_THEMES,
    penalties: Penalties = SEARCH_PENALTIES,
    weight_cap: float | None = None,
) -> ConnectedReport:
    """Same search as the full experiment, on boards from ``theme_count`` themes.

    ``weight_cap`` limits each edge in the score. The listed ConceptNet weight
    stays visible when it is higher than the cap.
    """

    turns: list[ConnectedTurn] = []
    for seed in seeds:
        board = make_board(graph, seed, theme_count=theme_count)
        searched = search_clues(graph, board, penalties, weight_cap)
        greedy = search_clues(graph, board, GREEDY_PENALTIES, weight_cap)
        themes = tuple(sorted({graph.theme_of(word) for word in board.words}))
        turns.append(
            ConnectedTurn(
                seed=seed,
                themes=themes,
                searched=searched.clue,
                greedy=greedy.clue,
            )
        )
    return ConnectedReport(theme_count=theme_count, turns=tuple(turns), weight_cap=weight_cap)


def format_connected(report: ConnectedReport) -> str:
    """Friendly sums, then the friendly, assassin, enemy, and neutral edges of both clues."""

    lines = [
        f"Each board uses {report.theme_count} lexicon themes. "
        "sum is the weight of the friendly words the clue counts. "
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


def _cell(word: str | None) -> str:
    return word if word is not None else "-"


def _k(value: int | None) -> str:
    return "-" if value is None else str(value)


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"
