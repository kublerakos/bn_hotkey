#!/usr/bin/env python3
import sys

from log import log, set_critical, set_debug, set_error, set_info, set_warning
from Xlib.error import ConnectionClosedError
from actions import actions
import data_loader
import game_utils
import os_utils
from pynput import keyboard, mouse

mouse_controller = mouse.Controller()
nhotkeys = []
hotkeys = []


def canonical(key):
    if isinstance(key, keyboard.KeyCode) and key.char is not None:
        return keyboard.KeyCode.from_char(key.char.lower())
    elif isinstance(key, keyboard.Key) and key.value in keyboard._NORMAL_MODIFIERS:  # pyright: ignore[reportAttributeAccessIssue]
        return keyboard._NORMAL_MODIFIERS[key.value]  # pyright: ignore[reportAttributeAccessIssue]
    elif isinstance(key, keyboard.Key) and key.value.vk is not None:
        return keyboard.KeyCode.from_vk(key.value.vk)
    else:
        return key


def on_press(key):
    key = canonical(key)
    log.debug(f"Key down: {key}")
    for hotkey in nhotkeys:
        hotkey.press(key)
    for hotkey in hotkeys:
        hotkey.press(key)


def on_release(key):
    key = canonical(key)
    log.debug(f"Key up: {key}")
    for hotkey in nhotkeys:
        hotkey.release(key)
    for hotkey in hotkeys:
        hotkey.release(key)


def load():
    global reload_hotkey
    data_loader.load_all()
    parse_keybinds()
    log.debug(f"{len([i for i in hotkeys if i is not None])} hotkeys available")


def init_hotkeys():
    global reload_hotkey
    nhotkeys.extend([
        keyboard.HotKey(keyboard.HotKey.parse("<ctrl>+r"), load),
        keyboard.HotKey(keyboard.HotKey.parse("<ctrl>+m"), stop),
    ])
    load()


def stop():
    log.info("Termination requested by hotkey")
    os_utils.stop_screencast()
    exit(0)


def parse_keybinds():
    global hotkeys
    hotkeys.clear()
    for name, action in data_loader.keybinds.items():
        try:
            keybind = data_loader.keybinds[name]["bind"]
            action_name = data_loader.keybinds[name]["action"]
            hotkeys.append(
                keyboard.HotKey(keyboard.HotKey.parse(keybind), actions[action_name])
            )
            log.debug(f"Registered hotkey: {name} -> {action_name} (bind: {keybind})")
        except ValueError:
            if data_loader.keybinds[name]["bind"] != "":
                log.error(f"Failed to parse keybind for '{name}': '{data_loader.keybinds[name]['bind']}'")


def loop_until_game_end():
    while os_utils.is_game_running():
        os_utils.sleep(5)


def main():
    if len(sys.argv) == 2:
        set_debug()
        log.info(f"Logging level overridden to '{sys.argv[1]}'")
    else:
        set_debug()

    if not os_utils.is_game_running():
        log.critical("Game is not running! Please start the game before the hotkeys!")
        sys.exit(0)

    init_hotkeys()
    os_utils.init_screencast()
    game_utils.get_input_priviliges()

    try:
        with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
            os_utils.try_front_game()
            log.info("Hotkey listener started")
            listener.join()
    except ConnectionClosedError:
        pass
    finally:
        os_utils.stop_screencast()
        log.info("Hotkey shutting down.")


if __name__ == "__main__":
    main()
