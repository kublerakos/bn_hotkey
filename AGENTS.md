# BN Hotkey — Agent Notes

## Structure
- `source/` — all Python code. Top-level scripts: **`hotkey.py`** (main entry), **`farm.py`** (auto-farm loop). Editor helpers: `region_editor.py`, `pixel_check_editor.py`, `keybind_editor.py`, `test.py`.
- `data/` — JSON config + JSON schemas. `positions.json` (screen coords), `pixel_checks.json` (visual state checks, PixelCheck/RectCheck), `keybinds.json` (hotkey→action mapping). `config/` is intentionally empty.
- `.venv/` — Python virtualenv, activated via `activate`.

## Run
```
source .venv/bin/activate   # or: source activate (symlink)
python source/hotkey.py [debug|info|warning|error]
```
Log level defaults to debug; pass a level name as CLI arg. No other entry point needs arguments.

## Dependencies (Linux-Wayland only)
External tools required at runtime, not in any lockfile: **`check-jsonschema`**, **`kdotool`** (xprop/kwm compat), **`slurp`** (region picker), **`wl-copy`** (clipboard), Python packages: **`Pillow`**, **`pynput`** (keyboard/mouse control).

Game is detected by `pgrep -f BattleNations`. Window found via `kdotool search "Battle Nation"`.

## Editing data files
- All three JSON files must conform to their `.schema.json`; schema validation is available via:
  `python -m source.data_loader`
- `position` entries use `"name"` + a Rect/Position dict. When modifying, keep the `"name"` key during serialization (it's stripped internally).
- `pixel_checks` uses PixelCheck (`pixel` + `color` + `tolerance`) or RectCheck (`rect` + `color` + `tolerance`). Coordinates are in **unscaled** (base DPI) space — they get scaled at runtime by `os_utils.from_scaled() / to_scaled()` using the active display scale from `kscreen-doctor`.

## Key code flow
1. `hotkey.py:main()` → `init()` → `data_loader.load_all()` → register two meta-hotkeys (`<ctrl>+r` reload, `<ctrl>+m` stop), then starts keyboard listener + screencast thread.
2. All game actions are in `actions.py`; each is decorated with `@_requires_active_game` to skip if the Battle Nations window isn't foreground.
3. Game state detection (e.g., "is my turn?", "is battle ready?") is done by comparing screen pixels to reference colors defined in `data/pixel_checks.json`, not by memory reading.

## Architecture notes
- **No typed config / no schema enforcement at runtime.** The JSONDecoder in `common.py` matches types by key set — adding keys to a check dict will break decoding silently unless you update `is_*_check`. Always re-run validation when touching configs.
- Mouse coordinates are stored in logical (unscaled) space and scaled at the last moment before use (`os_utils.from_scaled`). Changing display scale mid-session breaks coords until restart.
- `screencast.py` runs as a daemon thread that captures frames; `game_utils.capture_screen()` delegates to it. Frame rate depends on monitor refresh rate (`os_utils.get_refresh_rate()`).

## Gotchas
- Must run as an active user session with Wayland (uses `kscreen-doctor`, `slurp`). Won't work under X11 or headless.
- The game window title must exactly match `"Battle Nation"` in `kdotool search`. If it differs, the script won't find the game.
- `hotkey.py` refuses to start if no Battle Nations process is detected (`pgrep -f BattleNations`).
