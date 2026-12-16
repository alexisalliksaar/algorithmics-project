"""Replay a solo match from its seed and ordered moves. None ends a turn."""
from random import Random

from codenames.board import ASSASSIN, ENEMY, FRIENDLY, Board


def replay(deal, moves, choose):
    # At most 25 picks and eight passes before one side has finished.
    if not isinstance(moves, list) or len(moves) > 33:
        raise ValueError("Invalid move history.")
    rivals = list(deal.words_with_role(ENEMY))
    Random(f"rival-{deal.seed}").shuffle(rivals)
    revealed = {}
    used = set()
    rounds = []
    positions = []
    outcome = None

    def begin():
        words = tuple(w for w in deal.words if w not in revealed)
        board = Board(words, {w: deal.role(w) for w in words}, deal.seed)
        excluded = frozenset(used | revealed.keys())
        clue = choose(board, excluded)
        if clue:
            label, k, targets = clue.word, clue.k, clue.counted_friendly
            used.add(label)
        else:
            # No invented clue when the remaining cards have no legal link.
            label, k, targets = "No clue", 0, ()
        positions.append((board, excluded, targets))
        return dict(clue=label, k=k, picks=[], rival=None)

    current = begin()
    rounds.append(current)
    for word in moves:
        if outcome:
            raise ValueError("The match is over.")
        if word is not None:
            if not isinstance(word, str) or word not in deal.roles or word in revealed:
                raise ValueError("Choose a hidden card.")
            role = revealed[word] = deal.role(word)
            current["picks"].append(word)
            if role == ASSASSIN:
                outcome = "assassin"
                continue
            if role == FRIENDLY:
                if list(revealed.values()).count(FRIENDLY) == 9:
                    outcome = "win"
                    continue
                if len(current["picks"]) < current["k"] + 1:
                    continue
        # A miss, a pass or using the bonus guess hands play to the rival.
        remaining = [w for w in rivals if w not in revealed]
        if remaining:
            current["rival"] = remaining[0]
            revealed[remaining[0]] = ENEMY
        if len(remaining) <= 1:
            outcome = "rival"
        else:
            current = begin()
            rounds.append(current)

    state = dict(words=deal.words, clue=current["clue"], k=current["k"],
                 rounds=rounds, outcome=outcome, revealed=revealed)
    if outcome:
        state["roles"] = dict(deal.roles)
    return state, positions
