# Spymaster web app

Play a solo match with English ConceptNet clues or study a single turn.

## Run locally

Use Python 3.11 or newer. Start in the **repository root**, one level above
this directory. The app uses the checked-in graph and bundled assets, so
you can run it offline without installing packages or building JavaScript.

On macOS or Linux, run

```sh
python3 -m web.server
```

On Windows, run

```powershell
py -3 -m web.server
```

Open [the game](http://127.0.0.1:8000/) in a browser. Keep the terminal
open while playing. Press Ctrl+C to stop the server.

If port 8000 is busy, append `--port 8080` to the command and open
[port 8080](http://127.0.0.1:8080/). If Python cannot find `web.server`,
check that your current directory contains both `web/` and `codenames/`.

## Play a full game

Race to find nine friendly agents before the rival finds eight. Confirm one
card at a time. Each friendly card earns a point. After the clue count you
may take one bonus guess. End your turn early to avoid a risky guess.

Neutral and enemy cards end the turn. An enemy card scores for the rival too.
After each turn the rival automatically reveals one remaining enemy card in
seeded random order. The assassin ends the match immediately.

The engine skips revealed cards and previously used clues. If no eligible
clue remains, you can pass or make one guess based on earlier clues. The match locks the strategy after the first move.
Refreshing the tab restores the moves. Sharing the URL shares the starting
board and settings. After the match, **Review game** lets you inspect each
turn with the cards that were still hidden at its start.

## Try the penalty factor

1. Open [board 23](http://127.0.0.1:8000/?seed=23&mode=single) or choose **One turn**, click the board number and enter 23.
2. Select the number of cards shown next to the clue and confirm your guesses.
3. Click **Explore clues**. Select **Greedy** or **Searched** and click a word in the graph to inspect its relationship to the clue.
4. Compare **chicken · 2** from Searched with **food · 3** from Greedy. Move the factor slider to reduce all three penalties together. Select **Reset** to restore the defaults.

The slider changes the comparison after the turn. Your original clue, guesses
and score stay fixed. Greedy always ignores penalties.

## Development

- [server.py](server.py) serves the app and calls the existing Python search engine.
- [static/game.js](static/game.js) handles gameplay and the interactive D3 graph.
- [static/style.css](static/style.css) and [static/spy.svg](static/spy.svg) define the visual style.
- [static/vendor/](static/vendor/) contains D3 and Outfit with their licenses.

With the [development dependencies](../README.md#setup) installed, run
`python -m pytest tests/test_web.py` from the repository root.

## ConceptNet boards

By default, the game draws 25 cards from ten themes. Links contribute at
most 5 points each. With any nonzero penalty, Searched targets must outweigh
every enemy link and reach three times the assassin link using raw weights.
Old game URLs ignore the language parameter and open ConceptNet boards.

## Historical comparison of the archived datasets

[Estonian Wordnet](https://cl.ut.ee/ressursid/teksaurus/index-en.html)
connects sets of synonyms through lexical and semantic relations.
[ConceptNet](https://github.com/commonsense/conceptnet5/wiki/Relations)
also records everyday associations such as typical locations and uses.

Each checked-in vocabulary contains 140 board words, giving 9,730 unordered
pairs. Count a pair once if any third word links to both words, ignoring
roles, other board cards, link weights and sampling restrictions.

| Available clue words and links | Pairs with a shared clue |
| --- | ---: |
| Estonian without manual links | 81 |
| Estonian including manual links | 697 |
| English using only the 140 lexicon words as clues | 3,709 |
| English including 584 extra clue words | 6,539 |

These counts describe the project's graph extracts. They do not measure
human guessing accuracy or isolate language from graph construction.
To reproduce them, run this Python code from the repository root.

```python
from itertools import combinations
from codenames.graph import load_graph, estonian_graph_path

for language, graph in [("et", load_graph(estonian_graph_path())), ("en", load_graph())]:
    cards = {w for w in graph.words() if graph.node(w).in_lexicon}
    for expanded in (False, True):
        pairs = set()
        for clue in graph.words() if expanded else cards:
            linked = sorted(n.word for n in graph.neighbors(clue)
                            if n.word in cards and (expanded or n.relation != "hand"))
            pairs.update(combinations(linked, 2))
        print(language, expanded, len(pairs))
```

## Strategies and search performance

Choose **Greedy** or **Searched** (default). Both scan every available
off-board word and use only direct links. Greedy maximises capped friendly
strength. Searched applies the eligibility rules and subtracts penalties.
The game calls the same `search_clues` function as
[the experiment notebook](../notebooks/experiment.ipynb). Equal scores
favour smaller counts, then alphabetical order, following the Python code.

To reproduce the poster experiment, use **One turn**, boards 23 through 42,
the 100-word pool and Standard vocabulary. These match the settings in
[Alexis’s notebook](https://github.com/alexisalliksaar/algorithmics-project/blob/c27dfe5/notebooks/experiment.ipynb).
Full games apply the same search to remaining cards and exclude used clues.

Review the five best distinct clues per model. The lab offers the poster’s
five factors (1, 0.5, 0.25, 0.125 and 0.0625). Each scales the assassin,
enemy and neutral penalties in a 10 to 2 to 1 ratio. The table reports
median full-scan time over five runs per model, excluding rendering and HTTP.

## Choose the English vocabulary

Click **Vocabulary** above the board. The board pool offers 70, 100 (default)
or 140 words across 7, 10 or 14 themes. You always play with 25 cards.
Changing only the clue rules keeps the same cards and roles.

An extra clue qualifies if at least **links** distinct base words connect to
it with weight at least **floor** each. The preview counts all 140 base words
plus qualifying extras. Ties enter together. Weak links on admitted words
remain available to scoring, including links to dangerous cards.

| Preset | Minimum links | Minimum weight | Graph words |
| --- | ---: | ---: | ---: |
| Expanded | 2 | 1 | 4,749 |
| Standard (default) | 2 | 2 | 724 |
| Selective | 2 | 3 | 313 |

Choose 2–5 links and a weight of 1–11. The local extract already requires
two links of weight at least 1. A weight of 11 leaves only the base words.
Old size URLs map to the nearest attainable two-link count.

Try [English 1056](http://127.0.0.1:8000/?seed=1056&floor=1&links=2&pool=100)
with Searched. Compare Expanded (dairy · 3) with Standard (eye · 2).
The URL preserves the rules and board pool.
