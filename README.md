# BN Hotkey

Automated hotkey utility for [Battle Nations](https://www.madronagames.com/games/battle-nations/) on Linux (Wayland). Provides keyboard shortcuts for in-game actions such as abilities, retreat, pass turn, and fight automation — detected via screen pixel comparison.

## Requirements

### System Packages
- [`check-jsonschema`](https://github.com/python-jsonschema/check-jsonschema) — config validation
- [`kdotool`](https://sr.ht/~cadwn/kscreen-doctor/) — display scale queries
- [`slurp`](https://github.com/emersion/slurp) — region picker for editors
- [`wl-copy`](https://github.com/nicknisi/wl-clipboard) — clipboard access
- `kdotool` (compat) — window search (`kdotool search "Battle Nations"`)

The game window title must exactly match **`"Battle Nations"`** in the `kdotool search` output.

### Python Packages
| Package | Purpose |
|----------|---------|
| Pillow   | Image processing for pixel checks |
| pynput   | Keyboard / mouse hooks for hotkey functionality  |

Install manually (`pip install Pillow pynput`) — no lockfile is tracked.

## Installation

```bash
# Create virtualenv
python -m venv .venv
source activate  # or: source .venv/bin/activate

# Install dependencies
pip install Pillow pynput
```

## Usage

### Hotkey Mode (primary)

```bash
source activate
python source/hotkey.py [debug|info|warning|error]
```

Log level defaults to `debug` via CLI argument. You can also pass it as a short flag: `-l INFO`.

Logs are written to `./logs/hotkey.log`.

**Meta-hotkeys** (always available, not configurable):

| Hotkey | Action |
|----------|--------|
| `<Ctrl>+<R>` | Reload configuration files live |
| `<Ctrl>+<M>` | Stop the hotkey listener and exit |

### Farm Loop

```bash
source activate
python source/farm.py
```

Auto-farms in a loop while the game is running.

## Configuration

All config lives in the `data/` directory. Every file validates against a corresponding `.schema.json`.

| File | Purpose | Schema |
|------|---------|--------|
| `positions.json` | Named screen coordinates (rects) for actions | `positions.schema.json` |
| `pixel_checks.json` | Pixel / area color checks for game-state detection | `pixel_checks.schema.json` |
| `keybinds.json` | Mapping of named keybinds → action names | `keybinds.schema.json` |

Validate manually:

```bash
python -m source.data_loader
```

### Coordinate systems.from_scaled()` using the active display scale reported by `kscreen-doctor`. Changing your display scale mid-session breaks coordinates — restart the script after any scale change.

## Keybinds Format

Defined in `data/keybinds.json`:

```json
{
  "action_name": {
    "bind": "<ctrl>+a",
    "action": "target_with_ability_1"
  }
}
```

## Architecture

```
hotkey.py          — Entry point: loads config, registers hotkeys, starts keyboard listener + screencast daemon
farm.py            — Auto-farm loop wrapper
actions.py         — Game-action functions (ability selection, fight, retreat, etc.)
game_utils.py      — Helpers for pixel checks, clicking, finding windows
os_utils.py        — OS-level helpers: Wayland calls, screen scale, screencast init/teardown
screencast.py      — Daemon thread capturing screens frames for game-state detection
data_loader.py     — JSON config loading + schema validation
common.py          — Shared utilities (JSON decoder matching types by key set)
log.py             |  Logging wrapper
```

Config validation at decode-time is done via **key-set matching** in `common.py` — adding extra keys to a check dict silently bypasses type checking. Always run `python -m source.data_loader` after touching configs.

## Pixel Checks

Game state (e.g., "is my turn?", "is battle ready?") is detected by comparing live screen pixels to reference colors defined in `data/pixel_checks.json`. Two types are supported:

- **PixelCheck** — single pixel color comparison
  ```json
  {
    "type": "pixel",
    "pixel": {"x": 500, "y": 300},
    "color": [255, 128, 64],
    "tolerance": [10, 10, 10]
  }
  ```
- **RectCheck** — area average color comparison
  ```json
  {
    "type": "rect",
    "rect": {"x": 100, "y": 200, "w": 50, "h": 30},
    "color": [255, 128, 64],
    "tolerance": [15, 15, 15]
  }
  ```

All coordinates are in **unscaled (base DPI) space**.

## Editors

Helper scripts for editing the config files graphically using Qt framework:

| Script | Purpose |
|----------------------------|---------|
| `source/region_editor.py` | Pick screen regions / coordinates |
| `source/pixel_check_editor.py` | Create and validate pixel checks |
| `source/keybind_editor.py` | Edit keybind mappings |
| `source/color_picker.py` | Sample colors from the screen |
| `source/test.py` | Quick test helpers |

Each requires an active display and uses `slurp` for region selection.

## Limitations

- **Highly specific to my system**: This works correctly with mostly similar setups. I have taken many easy ways with already built-in solutions.
- **Game must be running** before the script starts (`pgrep -f BattleNations` check).
- The window title must match `"Battle Nations"` exactly; otherwise the game won't be found.
- Display scale changes mid-session break stored coordinates until you restart the script.

## License

Licensed under the [MIT License](https://opensource.org/license/mit). See [LICENSE](LICENSE) for details.
