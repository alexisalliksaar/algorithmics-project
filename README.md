# Codenames clue search

Scores Estonian Codenames clues by exhaustive neighborhood search on a small Wordnet-derived word graph, and compares that search with a greedy baseline that ignores the assassin, enemy, and neutral penalties.

Search, boards, and notebooks read `data/graph.json`. Python 3.11 or newer is required.

## Setup

From the project folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[demo,dev]"
```

`demo` installs Jupyter, Matplotlib, and NetworkX. `dev` installs pytest. The clue search itself uses only the standard library.

## Run

```powershell
python -m pytest
jupyter lab notebooks
```

Notebooks:

- `notebooks/graph_slice.ipynb` — one theme and a labeled cross-theme edge
- `notebooks/hand_check.ipynb` — the eight-word board and its scores
- `notebooks/one_turn.ipynb` — one playable turn
- `notebooks/experiment.ipynb` — seeds 0–19

## Rebuild the graph

Only needed when `data/lexicon.json` or `data/hand_links.json` changes. This downloads Estonian Wordnet through EstNLTK. The play graph keeps the lexicon words. `hand_links.json` adds the theme hubs and the extra links.

```powershell
python -m pip install -e ".[wordnet]"
python scripts/build_graph.py
```

## Play Sõnaseos

From the repository root with Python 3.11 or newer, run `python3 -m web.server`
(on Windows, `py -3 -m web.server`). Open http://127.0.0.1:8000/ in a browser.
Use `--port 8080` to change ports. The server runs locally and needs no extra
packages or internet connection.

Select as many words as the clue indicates, then confirm. All friendly picks
count, even if they differ from the starred targets. The round ends at reveal.
In the clue lab, switch between algorithms and select graph nodes to inspect
edge weights and sources. Sliders rerun the Python search without changing
the original turn. Both methods consider counts 1, 2 and 3.

Click the board number or open `/?seed=904` to replay a board. Try lowering
the assassin penalty to zero on #904 or the neutral penalty to zero on #0.

The UI bundles Outfit and D3 (selection and shape modules) locally.
Licenses are in `web/static/vendor`.

See the [web app guide](web/README.md) for setup, troubleshooting and a slider walkthrough.
