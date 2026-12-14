# Sõnaseos web app

Play one turn with an English ConceptNet clue, then explore how the Python engine chose it.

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

## Try the penalty sliders

1. Open [board 23](http://127.0.0.1:8000/?seed=23) or click the board number and enter 23.
2. Select the number of cards shown next to the clue and confirm your guesses.
3. Click **Explore clues**. Select **Greedy** or **Balanced** and click a word in the graph to inspect its relationship to the clue.
4. Set all three sliders to zero. Balanced changes from **chicken · 2** to **food · 3**. Select **Reset** to restore the defaults.

Sliders change the comparison after the turn. Your original clue, guesses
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
most 5 points each. With any nonzero penalty, Balanced targets must outweigh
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

Choose **Greedy**, **Balanced** (default), or **Strict margin** above the cards.
Changing strategy resets the picks on the same board. Try
[English 1042](http://127.0.0.1:8000/?seed=1042&strategy=strict).
Greedy maximises friendly strength. Balanced applies the weighted
penalties and eligibility rules. Strict margin also requires each counted
target to outweigh every non-friendly card using raw weights, even with
all sliders at zero.

After guessing, choose a strategy in the clue lab. Click any of its top five
distinct words to inspect the best count, score and graph for that word.
The original board and targets stay fixed. Scores use different objectives
across strategies.

Gameplay uses reverse search. It collects neighbours of friendly cards, then
attaches risk links from the remaining cards. The performance table compares
this with a full scan under the selected strategy. Links visited count adjacency
entries. The server checks equality of the complete legal lists and reports
median search time over five runs per method, excluding rendering and HTTP.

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
with Balanced. Compare Expanded (dairy · 3) with Standard (eye · 2).
The URL preserves the rules and board pool.
