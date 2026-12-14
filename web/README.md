# Sõnaseos web app

Play one turn with an Estonian clue, then explore how the Python engine chose it.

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

1. Open [board 904](http://127.0.0.1:8000/?seed=904) or click the board number and enter 904.
2. Select the number of cards shown next to the clue and confirm your guesses.
3. Click **Explore clues**. Select **Greedy** or **Penalized** and click a word in the graph to inspect its relationship to the clue.
4. Lower **Assassin** from 10 to 0. The penalized choice changes from **giid · 1** to **pilet · 2**. Select **Reset** to restore the defaults.

Sliders change the comparison after the turn. Your original clue, guesses
and score stay fixed. Greedy always ignores penalties.

## Development

- [server.py](server.py) serves the app and calls the existing Python search engine.
- [static/game.js](static/game.js) handles gameplay and the interactive D3 graph.
- [static/style.css](static/style.css) and [static/spy.svg](static/spy.svg) define the visual style.
- [static/vendor/](static/vendor/) contains D3 and Outfit with their licenses.

With the [development dependencies](../README.md#setup) installed, run
`python -m pytest tests/test_web.py` from the repository root.
