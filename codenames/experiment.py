"""Twenty seeded boards: greedy coverage against the penalized search."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from codenames.board import make_board
from codenames.graph import WordGraph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES
from codenames.search import search_clues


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


def run_experiment(graph: WordGraph, seeds: Iterable[int] = range(20)) -> ExperimentReport:
    turns: list[TurnRecord] = []
    for seed in seeds:
        board = make_board(graph, seed)
        searched = search_clues(graph, board, SEARCH_PENALTIES)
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


def _cell(word: str | None) -> str:
    return word if word is not None else "-"


def _k(value: int | None) -> str:
    return "-" if value is None else str(value)


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"
