# Codenames clue search

Scores English Codenames clues by exhaustive neighborhood search on a ConceptNet word graph, and compares that search with a greedy baseline that ignores the assassin, enemy, and neutral penalties.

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

- `notebooks/graph_slice.ipynb` — eleven slices, each one theme and a cross-theme edge, with the weight on every edge
- `notebooks/hand_check.ipynb` — the eight-word board and its scores
- `notebooks/one_turn.ipynb` — one playable turn
- `notebooks/experiment.ipynb` — seeds 23–42 drawn at random from the ten most connected themes, with each edge capped at 5

## Rebuild the graph

Only needed when `data/lexicon.json` changes. The script downloads the ConceptNet 5.7 assertions file into `data/conceptnet/` (about 500 MB, not committed) if it is not already there, then streams it. It writes the uncut graph to `data/graph_conceptnet_full.json`, keeping every extra word with two links of weight at least 1. The play graph, `data/graph.json`, keeps an extra word only when two of its edges weigh at least 2. Search still reads only the play graph. `graph_comparison.md` records the Estonian WordNet graph, the uncut ConceptNet graph, and the play graph.

```powershell
python scripts/build_graph.py
```

## License

This work includes data from ConceptNet 5, which was compiled by the Commonsense Computing Initiative. ConceptNet 5 is freely available under the Creative Commons Attribution-ShareAlike license (CC BY SA 4.0) from https://conceptnet.io. The included data was created by contributors to Commonsense Computing projects, contributors to Wikimedia projects, Games with a Purpose, Princeton University's WordNet, DBPedia, OpenCyc, and Umbel.
