import json
from log import log, log_func, set_debug, set_error
import os_utils
from common import JSONDecoder, JSONEncoder, PixelCheck, Rect, RectCheck
from typing import Dict, List

keybinds = {}
positions: Dict[str, Rect] = {}
context_checks: Dict[str, PixelCheck | RectCheck] = {}

json_files = {
    "Positions": os_utils.WS_ROOT / "data" / "positions.json",
    "PixelChecks": os_utils.WS_ROOT / "data" / "pixel_checks.json",
    "Keybinds": os_utils.WS_ROOT / "data" / "keybinds.json"
}

schemas = {
    "Positions": os_utils.WS_ROOT / "data" / "positions.schema.json",
    "PixelChecks": os_utils.WS_ROOT / "data" / "pixel_checks.schema.json",
    "Keybinds": os_utils.WS_ROOT / "data" / "keybinds.schema.json"
}

@log_func
def read_json(file):
    with open(file, "r") as fh:
        log.info(f"Opened {file} successfully")
        data = json.load(fh)
    return data

def remove_key(d: dict, key):
    if key in d:
        d.pop(key)
    return d

# "AfterW1A3": "No data yet",
# "AfterW2A3": "No data yet",
# "AfterW2A4": "No data yet",
# "AfterW2A5": "No data yet",
# "AfterW2A6": "No data yet"
@log_func
def load_positions():
    global json_files
    global positions
    positions.clear()
    data = read_json(json_files["Positions"])

    positions = {pos["name"]: JSONDecoder.decode(remove_key(pos, "name")) for pos in data}

@log_func
def load_keybinds():
    global json_files
    global keybinds
    keybinds.clear()
    data = read_json(json_files["Keybinds"])
    keybinds = {binding["name"]: remove_key(binding, "name") for binding in data}

@log_func
def load_pixel_checks():
    global json_files
    global context_checks
    context_checks.clear()
    data = read_json(json_files["PixelChecks"])
    context_checks = {check["name"]: JSONDecoder.decode(remove_key(check, "name")) for check in data}

@log_func
def load_all():
    load_positions()
    load_keybinds()
    load_pixel_checks()

@log_func
def save_positions():
    to_save = []
    for name, pos in positions.items():
        if name == "" or pos == "":
            continue
        entry = JSONEncoder.encode(pos)
        entry["name"] = name
        to_save.append(entry)
    
    to_save.sort(key=lambda key: key["name"])
    with open(json_files["Positions"], "w") as save_file:
        json.dump(to_save, save_file, indent=4, sort_keys=True)

@log_func
def save_keybinds():
    to_save = []
    for name, value in keybinds.items():
        entry = JSONEncoder.encode(value)
        entry["name"] = name
        to_save.append(entry)
    
    to_save.sort(key=lambda key: key["name"])
    with open(json_files["Keybinds"], "w") as save_file:
        json.dump(to_save, save_file, indent=4, sort_keys=True)

def save_pixel_checks():
    to_save = []
    for name, value in context_checks.items():
        entry = JSONEncoder.encode(value)
        entry["name"] = name
        to_save.append(entry)
    
    to_save.sort(key=lambda key: key["name"])
    with open(json_files["PixelChecks"], "w") as save_file:
        json.dump(to_save, save_file, indent=4, sort_keys=True)

def save_all():
    save_positions()
    save_keybinds()
    save_pixel_checks()

def validate_all():
    for jsontype in json_files.keys():
        success, output = os_utils.validate_json(schemas[jsontype], json_files[jsontype])
        if not success == 0:
            log.error(f"\n{output}")

if __name__ == "__main__":
    set_error()
    validate_all()
    load_all()
    save_all()