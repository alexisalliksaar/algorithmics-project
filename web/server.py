"""Local, stateless one-turn game. Start with python -m web.server."""
import argparse
import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from statistics import median

from codenames.board import FRIENDLY, make_board
from codenames.experiment import MOST_CONNECTED_TEN
from codenames.graph import estonian_graph_path, load_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES, WEIGHT_CAP, Penalties
from codenames.search import ranking_key, search_clues

STATIC = Path(__file__).parent / "static"
GRAPHS = {"et": load_graph(estonian_graph_path()), "en": load_graph()}
LIMITS = {"assassin": 20, "enemy": 10, "neutral": 10}


def valid_number(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def turn(request):
    if not isinstance(request, dict) or not valid_number(request.get("seed"), 999999):
        raise ValueError("Choose a board number from 0 to 999999.")
    language = request.get("lang", "et")
    if language not in ("et", "en"):
        raise ValueError("Choose Estonian or English.")
    graph = GRAPHS[language]
    estonian = language == "et"
    if estonian:
        board = make_board(graph, request["seed"], estonian=True)
    else:
        board = make_board(graph, request["seed"], themes=MOST_CONNECTED_TEN, even=False)

    strategy = request.get("strategy", "balanced")
    if strategy not in ("greedy", "balanced", "strict"):
        raise ValueError("Choose Greedy, Balanced or Strict margin.")

    def scan(name, penalties, reverse=True):
        return search_clues(graph, board, GREEDY_PENALTIES if name == "greedy" else penalties,
                            None if estonian else WEIGHT_CAP, estonian=estonian,
                            strict=name == "strict", reverse=reverse)

    original = scan(strategy, SEARCH_PENALTIES).clue
    if original is None:
        raise ValueError("No legal clues. Try another board.")
    if "guesses" not in request:
        return dict(words=board.words, clue=original.word, k=original.k,
                    defaults=asdict(SEARCH_PENALTIES), limits=LIMITS)

    guesses = request["guesses"]
    if (not isinstance(guesses, list) or len(guesses) != original.k
            or any(word not in board.words for word in guesses)
            or len(set(guesses)) != original.k):
        raise ValueError(f"Choose {original.k} distinct cards.")
    weights = request.get("penalties", asdict(SEARCH_PENALTIES))
    if not isinstance(weights, dict) or weights.keys() != LIMITS.keys() or any(
        not valid_number(weights[key], limit) for key, limit in LIMITS.items()
    ):
        raise ValueError("Invalid penalties.")
    penalties = Penalties(**weights)
    analyses = {}
    for name in ("greedy", "balanced", "strict"):
        timings = {False: [], True: []}
        runs = {}
        for i in range(5):
            for reverse in (bool(i % 2), not bool(i % 2)):
                runs[reverse] = scan(name, penalties, reverse)
                timings[reverse].append(runs[reverse].seconds * 1000)
        if runs[False].legal != runs[True].legal:
            raise RuntimeError("Search methods returned different legal pairs")
        ranked = sorted(runs[True].legal, key=lambda c: ranking_key(c, estonian))
        # Show the best count for each distinct clue word.
        unique = {}
        for clue in ranked:
            unique.setdefault(clue.word, clue)
        analyses[name] = dict(
            top=[asdict(c) for c in list(unique.values())[:5]],
            legal=len(ranked),
            full_ms=median(timings[False]), reverse_ms=median(timings[True]),
        )
        if name == "greedy":
            greedy = runs[True].clue
        elif name == "balanced":
            baseline = next((c.score for c in ranked
                             if (c.word, c.k) == (greedy.word, greedy.k)), None)

    full = [w for w in graph.words() if w not in board.roles]
    reverse_words = {n.word for w in board.words_with_role(FRIENDLY)
                     for n in graph.neighbors(w) if n.word not in board.roles}
    def winner(name):
        top = analyses[name]["top"]
        return top[0] if top else None

    return dict(roles=dict(board.roles), targets=original.counted_friendly,
                greedy=winner("greedy"), penalized=winner("balanced"), greedy_adjusted=baseline,
                analyses=analyses, full_words=len(full), reverse_words=len(reverse_words),
                full_edges=sum(len(graph.neighbors(w)) for w in full),
                reverse_edges=sum(len(graph.neighbors(w)) for w in board.words))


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
