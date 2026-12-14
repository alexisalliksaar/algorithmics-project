"""Seeded 5×5 board. Roles match the opening side of Codenames."""

from __future__ import annotations

import random
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from codenames.graph import WordGraph
from codenames.score import sort_key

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


def make_board(graph: WordGraph, seed: int) -> Board:
    """Draw 25 words and assign the opening-side role counts.

    Sampling is stratified: one word from every theme, then a second word from
    as many themes as needed, and only then any further fill. The same seed
    always rebuilds the same board.
    """

    rng = random.Random(seed)
    chosen = _select_words(graph, rng)
    rng.shuffle(chosen)
    role_list = [role for role, count in ROLE_COUNTS.items() for _ in range(count)]
    rng.shuffle(role_list)
    roles = {word: role for word, role in zip(chosen, role_list, strict=True)}
    return Board(words=tuple(chosen), roles=roles, seed=seed)


def _select_words(graph: WordGraph, rng: random.Random) -> list[str]:
    by_theme: dict[str, list[str]] = {}
    for word in graph.words():
        if not graph.node(word).in_lexicon:
            continue
        by_theme.setdefault(graph.theme_of(word), []).append(word)
    for theme in by_theme:
        by_theme[theme].sort(key=sort_key)
        rng.shuffle(by_theme[theme])

    themes = sorted(by_theme)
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
