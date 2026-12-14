"""Local, stateless one-turn game. Start with python -m web.server."""
import argparse
import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path

from codenames.board import make_board
from codenames.graph import load_graph
from codenames.score import GREEDY_PENALTIES, SEARCH_PENALTIES, Penalties
from codenames.search import search_clues

STATIC = Path(__file__).parent / "static"
GRAPH = load_graph()
LIMITS = {"assassin": 20, "enemy": 10, "neutral": 10}


def valid_number(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def turn(request):
    if not isinstance(request, dict) or not valid_number(request.get("seed"), 999999):
        raise ValueError("Choose a board number from 0 to 999999.")
    board = make_board(GRAPH, request["seed"])
    original = search_clues(GRAPH, board).clue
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
    result = search_clues(GRAPH, board, Penalties(**weights))
    greedy = search_clues(GRAPH, board, GREEDY_PENALTIES)
    baseline = next(c for c in result.legal
                    if (c.word, c.k) == (greedy.clue.word, greedy.clue.k))
    return dict(greedy_adjusted=baseline.score, roles=dict(board.roles), targets=original.counted_friendly,
                greedy=asdict(greedy.clue), penalized=asdict(result.clue),
                legal=result.legal_count, ms=round(result.seconds * 1000, 2))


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
