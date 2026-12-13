"""Clue score constants and the Estonian sort used to break ties."""

from __future__ import annotations

from dataclasses import dataclass

# Same synset, taxonomic link, weaker associative link.
SYNONYM_WEIGHT = 3
TAXONOMIC_WEIGHT = 2
ASSOCIATIVE_WEIGHT = 1

MAX_EDGE_WEIGHT = SYNONYM_WEIGHT
MAX_TARGETS = 3
MAX_FRIENDLY_SUM = MAX_TARGETS * MAX_EDGE_WEIGHT

# Larger than any friendly sum (at most 3 * 3). One enemy hit is smaller
# than that, and one neutral hit is smaller still.
ASSASSIN_PENALTY = 10
ENEMY_PENALTY = 2
NEUTRAL_PENALTY = 1

# Estonian dictionary order: š, z, ž sit before t, and õ, ä, ö, ü at the end.
# x and y are foreign letters placed after ü. The key does not use a locale,
# so a poster can recompute a tie on any machine.
_ALPHABET = "abcdefghijklmnopqrsšzžtuvwõäöüxy"
_RANK = {char: index for index, char in enumerate(_ALPHABET)}

_TAXONOMIC = {
    "hypernym",
    "hyponym",
    "meronym",
    "holonym",
    "has_hyperonym",
    "has_hyponym",
    "has_meronym",
    "has_holonym",
    "has_xpos_hyperonym",
    "has_xpos_hyponym",
}
_ASSOCIATIVE = {
    "involved",
    "causes",
    "is_caused_by",
    "fuzzynym",
    "be_in_state",
    "state_of",
}


@dataclass(frozen=True)
class Penalties:
    """Subtracted from the friendly sum. Greedy search uses all zeros."""

    assassin: int
    enemy: int
    neutral: int


SEARCH_PENALTIES = Penalties(ASSASSIN_PENALTY, ENEMY_PENALTY, NEUTRAL_PENALTY)
GREEDY_PENALTIES = Penalties(0, 0, 0)


def estonian_key(word: str) -> tuple[int, ...]:
    """Sort key for lowercase lemmas. Unknown characters follow the alphabet."""

    return tuple(_rank(char) for char in word.casefold())


def _rank(char: str) -> int:
    try:
        return _RANK[char]
    except KeyError:
        return len(_ALPHABET) + ord(char)


def relation_weight(name: str) -> int | None:
    """Weight of a Wordnet relation, or None when the relation is not a clue edge.

    Antonyms, instance links, and relations that are not in the allowed set are
    dropped. A direct link only: callers must not walk multi-hop paths.
    """

    key = name.strip().lower()
    if key in {"synonym", "same_synset"}:
        return SYNONYM_WEIGHT
    if (
        key in _TAXONOMIC
        or key.startswith("has_mero")
        or key.startswith("has_holo")
        or key.startswith("mero_")
        or key.startswith("holo_")
    ):
        return TAXONOMIC_WEIGHT
    if key in _ASSOCIATIVE or key.startswith("involved"):
        return ASSOCIATIVE_WEIGHT
    return None
