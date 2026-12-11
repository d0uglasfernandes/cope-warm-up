# cope-warm-up

**English** · [Português (BR)](README.pt-BR.md) · [Español](README.es.md)

**Live** counter-strafe and spray overlay for offline training in CS2 (aim_botz, prefire, local server).

- Classifies the 1st shot of each burst: **Stopped / Good counter-strafe / Too soon / Moving / Overshot**. On good counter-strafes, it shows the time lost in ms.
- Evaluates every A↔D swap (PERFECT / EARLY / LATE).
- Measures spray compensation on rifles (AK, M4A4, M4A1-S, Galil, FAMAS).
- F10 starts and ends a session. At the end the result shows up in the overlay itself, and the session is saved in `sessoes\`.

Windows only. Offline only.

## Requirements

- Windows 10/11
- Python **3.11** ([python.org](https://www.python.org/downloads/)). During installation, check "Add python.exe to PATH".
- CS2 installed

## Installation (once)

In `cmd.exe`, inside the project folder:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Set up CS2

In Steam: CS2 → Properties → Launch Options:

```
-insecure
```

- `-insecure` is **required**. The tool reads the game's memory and refuses to run without this option.
  **With `-insecure` you can't join VAC-secured servers.** Remove the option before playing online.
- Display mode: **"Fullscreen Windowed"** or windowed. In exclusive fullscreen the overlay doesn't show up.

## Usage

1. Open CS2 and load an offline map (for example, aim_botz or a local server).
2. In `cmd.exe`, in the project folder:
   ```
   .venv\Scripts\python overlay.py
   ```

Shortcuts:

| Key | Action |
|---|---|
| F10 | start the session → end it and show the result → back to live |
| Alt + mouse wheel (over the overlay) | make the overlay bigger/smaller |
| Drag | move the overlay |
| Ctrl+C (in the console) | quit, saving the open session |

Shot colors on the graph: green = good, gray = stopped, yellow = too soon, red = moving, purple = overshot.

## Language

English by default; Portuguese (BR) and Spanish are also available. Choose with `--lang en|pt|es`
(e.g. `.venv\Scripts\python overlay.py --lang pt`, also works for `treino.py`). The choice is saved in
`cope_warm_up_config.json` and used on the next runs, so you don't need to repeat it. Session CSVs don't change
(columns and categories stay the same, so the history stays comparable).

## Results

They go in the `sessoes\` folder (CSV with `;` and decimal comma, opens directly in a Portuguese/Spanish-locale Excel):

- `sessoes.csv`: one row per session
- `tiros_*.csv` (shots) and `trocas_*.csv` (A↔D swaps): raw data for each session

Close `sessoes.csv` in Excel before ending a session. With the file open, saving fails.

## After a CS2 patch

If the tool stops reading data (zeroed values or errors), the memory offsets changed. Update them with:

```
.venv\Scripts\python update_offsets.py
```

It downloads the offsets from the public [cs2-dumper](https://github.com/a2x/cs2-dumper) project into `offsets.json`.

## Other scripts

- `treino.py`: the same training, console only (no overlay)
- `plota_desvio.py`: graph of the spray deviation per bullet
- Tests: `.venv\Scripts\python -m unittest`
