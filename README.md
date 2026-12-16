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

Only needed when `data/lexicon.json` changes. The script downloads the ConceptNet 5.7 assertions file into `data/conceptnet/` (about 500 MB, not committed) if it is not already there, then streams it. It writes the uncut graph to `data/graph_conceptnet_full.json`, keeping every extra word with two links of weight at least 1. The play graph, `data/graph.json`, keeps an extra word only when two of its edges weigh at least 2. The default search uses the play graph. The web app also lets you change the minimum link count and weight. `graph_comparison.md` records the Estonian WordNet graph, the uncut ConceptNet graph, and the play graph.

```powershell
python scripts/build_graph.py
```

## Play Spymaster

Play using English ConceptNet. Try `/?seed=23` for the notebook example.

From the repository root with Python 3.11 or newer, run `python3 -m web.server`
(on Windows, `py -3 -m web.server`). Open http://127.0.0.1:8000/ in a browser.
Use `--port 8080` to change ports. The server runs locally and needs no extra
packages or internet connection.

In **Full game**, find nine friendly agents before the rival finds eight.
Confirm one card at a time. Review each turn in the clue lab after the match.
Choose **One turn** for an immediate reveal after a single set of guesses.
In the clue lab, switch between algorithms and select graph nodes to inspect
edge weights and sources. The penalty factor slider reruns the Python search without changing
the original turn. Both methods consider counts 1, 2 and 3.

Click the board number to replay a turn. On #23, compare Searched (chicken · 2) with Greedy (food · 3).

The UI bundles Outfit and D3 (selection and shape modules) locally.
Licenses are in `web/static/vendor`.

See the [web app guide](web/README.md) for setup, troubleshooting and a slider walkthrough.

## License

This work includes data from ConceptNet 5, which was compiled by the Commonsense Computing Initiative. ConceptNet 5 is freely available under the Creative Commons Attribution-ShareAlike license (CC BY SA 4.0) from https://conceptnet.io. The included data was created by contributors to Commonsense Computing projects, contributors to Wikimedia projects, Games with a Purpose, Princeton University's WordNet, DBPedia, OpenCyc, and Umbel.
