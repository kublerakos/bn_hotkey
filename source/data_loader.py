import json
from log import log, set_debug, set_error
import os_utils
from common import JSONDecoder, JSONEncoder, PixelCheck, Rect, RectCheck
from typing import Dict, List

keybinds: Dict[str, dict] = {}
positions: Dict[str, Rect] = {}
context_checks: Dict[str, PixelCheck | RectCheck] = {}

json_files = {
    "Positions": os_utils.WS_ROOT / "data" / "positions.json",
    "PixelChecks": os_utils.WS_ROOT / "data" / "pixel_checks.json",
    "Keybinds": os_utils.WS_ROOT / "data" / "keybinds.json",
}

schemas = {
    "Positions": os_utils.WS_ROOT / "data" / "positions.schema.json",
    "PixelChecks": os_utils.WS_ROOT / "data" / "pixel_checks.schema.json",
    "Keybinds": os_utils.WS_ROOT / "data" / "keybinds.schema.json",
}


def read_json(file):
    """Read and parse a JSON file, logging on success or failure."""
    try:
        with open(file, "r") as fh:
            data = json.load(fh)
        log.debug(f"Loaded {file}")
        return data
    except FileNotFoundError:
        log.error(f"JSON file not found: {file}")
        raise
    except json.JSONDecodeError as exc:
        log.error(f"Failed to parse JSON from {file}: {exc}")
        raise


def remove_key(d: dict, key):
    if key in d:
        d.pop(key)
    return d


def load_positions():
    """Load positions from the JSON file into :attr:`positions`."""
    global positions
    log.info("Loading positions...")
    positions.clear()
    data = read_json(json_files["Positions"])
    positions = {pos["name"]: JSONDecoder.decode(remove_key(pos, "name")) for pos in data}
    log.info(f"Loaded {len(positions)} position(s)")


def load_keybinds():
    """Load keybind mappings from the JSON file into :attr:`keybinds`."""
    global keybinds
    log.info("Loading keybinds...")
    keybinds.clear()
    data = read_json(json_files["Keybinds"])
    keybinds = {binding["name"]: remove_key(binding, "name") for binding in data}
    log.info(f"Loaded {len(keybinds)} keybind(s)")


def load_pixel_checks():
    """Load pixel / region checks from the JSON file into :attr:`context_checks`."""
    global context_checks
    log.info("Loading pixel checks...")
    context_checks.clear()
    data = read_json(json_files["PixelChecks"])
    context_checks = {check["name"]: JSONDecoder.decode(remove_key(check, "name")) for check in data}
    log.info(f"Loaded {len(context_checks)} pixel/region check(s)")


def load_all():
    """Load every JSON resource."""
    log.debug("Loading all configuration...")
    load_positions()
    load_keybinds()
    load_pixel_checks()
    log.debug(f"All config loaded - positions: {len(positions)}, keybinds: {len(keybinds)}, checks: {len(context_checks)}")


def save_positions():
    """Persist :attr:`positions` back to the JSON file."""
    log.info("Saving positions...")
    to_save = []
    for name, pos in positions.items():
        if name == "" or pos == "":
            continue
        entry = JSONEncoder.encode(pos)
        entry["name"] = name
        to_save.append(entry)

    to_save.sort(key=lambda e: e["name"])
    try:
        with open(json_files["Positions"], "w") as save_file:
            json.dump(to_save, save_file, indent=4, sort_keys=True)
        log.info(f"Saved {len(to_save)} position(s) to {json_files['Positions']}")
    except (OSError, IOError) as exc:
        log.error(f"Failed to write positions file ({json_files['Positions']}): {exc}")
        raise


def save_keybinds():
    """Persist :attr:`keybinds` back to the JSON file."""
    log.info("Saving keybinds...")
    to_save = []
    for name, value in keybinds.items():
        entry = JSONEncoder.encode(value)
        entry["name"] = name
        to_save.append(entry)

    to_save.sort(key=lambda e: e["name"])
    try:
        with open(json_files["Keybinds"], "w") as save_file:
            json.dump(to_save, save_file, indent=4, sort_keys=True)
        log.info(f"Saved {len(to_save)} keybind(s) to {json_files['Keybinds']}")
    except (OSError, IOError) as exc:
        log.error(f"Failed to write keybinds file ({json_files['Keybinds']}): {exc}")
        raise


def save_pixel_checks():
    """Persist :attr:`context_checks` back to the JSON file."""
    log.info("Saving pixel checks…")
    to_save = []
    for name, value in context_checks.items():
        entry = JSONEncoder.encode(value)
        entry["name"] = name
        to_save.append(entry)

    to_save.sort(key=lambda e: e["name"])
    try:
        with open(json_files["PixelChecks"], "w") as save_file:
            json.dump(to_save, save_file, indent=4, sort_keys=True)
        log.info(f"Saved {len(to_save)} check(s) to {json_files['PixelChecks']}")
    except (OSError, IOError) as exc:
        log.error(f"Failed to write pixel_checks file ({json_files['PixelChecks']}): {exc}")
        raise


def save_all():
    """Save every mutable config section."""
    log.debug("Saving all configuration...")
    save_positions()
    save_keybinds()
    save_pixel_checks()
    log.debug("All configuration saved successfully")


def validate_all():
    """Validate every JSON file against its schema; print errors on failure."""
    for jsontype in json_files.keys():
        success, output = os_utils.validate_json(schemas[jsontype], json_files[jsontype])
        if not success == 0:
            log.error(f"\nValidation failed for {jsontype}:\n{output}")


if __name__ == "__main__":
    set_error()
    validate_all()
    load_all()
    save_all()
