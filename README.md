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
