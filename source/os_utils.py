from logging import DEBUG
from os import X_OK
import subprocess
import threading
from typing import List
from log import log
import json
import re
from pathlib import Path
from common import *
import time
import screencast
import color_picker

WS_ROOT = Path(__file__).parent.parent
_DISPLAY_CONFIG = None
_GAME_PROCESS = None
_GAME_WINDOW = None

def sleep(amount):
    time.sleep(amount)

def check_pixel(pixel_check: PixelCheck):
    img = capture_screen()
    if img is None:
        log.critical("No screen captured")        
        raise ValueError("No screen captured")
    pos = from_scaled(pixel_check.pixel.as_tuple())
    assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
    pixel = img.getpixel(pos) # pyright: ignore[reportArgumentType]
    if pixel is None or isinstance(pixel, (int, float)):
        log.critical(f"Pixel {pixel} not found")
        raise ValueError(f"Pixel {pixel} not found")
    log.debug(f"Comparing {pixel} to {pixel_check.color.as_tuple()} with {pixel_check.tolerance} tolerance at {from_scaled(pixel_check.pixel.as_tuple())}")
    return Color(*pixel).matches(pixel_check.color, pixel_check.tolerance)

def check_any_pixels(pixel_checks: List[PixelCheck]) -> tuple[int, int] | None:
    """
    Returns the first instance where a pixel check returned a match
    """
    image = capture_screen()
    if image is None:
        log.critical("No screen captured")
        raise ValueError("No screen captured")
    for pixel_check in pixel_checks:
        pos = from_scaled(pixel_check.pixel.as_tuple())
        assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
        pixel = image.getpixel(pos) # pyright: ignore[reportArgumentType]
        if pixel is None or isinstance(pixel, (int, float)):
            log.critical(f"Pixel {pixel} not found")
            raise ValueError(f"Pixel {pixel} not found")
        log.debug(f"Comparing {pixel} to {pixel_check.color.as_tuple()} with {pixel_check.tolerance} tolerance at {from_scaled(pixel_check.pixel.as_tuple())}")
        if Color(*pixel).matches(pixel_check.color, pixel_check.tolerance):
            return pixel_check.pixel.as_tuple()
    return None

def check_all_pixels(pixel_checks: List[PixelCheck]):
    """
    Returns whether the pixel checks were successful
    """
    image = capture_screen()
    if image is None:
        log.critical("No screen captured")
        raise ValueError("No screen captured")
    for pixel_check in pixel_checks:
        pos = from_scaled(pixel_check.pixel.as_tuple())
        assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
        pixel = image.getpixel(pos) # pyright: ignore[reportArgumentType]
        log.debug(f"Comparing {pixel} to {pixel_check.color.as_tuple()} with {pixel_check.tolerance} tolerance at {from_scaled(pixel_check.pixel.as_tuple())}")
        if pixel is None or isinstance(pixel, (int, float)):
            log.warning(f"Pixel {pixel} not found")
            raise ValueError(f"Pixel {pixel} not found")
        if not Color(*pixel).matches(pixel_check.color, pixel_check.tolerance):
            return False
    image.close()
    return True

def check_any_pixel_in_rect(rect_check: RectCheck):
    image = capture_screen()
    if image is None:
        log.critical("No screen captured")
        raise ValueError("No screen captured")

    pos = from_scaled(rect_check.rect.as_tuple()[:2])
    assert(isinstance(pos, tuple) and len(pos) == 2)
    x = pos[0]
    y = pos[1]
    w = rect_check.rect.w
    h = rect_check.rect.h
    bbox = image.crop((x, y, x + w, y + h))
    for pixel in bbox.get_flattened_data():
        if pixel is None or isinstance(pixel, (int, float)):
            log.warning(f"Pixel {pixel} not found")
            raise ValueError(f"Pixel {pixel} not found")
        if rect_check.color.matches(Color(*pixel), rect_check.tolerance):
            log.debug(f"pixel {pos} matches color {rect_check.color} with tolerance {rect_check.tolerance}")
            return True
    return False

def system_command(cmd):
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    out, err = proc.communicate()
    out = out.decode().strip()
    log.debug(f"System command '{" ".join(cmd)}' exited with '{proc.returncode}' and with output '{out}'")
    return (proc.returncode, out)

def active_window():
    _, window = system_command(["kdotool", "getactivewindow"])
    return window

def window_exists(name):
    ret, _ = system_command(["kdotool", "search", "--name", name])
    if ret != 0:
        return False
    else:
        return True

def search_window(name):
    _, window = system_command(["kdotool", "search", "--name", name])
    if len(window) == 0:
        log.warning(f"No Window found for {name}!")
        return None
    else:
        return window

def get_window_pid(window):
    _, process = system_command(["kdotool", "getwindowpid", window])
    if len(process) == 0:
        log.warning(f"No Process found for {window}!")
        return None
    else:
        return process

def get_active_window():
    retcode, output = system_command(["kdotool", "getactivewindow"])
    return output

def set_game_window():
    global _GAME_WINDOW
    retcode, output = system_command(["kdotool", "search", "^Battle Nations$"])
    _GAME_WINDOW = output

def get_game_window():
    global _GAME_WINDOW
    if _GAME_WINDOW is None:
        set_game_window()
    return _GAME_WINDOW

def front_window(window):
    _, _ = system_command(["kdotool", "windowactivate", window])

def try_front_game():
    _, _ = system_command(["kdotool", "windowactivate", get_game_window()])

def is_game_active():
    return active_window() == _GAME_WINDOW

def is_game_running():
    global _GAME_PROCESS
    set_target_process("BattleNations")
    return _GAME_PROCESS is not None

@time_it
def capture_screen():
    return screencast.get_last_frame()

def set_display_config():
    global _DISPLAY_CONFIG
    retcode, output = system_command(["kscreen-doctor", "-j"])
    _DISPLAY_CONFIG = json.loads(output)
    if retcode != 0:
        log.warning("Failed to fetch display configuration")

def get_display_config():
    if _DISPLAY_CONFIG is None:
        set_display_config()
    assert _DISPLAY_CONFIG is not None, "Failed to load json output"
    return _DISPLAY_CONFIG

def get_window_size():
    size = get_display_config()["outputs"][0]["size"]
    return (size["width"], size["height"])

def get_window_scale():
    return get_display_config()["outputs"][0]["scale"]

def get_refresh_rate():
    modeId = get_display_config()["outputs"][0]["currentModeId"]
    for mode in get_display_config()["outputs"][0]["modes"]:
        if mode["id"] == modeId:
            return round(mode["refreshRate"], 0)
    log.critical("No output info found for current modeId")
    raise ValueError("No output info found for current modeId")

def validate_json(schemapath, jsoninstance):
    retcode, output = system_command(["check-jsonschema", "--schemafile", str(schemapath), str(jsoninstance)])
    return (retcode, output)

def to_clipboard(string):
    system_command(["wl-copy", string])

def get_region_from_game():
    window = get_active_window()
    try_front_game()
    ret, out = system_command(["slurp", "-f", r'{"x": %x, "y": %y, "w": %w, "h": %h}'])
    front_window(window)
    return dict(json.loads(out))

def get_mouse_position():
    ret, out = system_command(["kdotool", "getmouselocation"])
    if ret != 0:
        log.warning("kdotool did not return successfully!")
        assert False, "kdotool did not return successfully!"
    matches = re.match(r"x:(\d+) y:(\d+)", out)
    if matches is None:
        log.warning(f"kdotool returned unkown output: {out}")
        assert False, f"kdotool returned unkown output {out}"
    position = tuple(int(i) for i in matches.groups())
    assert len(position) == 2
    return position

def get_pixel_from_game(**kwargs):
    window = active_window()
    try_front_game()
    color = color_picker.picker.request_pixel_color()
    if color is None:
        log.error("dbus reply did not contain a valid color")
        assert False, "dbus reply did not contain a valid color"
    pos = get_mouse_position()
    front_window(window)
    return Position(*pos), Color(*color)

def from_scaled(data: int | tuple | List[int]):
    if isinstance(data, int):
        return int(1 * get_window_scale() * data)
    elif isinstance(data, (tuple, list)):
        return tuple((int(1 * get_window_scale() * i) for i in data))
    else:
        log.critical(f"Cannot scale {data}!")
        raise ValueError(f"Cannot scale {data}!")

def to_scaled(data: int | tuple | list):
    if isinstance(data, int):
        return int(1 / get_window_scale() * data)
    elif isinstance(data, (tuple, list)):
        return tuple([int(1 / get_window_scale() * i) for i in data])
    else:
        log.critical(f"Cannot scale {data}!")
        raise ValueError(f"Cannot scale {data}!")

def set_target_process(name):
    global _GAME_PROCESS
    ret, out = system_command(["pgrep", "-f", "-n", name])
    if ret != 0:
        _GAME_PROCESS = None
    else:
        _GAME_PROCESS = int(out)

_DISPLAY_CONFIG = get_display_config()

_SCREEN_CAST_THREAD = None
def init_screencast():
    global _SCREEN_CAST_THREAD

    if _SCREEN_CAST_THREAD == None:
        is_ready = threading.Event()
        _SCREEN_CAST_THREAD = threading.Thread(
            target=screencast.init,
            args=[is_ready],
            daemon=True
        )
        _SCREEN_CAST_THREAD.start()
        log.info("Screencast thread started")
        is_ready.wait()
        log.info("Screencast is ready")
    else:
        log.warning("Trying to launch two screencast instances")
    

def stop_screencast():
    global _SCREEN_CAST_THREAD

    if _SCREEN_CAST_THREAD != None:
        screencast.stop()
        _SCREEN_CAST_THREAD = None
    

if __name__ == "__main__":
    pass