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

- `notebooks/graph_slice.ipynb` — one theme and a labeled cross-theme edge
- `notebooks/hand_check.ipynb` — the eight-word board and its scores
- `notebooks/one_turn.ipynb` — one playable turn
- `notebooks/experiment.ipynb` — seeds 23–42 drawn at random from the ten most connected themes, with each edge capped at 5

## Rebuild the graph

Only needed when `data/lexicon.json` changes. The script downloads the ConceptNet 5.7 assertions file into `data/conceptnet/` (about 500 MB, not committed) if it is not already there, then streams it. It writes the uncut graph to `data/graph_conceptnet_full.json`, keeping every extra word with two links of weight at least 1. The play graph, `data/graph.json`, keeps an extra word only when two of its edges weigh at least 2. Search still reads only the play graph. `graph_comparison.md` records the Estonian WordNet graph, the uncut ConceptNet graph, and the play graph.

```powershell
python scripts/build_graph.py
```

## Play Sõnaseos

Choose Eesti (Wordnet) or English (ConceptNet) above the clue. Try `/?lang=en&seed=23` for the English notebook example.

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
