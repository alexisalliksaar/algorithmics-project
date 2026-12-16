"""Local, stateless game. Start with python -m web.server."""
import argparse
import json
from collections import Counter
from dataclasses import asdict
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from statistics import median

from codenames.board import make_board
from codenames.experiment import MOST_CONNECTED_SEVEN, MOST_CONNECTED_TEN
from codenames.build_conceptnet import EXTRA_FLOOR, PLAY_FLOOR, trim_extra_nodes
from codenames.graph import conceptnet_full_path, load_graph
from codenames.score import (
    GREEDY_PENALTIES, NON_FRIENDLY_FACTORS, SEARCH_PENALTIES, WEIGHT_CAP,
    non_friendly_penalties,
)
from codenames.search import ranking_key, search_clues
from web.match import replay

STATIC = Path(__file__).parent / "static"
GRAPHS = {"en": load_graph()}
FULL = load_graph(conceptnet_full_path())
BOARD_POOLS = {70: MOST_CONNECTED_SEVEN, 100: MOST_CONNECTED_TEN, 140: None}
BASE = tuple(w for w in FULL.words() if FULL.node(w).in_lexicon)


# An extra passes exactly when its nth strongest link reaches the floor.
# Send a histogram so the slider can preview counts without rebuilding graphs.
LINK_COUNTS = range(2, 6)
EXTRA_LINKS = [FULL.neighbors(w) for w in FULL.words() if not FULL.node(w).in_lexicon]
HISTOGRAMS = {
    n: sorted(Counter(edges[n - 1].weight for edges in EXTRA_LINKS if len(edges) >= n).items())
    for n in LINK_COUNTS
}


@lru_cache(maxsize=8)
def english_graph(floor, links=2):
    if links == 2 and floor == PLAY_FLOOR:
        return GRAPHS["en"]
    if links == 2 and floor == EXTRA_FLOOR:
        return FULL
    return trim_extra_nodes(FULL, floor, links)


def valid_number(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def turn(request):
    if not isinstance(request, dict) or not valid_number(request.get("seed"), 999999):
        raise ValueError("Choose a board number from 0 to 999999.")
    if request.get("lang", "en") != "en":
        raise ValueError("Only English ConceptNet is available.")
    floor = request.get("floor", PLAY_FLOOR)
    links = request.get("links", 2)
    pool = request.get("pool", 100)
    if type(floor) not in (int, float) or not EXTRA_FLOOR <= floor <= 11:
        raise ValueError("Choose a minimum weight from 1 to 11.")
    if type(links) is not int or links not in LINK_COUNTS:
        raise ValueError("Choose 2 to 5 links.")
    if type(pool) is not int or pool not in BOARD_POOLS:
        raise ValueError("Choose a board pool of 70, 100 or 140 words.")
    graph = english_graph(floor, links)
    # Keep the deal independent of how many extra clues are available.
    board = make_board(GRAPHS["en"], request["seed"], themes=BOARD_POOLS[pool], even=False)

    strategy = request.get("strategy", "searched")
    if strategy not in ("greedy", "searched"):
        raise ValueError("Choose Greedy or Searched.")
    if any(key in request for key in ("two_hop", "reverse", "strict", "groups", "penalties")):
        raise ValueError("Use direct search with a poster penalty factor.")
    factor = request.get("factor", 1)
    if type(factor) not in (int, float) or factor not in NON_FRIENDLY_FACTORS:
        raise ValueError("Choose one of the five poster factors.")

    def scan(position, excluded, name, penalties=SEARCH_PENALTIES):
        weights = GREEDY_PENALTIES if name == "greedy" else penalties
        return search_clues(graph, position, weights, WEIGHT_CAP, excluded=excluded)

    defaults = dict(factors=NON_FRIENDLY_FACTORS)
    excluded = frozenset()
    if "moves" in request:
        state, positions = replay(board, request["moves"],
                                  lambda b, skip: scan(b, skip, strategy).clue)
        if "review" not in request:
            return dict(state, **defaults)
        index = request["review"]
        if not state["outcome"] or not valid_number(index, len(positions) - 1):
            raise ValueError("Choose a turn from a finished match.")
        board, excluded, targets = positions[index]
    else:
        original = scan(board, excluded, strategy).clue
        if original is None:
            raise ValueError("No legal clues. Try another board.")
        if "guesses" not in request:
            return dict(words=board.words, clue=original.word, k=original.k, **defaults)
        guesses = request["guesses"]
        if (not isinstance(guesses, list) or len(guesses) != original.k
                or any(word not in board.words for word in guesses)
                or len(set(guesses)) != original.k):
            raise ValueError(f"Choose {original.k} distinct cards.")
        targets = original.counted_friendly

    penalties = non_friendly_penalties(factor)
    analyses = {}
    for name in ("greedy", "searched"):
        timings = []
        for _ in range(5):
            result = scan(board, excluded, name, penalties)
            timings.append(result.seconds * 1000)
        ranked = sorted(result.legal, key=ranking_key)
        # Show the best count for each distinct clue word.
        unique = {}
        for clue in ranked:
            unique.setdefault(clue.word, clue)
        analyses[name] = dict(
            top=[asdict(c) for c in list(unique.values())[:5]],
            legal=len(ranked),
            ms=median(timings),
        )
        if name == "greedy":
            greedy = result.clue
        else:
            baseline = next((c.score for c in ranked
                             if greedy and (c.word, c.k) == (greedy.word, greedy.k)), None)

    blocked = excluded.union(board.words)
    full = [w for w in graph.words() if w not in blocked]

    def winner(name):
        top = analyses[name]["top"]
        return top[0] if top else None

    return dict(roles=dict(board.roles), targets=targets,
                greedy=winner("greedy"), penalized=winner("searched"), greedy_adjusted=baseline,
                analyses=analyses, full_words=len(full),
                full_edges=sum(len(graph.neighbors(w)) for w in full))


class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/vocabulary":
            data = dict(base=len(BASE), histograms=HISTOGRAMS)
            return self.send_data(200, "application/json", json.dumps(data).encode())
        file = (STATIC / ("index.html" if path == "/" else path[1:])).resolve()
        if not file.is_relative_to(STATIC.resolve()) or not file.is_file():
            return self.send_error(404)
        self.send_data(200, guess_type(file.name)[0] or "application/octet-stream", file.read_bytes())

    def do_POST(self):
        if self.path != "/api/turn":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("Invalid request length.")
            data = turn(json.loads(self.rfile.read(size)))
        except ValueError as exc:
            self.send_data(400, "application/json", json.dumps({"error": str(exc)}).encode())
        else:
            self.send_data(200, "application/json", json.dumps(data).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    with ThreadingHTTPServer(("127.0.0.1", parser.parse_args().port), Handler) as server:
        print(f"Play at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
