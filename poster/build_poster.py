"""Write poster/poster.html, a portrait A0 sheet filled from the live search."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from codenames.board import ROLES, make_board
from codenames.experiment import MOST_CONNECTED_TEN, run_experiment, run_factor_analysis
from codenames.graph import WordGraph, load_graph
from codenames.hand_check import hand_check_board, hand_check_graph
from codenames.score import (
    ASSASSIN_FACTOR,
    ASSASSIN_RATIO,
    ENEMY_FACTOR,
    ENEMY_RATIO,
    GREEDY_PENALTIES,
    NEUTRAL_FACTOR,
    NEUTRAL_RATIO,
    SEARCH_PENALTIES,
    WEIGHT_CAP,
    format_factor,
    format_number,
)
from codenames.search import ScoredClue, scoring_weight, search_clues

# Fill in before printing. An empty string leaves that line off the sheet.
AUTHORS = "Rannar Zirk, Karl Väärtnõu, Alexis Alliksaar"
COURSE = "University of Tartu, Institute of Computer Science, Algorithmics (MTAT.03.238)"
LINK = ""

_COLORS = {
    "friendly": ("#1565c0", "#ffffff"),
    "enemy": ("#c62828", "#ffffff"),
    "neutral": ("#e6c35c", "#1a1a1a"),
    "assassin": ("#1a1a1a", "#ffffff"),
}

_CSS = """
@page { size: 841mm 1189mm; margin: 0; }
* { box-sizing: border-box; }
html, body {
  margin: 0;
  min-height: 100%;
  background: #070a0e;
  color: #f3f5f7;
  font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
}
body {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.screen-note {
  margin: 0;
  padding: 8px 16px;
  background: #101820;
  color: #9bb0c9;
  font-size: 14px;
  text-align: center;
}
.sheet {
  flex: 1;
  width: 100%;
  background: #0b0f14;
  color: #f3f5f7;
  padding: 28px 32px 24px;
  display: flex;
  flex-direction: column;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8mm;
  padding-bottom: 5mm;
  border-bottom: 2.4mm solid #2f6fe0;
  margin-bottom: 8mm;
}
header > div { flex: 1; min-width: 0; }
h1 {
  margin: 0;
  font-size: 2rem;
  line-height: 1.12;
  font-weight: 700;
  letter-spacing: -0.015em;
}
.authors, .course, .link {
  margin: 6px 0 0;
  color: #9bb0c9;
  font-size: 1rem;
  line-height: 1.3;
}
.logo {
  height: 92px;
  width: auto;
  align-self: center;
  flex: 0 0 auto;
}
.columns {
  flex: 0 0 auto;
  min-height: 0;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10mm;
  align-items: start;
}
.col {
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.methods, .results {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
h2 {
  margin: 18px 0 10px;
  padding: 6px 12px;
  background: #1a56c4;
  color: #ffffff;
  font-size: 1.35rem;
  font-weight: 650;
  line-height: 1.15;
}
.block > h2:first-child { margin-top: 0; }
p {
  margin: 0 0 12px;
  font-size: 1.05rem;
  line-height: 1.35;
}
figure {
  margin: 4px 0 12px;
  padding: 10px 10px 8px;
  background: #f4f6f8;
}
figure img {
  display: block;
  width: 100%;
  height: auto;
  max-height: 640px;
  object-fit: contain;
  object-position: center top;
  background: #ffffff;
}
figcaption {
  margin-top: 8px;
  color: #3d4f63;
  font-size: 0.95rem;
  line-height: 1.3;
}
.board {
  width: 100%;
  border-collapse: separate;
  border-spacing: 1.6mm;
  margin: 0 0 1.5mm;
}
.board td {
  height: 52px;
  padding: 4px 6px;
  text-align: center;
  vertical-align: middle;
  font-size: 0.95rem;
  font-weight: 650;
  line-height: 1.15;
  border: 0.55mm solid #e8eef5;
  border-radius: 1.8mm;
}
.key {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin: 0 0 10px;
  color: #9bb0c9;
  font-size: 0.85rem;
}
.key span { display: inline-flex; align-items: center; gap: 1.5mm; }
.swatch {
  width: 4.2mm;
  height: 4.2mm;
  border: 0.35mm solid #e8eef5;
  border-radius: 0.6mm;
}
.pair {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 3mm;
  margin: 0 0 2mm;
}
.pair h3 {
  margin: 0;
  color: #8eb4ef;
  font-size: 0.95rem;
  font-weight: 650;
}
.clue {
  margin: 2px 0;
  font-size: 1.05rem;
  font-weight: 700;
}
.arith {
  margin: 0 0 4px;
  color: #c5d2e2;
  font-size: 0.85rem;
  font-family: Consolas, "Courier New", monospace;
}
ul.links {
  margin: 0;
  padding-left: 1.1rem;
  color: #d5deea;
  font-size: 0.9rem;
  line-height: 1.3;
}
ul.links b { color: #f3f5f7; font-weight: 650; }
.stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 3mm;
  margin: 1mm 0 2.5mm;
}
.stats div {
  background: #121a28;
  border-left: 1.8mm solid #2f6fe0;
  padding: 2mm 3mm 2.4mm;
}
.stats b {
  display: block;
  font-size: 2.6rem;
  line-height: 1.02;
  font-weight: 700;
}
.stats span {
  display: block;
  margin-top: 4px;
  color: #9bb0c9;
  font-size: 0.95rem;
  line-height: 1.25;
}
.bottom {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  margin-top: 8px;
}
.table-wrap {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
table.seeds {
  width: 100%;
  height: 100%;
  border-collapse: collapse;
  margin: 0 0 8px;
  font-size: 0.95rem;
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}
table.seeds th {
  text-align: left;
  color: #8eb4ef;
  font-weight: 650;
  padding: 1.4mm 1.6mm;
  border-bottom: 0.4mm solid #2f6fe0;
}
table.seeds td {
  padding: 1mm 1.6mm;
  border-bottom: 0.2mm solid #1c2838;
}
table.seeds td.num, table.seeds th.num { text-align: right; }
.note {
  margin: 0 0 12px;
  color: #9bb0c9;
  font-size: 0.9rem;
  line-height: 1.3;
}
ol.refs {
  margin: 0;
  padding-left: 1.4rem;
  color: #9bb0c9;
  font-size: 0.95rem;
  line-height: 1.35;
}
ol.refs em { color: #d5deea; font-style: italic; }
@media (max-width: 900px) {
  .columns { grid-template-columns: 1fr; }
  h1 { font-size: 1.5rem; }
  .logo { height: 72px; }
}
@media print {
  .screen-note { display: none !important; }
  html, body {
    background: #0b0f14;
    min-height: 0;
    height: auto;
    display: block;
  }
  .sheet {
    width: 841mm;
    height: 1189mm;
    flex: none;
    padding: 14mm 16mm 12mm;
    overflow: hidden;
  }
  h1 { font-size: 46pt; }
  .authors, .course, .link { margin-top: 1.5mm; font-size: 20pt; }
  .logo { height: 42mm; }
  header { gap: 8mm; padding-bottom: 5mm; margin-bottom: 6mm; }
  h2 { margin: 4mm 0 2.5mm; padding: 2mm 4mm; font-size: 30pt; }
  p { margin-bottom: 3.2mm; font-size: 28pt; line-height: 1.28; }
  figure { margin: 1mm 0 2.5mm; padding: 2.5mm; }
  figure img { max-height: 320mm; }
  .bottom { margin-top: 2mm; }
  figcaption { margin-top: 1.5mm; font-size: 16pt; }
  .board td { height: 44mm; font-size: 20pt; }
  .key { font-size: 12pt; }
  .pair h3 { font-size: 13pt; }
  .clue { font-size: 15pt; }
  .arith { font-size: 12pt; }
  ul.links { font-size: 13pt; }
  .bottom { flex: 1 1 auto; }
  .table-wrap { flex: 1 1 auto; }
  .stats b { font-size: 52pt; }
  .stats span { font-size: 18pt; }
  table.seeds { height: 100%; font-size: 20pt; }
  table.seeds th, table.seeds td { padding: 1.2mm 2mm; }
  .note { font-size: 16pt; }
  ol.refs { font-size: 18pt; }
}
"""


def main() -> None:
    graph = load_graph()
    report = run_experiment(
        graph, seeds=range(23, 43), weight_cap=WEIGHT_CAP, themes=MOST_CONNECTED_TEN, even=False
    )
    factors = run_factor_analysis(
        graph, seeds=range(23, 43), weight_cap=WEIGHT_CAP, themes=MOST_CONNECTED_TEN, even=False
    )
    turn_board = make_board(graph, 23, themes=MOST_CONNECTED_TEN, even=False)
    searched = search_clues(graph, turn_board, SEARCH_PENALTIES, WEIGHT_CAP)
    greedy = search_clues(graph, turn_board, GREEDY_PENALTIES, WEIGHT_CAP)
    hand_graph = hand_check_graph()
    hand_board = hand_check_board()
    hand_searched = search_clues(hand_graph, hand_board, SEARCH_PENALTIES)
    hand_greedy = search_clues(hand_graph, hand_board, GREEDY_PENALTIES)
    html = render(
        graph,
        report,
        turn_board,
        searched.clue,
        greedy.clue,
        hand_board,
        hand_searched.clue,
        hand_greedy.clue,
        factors,
    )
    destination = Path(__file__).resolve().parent / "poster.html"
    destination.write_text(html, encoding="utf-8")
    print(destination)


def render(graph, report, turn_board, searched, greedy, hand_board, hand_searched, hand_greedy, factors) -> str:
    cross = _slice_cross_edge(graph)
    n_cross = sum(1 for edge in graph.edges() if graph.is_cross_theme(edge.source, edge.target))
    extra = sum(1 for word in graph.words() if not graph.node(word).in_lexicon)
    turns = len(report.turns)
    total = sum(turn.searched_seconds for turn in report.turns) * 1000
    body = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Codenames spymaster</title>
<style>
{_CSS}
</style>
</head>
<body>
<p class="screen-note">Reading view. To print the A0 poster: paper 841 mm × 1189 mm, margins none, scale 100%, background graphics on.</p>
<article class="sheet">
<header>
  <div>
    <h1>Codenames spymaster: exhaustive search for a clue on a small word graph</h1>
    {_optional("authors", AUTHORS)}
    <p class="course">{_escape(COURSE)}</p>
    {_optional("link", LINK)}
  </div>
  <img class="logo" src="university_logo.svg" alt="University of Tartu">
</header>
<div class="columns">
  <section class="col">
    <div class="block">
      <h2>Introduction</h2>
      <p>Codenames is a word game for two teams. Twenty-five cards form a 5×5 board. Only the spymasters see the key: 9 cards for the team that starts, 8 for the other team, 7 bystanders, and 1 assassin. A turn is one word that is not already on the board, plus a number. The word should cover that many of the team's own cards. Teammates then name cards. They guess at least one, they may name one more than the number, and they may stop after a correct guess. Their own card keeps the turn going. A bystander ends the turn. An enemy card ends the turn and counts for the other team. The assassin loses the game at once. The first team to reveal all of its agents wins.</p>
      <p>We play one turn in English, from the starting team's side. The board has 9 friendly agents, 8 enemy agents, 7 bystanders, and 1 assassin. The program is the spymaster. Its clue should cover friendly cards and stay off the assassin. Relatedness comes from ConceptNet, so every accepted clue follows an edge. The comparison is a greedy clue that only maximizes friendly coverage.</p>
    </div>
    <div class="block methods">
      <h2>Methods</h2>
      <p>The graph has {len(graph.words())} words in {len(graph.themes())} themes and {len(graph.edges())} edges, {n_cross} of them crossing a theme. {extra} of the words are outside the lexicon. They can be clues. Each of the twenty boards draws 25 lexicon words at random from the ten most connected themes, so a theme may be absent. A clue is a graph word that is not on the board. An edge keeps its ConceptNet weight. The score uses at most {format_number(WEIGHT_CAP)} of that weight. A heavier edge is shown as {format_number(WEIGHT_CAP)}, then the original weight.</p>
      <figure>
        <img src="../figures/graph_slice.png" alt="A slice of the word graph with one cross-theme edge">
        <figcaption>Figure 1. Same-theme edges in one theme. The cross-theme edge is {_escape(cross.source)} ({_escape(graph.theme_of(cross.source))}) — {_escape(cross.target)} ({_escape(graph.theme_of(cross.target))}).</figcaption>
      </figure>
      <p>For a clue and a count k of 1, 2, or 3, the friendly part is the sum of the k strongest edges to friendly neighbors. Fewer than k friendly neighbors makes that count illegal. The score then subtracts {format_number(ASSASSIN_FACTOR)} times the assassin edge, {format_number(ENEMY_FACTOR)} times each enemy edge, and {format_number(NEUTRAL_FACTOR)} times each neutral edge. Ties prefer the smaller count, then alphabetical order. The twenty-board table uses assassin factor {format_number(ASSASSIN_FACTOR)}. The eight-word board uses the same factors; every edge there weighs 2, so the subtractions are {format_number(ASSASSIN_FACTOR * 2)}, {format_number(ENEMY_FACTOR * 2)}, and {format_number(NEUTRAL_FACTOR * 2)}.</p>
      <p>Search and the greedy baseline scan the same candidates. Greedy sets the three penalties to zero. One turn is a single pass over the candidates and their neighbor lists, O(|C| · d).</p>
    </div>
  </section>
  <section class="col">
    <div class="block results">
    <h2>Results</h2>
    <p>On an eight-word board the scores can be checked by hand. Search returns {_winner(hand_searched)}. Greedy returns {_winner(hand_greedy)}.</p>
    {_board(hand_board)}
    {_pair(hand_searched, hand_greedy)}
    <p>Seed 23 is one of the twenty boards. Search gives {_clue_name(searched)}. Greedy gives {_clue_name(greedy)}. {_safety(searched, greedy)}</p>
    {_board(turn_board)}
    {_legend()}
    {_pair(searched, greedy, WEIGHT_CAP)}
    <div class="stats">
      <div><b>{report.greedy_hits_assassin_searched_does_not} / {turns}</b><span>greedy touches the assassin and search does not</span></div>
      <div><b>{report.searched_covers_at_least_two} / {turns}</b><span>search still covers at least two friendly words</span></div>
    </div>
    </div>
  </section>
</div>
<div class="bottom">
  {_seed_table(report)}
  <p class="note">Assassin, enemy, and neutral are no, or yes and the heaviest edge to that role. Sum is the weight of the friendly words the clue counts. Differ is yes when the searched word or count is not the greedy one. The twenty searched scans take {total:.0f} ms. The counts above use assassin factor {format_number(ASSASSIN_FACTOR)}. Each edge contributes at most {format_number(WEIGHT_CAP)}.</p>
  <h2>Non-friendly factor</h2>
  <p>One multiplier x prices every non-friendly edge. A neutral edge costs {NEUTRAL_RATIO}x, an enemy costs {ENEMY_RATIO}x, and the assassin costs {ASSASSIN_RATIO}x. The first row uses x = {format_factor(factors[0].factor)}, so those costs are {format_number(factors[0].factor * NEUTRAL_RATIO)}, {format_number(factors[0].factor * ENEMY_RATIO)}, and {format_number(factors[0].factor * ASSASSIN_RATIO)}. The twenty-board scan uses {format_number(NEUTRAL_FACTOR)}, {format_number(ENEMY_FACTOR)}, and {format_number(ASSASSIN_FACTOR)}. Each following row halves x. Greedy penalties stay zero, so its hit counts do not change.</p>
  {_factor_table(factors)}
  <h2>Discussion</h2>
  <p>On these twenty boards, with assassin factor {format_number(ASSASSIN_FACTOR)} and each edge capped at {format_number(WEIGHT_CAP)}, the greedy clue touches the assassin and the searched clue does not on {report.greedy_hits_assassin_searched_does_not} boards. The searched clue covers at least two friendly words on {report.searched_covers_at_least_two} boards. {_factor_story(factors)} The eight-word board is the one whose scores are checked by hand. At this size the exhaustive scan is the right algorithm. A neural clue giver, a guesser, and a full game over many turns stay out of scope.</p>
  <h2>References</h2>
  <ol class="refs">
    <li>Chvátil, V. <em>Codenames.</em> Czech Games Edition, 2015.</li>
    <li>Speer, R., Chin, J., and Havasi, C. ConceptNet 5.5: An Open Multilingual Graph of General Knowledge. AAAI, 2017. Assertions: ConceptNet 5.7, https://github.com/commonsense/conceptnet5/wiki/Downloads</li>
  </ol>
</div>
</article>
</body>
</html>
"""
    return body


def _slice_cross_edge(graph: WordGraph):
    cross_edges = [edge for edge in graph.edges() if graph.is_cross_theme(edge.source, edge.target)]
    if not cross_edges:
        raise RuntimeError("the graph has no cross-theme edge")

    richness = {theme: 0 for theme in graph.themes()}
    for edge in graph.edges():
        if graph.theme_of(edge.source) == graph.theme_of(edge.target):
            richness[graph.theme_of(edge.source)] += 1

    return max(
        cross_edges,
        key=lambda edge: richness[graph.theme_of(edge.source)] + richness[graph.theme_of(edge.target)],
    )


def _board(board) -> str:
    columns = 5 if len(board.words) == 25 else 4
    cells = []
    for word in board.words:
        role = board.role(word)
        background, foreground = _COLORS[role]
        cells.append(
            f'<td style="background:{background};color:{foreground}">{_escape(word)}</td>'
        )
    rows = []
    for start in range(0, len(cells), columns):
        rows.append("<tr>" + "".join(cells[start : start + columns]) + "</tr>")
    return '<table class="board">' + "".join(rows) + "</table>"


def _legend() -> str:
    parts = []
    for role in ROLES:
        background, _foreground = _COLORS[role]
        parts.append(
            f'<span><i class="swatch" style="background:{background}"></i>{role}</span>'
        )
    return '<p class="key">' + "".join(parts) + "</p>"


def _pair(
    searched: ScoredClue | None,
    greedy: ScoredClue | None,
    weight_cap: float | None = None,
) -> str:
    return (
        '<div class="pair">'
        + _clue_card("Searched", searched, weight_cap)
        + _clue_card("Greedy", greedy, weight_cap)
        + "</div>"
    )


def _clue_card(title: str, clue: ScoredClue | None, weight_cap: float | None = None) -> str:
    if clue is None:
        return f"<div><h3>{_escape(title)}</h3><p>No legal clue.</p></div>"
    return (
        f"<div><h3>{_escape(title)}</h3>"
        f'<p class="clue">{_escape(clue.word)} {clue.k}</p>'
        f'<p class="arith">{_escape(clue.arithmetic())}</p>'
        f"{_links(clue, weight_cap)}</div>"
    )


def _links(clue: ScoredClue, weight_cap: float | None = None) -> str:
    items = []
    for role in ROLES:
        links = clue.links_for(role)
        if links:
            parts = []
            for link in links:
                star = "*" if link.word in clue.counted_friendly else ""
                used = scoring_weight(link.weight, weight_cap)
                if weight_cap is not None and link.weight > weight_cap:
                    shown = f"{format_number(used)} from {format_number(link.weight)}"
                else:
                    shown = format_number(link.weight)
                parts.append(f"{_escape(link.word)} ({shown}{star})")
            body = ", ".join(parts)
        else:
            body = "—"
        items.append(f"<li><b>{role}.</b> {body}</li>")
    return '<ul class="links">' + "".join(items) + "</ul>"


def _seed_table(report) -> str:
    rows = []
    for turn in report.turns:
        rows.append(
            "<tr>"
            f'<td class="num">{turn.seed}</td>'
            f"<td>{_escape(turn.searched_clue or '—')}</td>"
            f'<td class="num">{_num(turn.searched_k)}</td>'
            f"<td>{_hit(turn.searched_assassin_weight)}</td>"
            f"<td>{_hit(turn.searched_enemy_weight)}</td>"
            f"<td>{_hit(turn.searched_neutral_weight)}</td>"
            f'<td class="num">{_sum(turn.searched_sum)}</td>'
            f"<td>{_escape(turn.greedy_clue or '—')}</td>"
            f'<td class="num">{_num(turn.greedy_k)}</td>'
            f"<td>{_hit(turn.greedy_assassin_weight)}</td>"
            f"<td>{_hit(turn.greedy_enemy_weight)}</td>"
            f"<td>{_hit(turn.greedy_neutral_weight)}</td>"
            f'<td class="num">{_sum(turn.greedy_sum)}</td>'
            f"<td>{_differ(turn)}</td>"
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="seeds"><thead><tr>'
        '<th class="num">seed</th><th>searched</th><th class="num">k</th><th>assassin</th>'
        '<th>enemy</th><th>neutral</th><th class="num">sum</th>'
        '<th>greedy</th><th class="num">k</th><th>assassin</th>'
        '<th>enemy</th><th>neutral</th><th class="num">sum</th><th>differ</th>'
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _factor_table(rows) -> str:
    body = []
    for row in rows:
        body.append(
            "<tr>"
            f'<td class="num">{format_factor(row.factor)}</td>'
            f'<td class="num">{row.greedy_assassin} / {row.boards}</td>'
            f'<td class="num">{row.optimal_assassin} / {row.boards}</td>'
            f'<td class="num">{row.greedy_enemy} / {row.boards}</td>'
            f'<td class="num">{row.optimal_enemy} / {row.boards}</td>'
            f'<td class="num">{row.greedy_neutral} / {row.boards}</td>'
            f'<td class="num">{row.optimal_neutral} / {row.boards}</td>'
            f'<td class="num">{row.mean_k_optimal:.2f} / {row.mean_k_greedy:.2f}</td>'
            f'<td class="num">{row.differs_from_greedy} / {row.boards}</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="seeds factors"><thead><tr>'
        '<th class="num">x</th>'
        '<th class="num">greedy assassin</th>'
        '<th class="num">optimal assassin</th>'
        '<th class="num">greedy enemy</th>'
        '<th class="num">optimal enemy</th>'
        '<th class="num">greedy neutral</th>'
        '<th class="num">optimal neutral</th>'
        '<th class="num">mean k, optimal / greedy</th>'
        '<th class="num">differs</th>'
        "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def _factor_story(rows) -> str:
    first, last = rows[0], rows[-1]
    return (
        f"As x falls from {format_factor(first.factor)} to {format_factor(last.factor)}, "
        f"the optimal clue differs from the greedy clue on {first.differs_from_greedy} boards, "
        f"then on {last.differs_from_greedy}. "
        f"Assassin hits move from {first.optimal_assassin} to {last.optimal_assassin}, "
        f"enemy hits from {first.optimal_enemy} to {last.optimal_enemy}, "
        f"and neutral hits from {first.optimal_neutral} to {last.optimal_neutral}. "
        f"Its mean count moves from {first.mean_k_optimal:.2f} "
        f"to {last.mean_k_optimal:.2f}, "
        f"toward the greedy mean of {last.mean_k_greedy:.2f}."
    )


def _winner(clue: ScoredClue | None) -> str:
    if clue is None:
        return "no legal clue"
    extra = _danger(clue)
    if extra:
        return f"{_escape(clue.word)} {clue.k}, score {format_number(clue.score)}, which also touches {extra}"
    return f"{_escape(clue.word)} {clue.k}, score {format_number(clue.score)}, with no enemy, neutral, or assassin neighbor"


def _danger(clue: ScoredClue) -> str:
    bits = []
    for role, label in (("enemy", "enemy"), ("neutral", "neutral"), ("assassin", "assassin")):
        words = [link.word for link in clue.links_for(role)]
        if len(words) == 1:
            bits.append(f"{words[0]} ({label})")
        elif words:
            bits.append(f"{', '.join(words)} ({label})")
    if not bits:
        return ""
    if len(bits) == 1:
        return bits[0]
    return ", ".join(bits[:-1]) + " and " + bits[-1]


def _clue_name(clue: ScoredClue | None) -> str:
    if clue is None:
        return "no legal clue"
    return f"{_escape(clue.word)} {clue.k}"


def _safety(searched: ScoredClue | None, greedy: ScoredClue | None) -> str:
    searched_hit = bool(searched and searched.touches_assassin)
    greedy_hit = bool(greedy and greedy.touches_assassin)
    if not searched_hit and not greedy_hit:
        return "Neither clue touches the assassin."
    if greedy_hit and not searched_hit:
        return "The greedy clue touches the assassin. The searched clue does not."
    if searched_hit and not greedy_hit:
        return "The searched clue touches the assassin. The greedy clue does not."
    return "Both clues touch the assassin."


def _optional(class_name: str, text: str) -> str:
    if not text.strip():
        return ""
    return f'<p class="{class_name}">{_escape(text)}</p>'


def _differ(turn) -> str:
    same = (turn.searched_clue, turn.searched_k) == (turn.greedy_clue, turn.greedy_k)
    return "no" if same else "yes"


def _hit(weight: float | None) -> str:
    if weight is None:
        return "no"
    return f"yes {format_number(weight)}"


def _sum(value: float | None) -> str:
    return "—" if value is None else format_number(value)


def _num(value: int | None) -> str:
    return "—" if value is None else str(value)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


if __name__ == "__main__":
    main()
