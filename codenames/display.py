"""HTML fragments for the one-turn notebook. The search itself stays in search.py."""

from __future__ import annotations

from codenames.board import ROLES, Board
from codenames.score import format_number
from codenames.search import ScoredClue

_COLORS = {
    "friendly": ("#1565c0", "#ffffff"),
    "enemy": ("#c62828", "#ffffff"),
    "neutral": ("#e6c35c", "#1a1a1a"),
    "assassin": ("#1a1a1a", "#ffffff"),
    "hidden": ("#f3e2c4", "#1a1a1a"),
}


def board_html(board: Board, reveal: bool = False) -> str:
    columns = 5 if len(board.words) == 25 else 4
    cells = []
    for word in board.words:
        role = board.role(word) if reveal else "hidden"
        background, foreground = _COLORS[role]
        cells.append(
            "<td style='width:110px;height:64px;text-align:center;vertical-align:middle;"
            f"background:{background};color:{foreground};border:4px solid #fff;"
            "border-radius:8px;font-weight:600'>"
            f"{_escape(word)}</td>"
        )
    rows = []
    for start in range(0, len(cells), columns):
        rows.append("<tr>" + "".join(cells[start : start + columns]) + "</tr>")
    return (
        "<table style='border-collapse:separate;border-spacing:8px;background:#f7f4ef;"
        "padding:8px'>" + "".join(rows) + "</table>"
    )


def clue_html(title: str, clue: ScoredClue | None) -> str:
    if clue is None:
        return f"<h3>{_escape(title)}</h3><p>No legal clue.</p>"
    groups = []
    for role in ROLES:
        links = clue.links_for(role)
        if links:
            parts = []
            for link in links:
                star = " *" if link.word in clue.counted_friendly else ""
                parts.append(f"{_escape(link.word)} ({format_number(link.weight)}{star})")
            body = ", ".join(parts)
        else:
            body = "—"
        groups.append(f"<li><b>{role}</b>: {body}</li>")
    return (
        f"<h3>{_escape(title)}</h3>"
        f"<p><b>{_escape(clue.word)}</b> {clue.k} &nbsp; score {format_number(clue.score)}<br>"
        f"<code>{_escape(clue.arithmetic())}</code></p>"
        f"<ul>{''.join(groups)}</ul>"
        "<p style='color:#555'>* counted in the friendly sum</p>"
    )


def comparison_html(searched: ScoredClue | None, greedy: ScoredClue | None) -> str:
    return (
        "<div style='display:flex;gap:32px;align-items:flex-start'>"
        f"<div style='flex:1'>{clue_html('Searched clue', searched)}</div>"
        f"<div style='flex:1'>{clue_html('Greedy clue', greedy)}</div>"
        "</div>"
    )


def guess_html(board: Board, guesses: list[str]) -> str:
    if not guesses:
        return "<p>No guesses yet. Edit the guesses list and run this cell again.</p>"
    rows = []
    for raw in guesses:
        word = raw.casefold().strip()
        if word not in board.roles:
            rows.append(f"<li>{_escape(raw)}: not on the board</li>")
            continue
        role = board.role(word)
        rows.append(f"<li>{_escape(word)}: {role}</li>")
        if role == "assassin":
            rows.append("<li>The assassin was guessed. The turn ends.</li>")
            break
    return "<ul>" + "".join(rows) + "</ul>"


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
