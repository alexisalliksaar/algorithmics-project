"""Seeded 5×5 board. Roles match the opening side of Codenames."""

from __future__ import annotations

import random
from collections.abc import Iterable
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from codenames.graph import WordGraph
from codenames.score import estonian_key, sort_key

FRIENDLY = "friendly"
ENEMY = "enemy"
NEUTRAL = "neutral"
ASSASSIN = "assassin"
ROLES = (FRIENDLY, ENEMY, NEUTRAL, ASSASSIN)

ROLE_COUNTS = {
    FRIENDLY: 9,
    ENEMY: 8,
    NEUTRAL: 7,
    ASSASSIN: 1,
}
BOARD_SIZE = sum(ROLE_COUNTS.values())


@dataclass(frozen=True)
class Board:
    words: tuple[str, ...]
    roles: Mapping[str, str]
    seed: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))

    def role(self, word: str) -> str:
        return self.roles[word]

    def words_with_role(self, role: str) -> tuple[str, ...]:
        return tuple(word for word in self.words if self.roles[word] == role)


def make_board(
    graph: WordGraph,
    seed: int,
    theme_count: int | None = None,
    themes: Iterable[str] | None = None,
    even: bool = True,
    *, estonian: bool = False,
) -> Board:
    """Draw 25 words and assign the opening-side role counts.

    Sampling is stratified: one word from every theme in play, then a second
    word from as many themes as needed, and only then any further fill. When
    ``theme_count`` is set, the seed first keeps that many lexicon themes, so
    a board holds several words from each of them. ``themes`` keeps that exact
    list instead. With ``even`` false, the 25 words are a uniform draw from
    the lexicon words of those themes, and a theme may contribute none. The
    same seed always rebuilds the same board.
    """

    rng = random.Random(seed)
    chosen = _select_words(graph, rng, theme_count, themes, even, estonian=estonian)
    rng.shuffle(chosen)
    role_list = [role for role, count in ROLE_COUNTS.items() for _ in range(count)]
    rng.shuffle(role_list)
    roles = {word: role for word, role in zip(chosen, role_list, strict=True)}
    return Board(words=tuple(chosen), roles=roles, seed=seed)


def _select_words(
    graph: WordGraph,
    rng: random.Random,
    theme_count: int | None = None,
    themes: Iterable[str] | None = None,
    even: bool = True,
    *, estonian: bool = False,
) -> list[str]:
    by_theme: dict[str, list[str]] = {}
    for word in graph.words():
        if not graph.node(word).in_lexicon:
            continue
        by_theme.setdefault(graph.theme_of(word), []).append(word)
    if themes is not None or not even:
        return _select_restricted(by_theme, rng, themes, even)
    # Original Estonian seeds shuffled themes in sorted order.
    for theme in sorted(by_theme) if estonian else by_theme:
        by_theme[theme].sort(key=estonian_key if estonian else sort_key)
        if theme_count is None:
            rng.shuffle(by_theme[theme])

    themes = sorted(by_theme)
    if theme_count is not None:
        if theme_count < 1:
            raise ValueError("theme_count must be at least 1")
        if theme_count < len(themes):
            pick = themes[:]
            rng.shuffle(pick)
            themes = sorted(pick[:theme_count])
        by_theme = {theme: by_theme[theme] for theme in themes}
        for theme in themes:
            rng.shuffle(by_theme[theme])
        return _take_evenly(by_theme, themes, rng)

    chosen: list[str] = []
    for theme in themes:
        if by_theme[theme]:
            chosen.append(by_theme[theme].pop())

    need = BOARD_SIZE - len(chosen)
    second = [theme for theme in themes if by_theme[theme]]
    rng.shuffle(second)
    for theme in second:
        if need <= 0:
            break
        chosen.append(by_theme[theme].pop())
        need -= 1

    if need > 0:
        rest = [word for pool in by_theme.values() for word in pool]
        rng.shuffle(rest)
        chosen.extend(rest[:need])

    if len(chosen) < BOARD_SIZE:
        raise ValueError(f"the graph has {len(graph.words())} words, need {BOARD_SIZE}")
    return chosen[:BOARD_SIZE]


def _select_restricted(
    by_theme: dict[str, list[str]],
    rng: random.Random,
    themes: Iterable[str] | None,
    even: bool,
) -> list[str]:
    """Draw from an explicit theme list, or uniformly when ``even`` is false."""

    if themes is None:
        names = sorted(by_theme)
    else:
        names = sorted(set(themes))
        missing = [theme for theme in names if theme not in by_theme]
        if missing:
            raise ValueError("unknown theme: " + ", ".join(missing))
    for theme in names:
        by_theme[theme].sort(key=sort_key)
    if not even:
        pool = [word for theme in names for word in by_theme[theme]]
        rng.shuffle(pool)
        if len(pool) < BOARD_SIZE:
            raise ValueError(f"the selected themes have {len(pool)} words, need {BOARD_SIZE}")
        return pool[:BOARD_SIZE]
    for theme in names:
        rng.shuffle(by_theme[theme])
    return _take_evenly({theme: by_theme[theme] for theme in names}, names, rng)


def _take_evenly(
    by_theme: dict[str, list[str]],
    themes: list[str],
    rng: random.Random,
) -> list[str]:
    """One more word from every remaining theme before any theme is used again."""

    chosen: list[str] = []
    while len(chosen) < BOARD_SIZE:
        available = [theme for theme in themes if by_theme[theme]]
        if not available:
            break
        if chosen:
            rng.shuffle(available)
        for theme in available:
            if not by_theme[theme]:
                continue
            chosen.append(by_theme[theme].pop())
            if len(chosen) >= BOARD_SIZE:
                break
    if len(chosen) < BOARD_SIZE:
        raise ValueError(f"the selected themes have {len(chosen)} words, need {BOARD_SIZE}")
    return chosen
