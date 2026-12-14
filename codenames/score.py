"""Clue score constants, tie-break order, and penalties scaled to a graph."""

from __future__ import annotations

from dataclasses import dataclass

# Same synset, taxonomic link, weaker associative link.
SYNONYM_WEIGHT = 3
TAXONOMIC_WEIGHT = 2
ASSOCIATIVE_WEIGHT = 1

MAX_EDGE_WEIGHT = SYNONYM_WEIGHT
MAX_TARGETS = 3
MAX_FRIENDLY_SUM = MAX_TARGETS * MAX_EDGE_WEIGHT

# Each penalty is this factor times the weight of the edge to that card.
# An enemy link costs more than a friendly link of the same weight. A neutral
# link costs less. The default assassin factor is larger than 3, so one
# assassin edge outweighs three friendly edges of the same weight.
NEUTRAL_FACTOR = 0.5
ENEMY_FACTOR = 2
ASSASSIN_FACTOR = 5

# The factor sweep uses one multiplier x on every non-friendly edge.
# Neutral costs x, an enemy costs 2x, and the assassin costs 10x.
# x = 1 reproduces the enemy factor above. The sweep starts at half of that
# and halves four more times, so every row is below the twenty-board scan.
NEUTRAL_RATIO = 1
ENEMY_RATIO = 2
ASSASSIN_RATIO = 10
NON_FRIENDLY_FACTORS = tuple(0.5 / 2**i for i in range(5))

# One ConceptNet edge can weigh far more than a typical link. The capped
# experiment limits how much of that weight enters the score. The graph itself
# keeps the original weight.
WEIGHT_CAP = 5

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

    assassin: float
    enemy: float
    neutral: float


SEARCH_PENALTIES = Penalties(ASSASSIN_FACTOR, ENEMY_FACTOR, NEUTRAL_FACTOR)
GREEDY_PENALTIES = Penalties(0, 0, 0)


def penalties_for(assassin_factor: float = ASSASSIN_FACTOR) -> Penalties:
    """Weight factors for one assassin multiplier. Enemy and neutral stay fixed."""

    return Penalties(float(assassin_factor), ENEMY_FACTOR, NEUTRAL_FACTOR)


def non_friendly_penalties(factor: float) -> Penalties:
    """Neutral costs ``factor``, an enemy costs twice that, the assassin ten times."""

    scale = float(factor)
    return Penalties(ASSASSIN_RATIO * scale, ENEMY_RATIO * scale, NEUTRAL_RATIO * scale)


def sort_key(word: str) -> str:
    """Alphabetical order for English lemmas. Case does not matter."""

    return word.casefold()


def format_factor(value: float) -> str:
    """Short decimal for a halved multiplier, so 0.03125 is not rounded away."""

    return f"{float(value):.10f}".rstrip("0").rstrip(".")


def format_number(value: float) -> str:
    """Render a whole-valued weight as an integer and keep a short decimal otherwise."""

    number = float(value)
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return f"{number:.4f}".rstrip("0").rstrip(".")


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
