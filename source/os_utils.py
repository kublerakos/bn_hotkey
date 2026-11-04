import subprocess
import threading
from typing import List
from log import log, DEBUG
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
    """Sample a single pixel and compare it against the expected color.

    Raises ``ValueError`` when no screen capture is available or the sampled
    pixel value is invalid (integer / float instead of RGB tuple).
    """
    img = capture_screen()
    if img is None:
        log.error("No screen capture available")
        raise ValueError("No screen captured")

    pos = from_scaled(pixel_check.pixel.as_tuple())
    assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
    pixel = img.getpixel(pos)  # pyright: ignore[reportArgumentType]
    if pixel is None or isinstance(pixel, (int, float)):
        log.error(f"Pixel at {from_scaled(pixel_check.pixel.as_tuple())} returned invalid color: {pixel}")
        raise ValueError(f"Pixel {pixel} not found")

    return Color(*pixel).matches(pixel_check.color, pixel_check.tolerance)


def check_any_pixels(pixel_checks: List[PixelCheck]) -> tuple[int, int] | None:
    """Return the position of the first ``PixelCheck`` that matches."""
    image = capture_screen()
    if image is None:
        log.error("No screen capture available")
        raise ValueError("No screen captured")

    for pixel_check in pixel_checks:
        pos = from_scaled(pixel_check.pixel.as_tuple())
        assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
        pixel = image.getpixel(pos)  # pyright: ignore[reportArgumentType]
        if pixel is None or isinstance(pixel, (int, float)):
            log.error(f"Pixel at {from_scaled(pixel_check.pixel.as_tuple())} returned invalid color: {pixel}")
            raise ValueError(f"Pixel {pixel} not found")

        if Color(*pixel).matches(pixel_check.color, pixel_check.tolerance):
            return pixel_check.pixel.as_tuple()

    return None


def check_all_pixels(pixel_checks: List[PixelCheck]):
    """Return ``True`` when *all* pixel positions match their expected colors."""
    image = capture_screen()
    if image is None:
        log.error("No screen captured")
        raise ValueError("No screen captured")

    for pixel_check in pixel_checks:
        pos = from_scaled(pixel_check.pixel.as_tuple())
        assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
        pixel = image.getpixel(pos)  # pyright: ignore[reportArgumentType]
        if pixel is None or isinstance(pixel, (int, float)):
            log.error(f"Pixel at {from_scaled(pixel_check.pixel.as_tuple())} returned invalid color: {pixel}")
            raise ValueError(f"Pixel {pixel} not found")

        if not Color(*pixel).matches(pixel_check.color, pixel_check.tolerance):
            image.close()
            return False

    image.close()
    return True


def check_any_pixel_in_rect(rect_check: RectCheck):
    """Sample every pixel in ``rect_check.rect`` and return *True* if any matches."""
    image = capture_screen()
    if image is None:
        log.error("No screen captured")
        raise ValueError("No screen captured")

    pos = from_scaled(rect_check.rect.as_tuple()[:2])
    assert isinstance(pos, tuple) and len(pos) == 2, f"{pos} must be a tuple of length 2"
    x, y = pos
    w, h = rect_check.rect.w, rect_check.rect.h

    bbox = image.crop((x, y, x + w, y + h))
    for pixel in bbox.get_flattened_data():
        if pixel is None or isinstance(pixel, (int, float)):
            log.error(f"Pixel inside rect at {pos} returned invalid color: {pixel}")
            raise ValueError(f"Pixel {pixel} not found")
        if rect_check.color.matches(Color(*pixel), rect_check.tolerance):
            return True

    return False


def system_command(cmd, label=None, verbose=False):
    """Run a subprocess with optional logging of its stdout / stderr."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = proc.communicate()
    out_text = out.decode().strip() if out else ""

    if verbose or log.isEnabledFor(DEBUG):
        if err:
            err_text = err.decode().strip()
            log.debug(f"Command `{" ".join(cmd)}` rc={proc.returncode}, stdout=`{out_text}`, stderr=`{err_text}`")
        else:
            log.debug(f"Command '{" ".join(cmd)}' exited with code {proc.returncode} (output: '{out_text}')")

    return (proc.returncode, out_text)


def active_window():
    _, window = system_command(["kdotool", "getactivewindow"])
    return window


def window_exists(name):
    ret, _ = system_command(["kdotool", "search", "--name", name])
    return ret == 0


def search_window(name):
    _, window = system_command(["kdotool", "search", "--name", name])
    if not window:
        log.debug(f"No Window found for '{name}'")
        return None
    return window


def get_window_pid(window):
    _, process = system_command(["kdotool", "getwindowpid", window])
    if not process:
        log.debug(f"No Process found for window ({window})")
        return None
    return process


def get_active_window():
    retcode, output = system_command(["kdotool", "getactivewindow"])
    return output


def set_game_window():
    """Find the current Battle Nations window and cache it."""
    global _GAME_WINDOW
    retcode, output = system_command(["kdotool", "search", "^Battle Nations$"])
    _GAME_WINDOW = output
    if not _GAME_WINDOW:
        log.warning("Game window (\"Battle Nations\") not found")
    else:
        log.info(f"Game window found and cached: '{_GAME_WINDOW}'")


def get_game_window():
    global _GAME_WINDOW
    if _GAME_WINDOW is None:
        set_game_window()
    return _GAME_WINDOW


def front_window(window):
    system_command(["kdotool", "windowactivate", window])


def try_front_game():
    game_window = get_game_window()
    if not game_window:
        log.warning("Cannot front-game, no games window found")
        return False
    front_window(game_window)
    log.info(f"Focused game window: {game_window}")
    return True


def is_game_active():
    return active_window() == _GAME_WINDOW


def is_game_running():
    global _GAME_PROCESS
    set_target_process("BattleNations")
    if _GAME_PROCESS is not None:
        log.debug(f"Game process running (PID: {_GAME_PROCESS})")
    return _GAME_PROCESS is not None


def capture_screen():
    """Delegate to the screencast module to grab a single frame."""
    return screencast.get_last_frame()


def set_display_config():
    global _DISPLAY_CONFIG
    retcode, output = system_command(["kscreen-doctor", "-j"])
    if retcode != 0:
        log.warning("Failed to fetch display configuration (exit code {retcode})")
        return
    try:
        _DISPLAY_CONFIG = json.loads(output)
        log.debug(f"Display config loaded: {_DISPLAY_CONFIG}")
    except json.JSONDecodeError as exc:
        log.error(f"Failed to parse kscreen-doctor JSON output: {exc}")
        _DISPLAY_CONFIG = None


def get_display_config():
    if _DISPLAY_CONFIG is None:
        set_display_config()
    assert _DISPLAY_CONFIG is not None, "Failed to load json output"
    return _DISPLAY_CONFIG


def get_window_size():
    size = get_display_config()["outputs"][0]["size"]
    log.debug(f"Window size: {size['width']}x{size['height']}")
    return (int(size["width"]), int(size["height"]))


def get_window_scale():
    scale = get_display_config()["outputs"][0]["scale"]
    return scale


def get_refresh_rate():
    mode_id = get_display_config()["outputs"][0]["currentModeId"]
    for mode in get_display_config()["outputs"][0]["modes"]:
        if mode["id"] == mode_id:
            rate = round(mode["refreshRate"], 0)
            log.debug(f"Refresh rate: {rate} Hz (mode id {mode_id})")
            return int(rate)

    log.error(f"No output info found for current modeId '{mode_id}'")
    raise ValueError("No output info found for current modeId")


def validate_json(schemapath, jsoninstance):
    retcode, output = system_command(["check-jsonschema", "--schemafile", str(schemapath), str(jsoninstance)], verbose=True)
    return (retcode, output)


def to_clipboard(string):
    log.debug(f"Copying to clipboard: '{string[:40]}'")
    system_command(["wl-copy", string])


def get_region_from_game():
    window = active_window()
    try_front_game()
    ret, out = system_command(["slurp", "-f", r'{"x": %x, "y": %y, "w": %w, "h": %h}'])
    front_window(window)
    if ret != 0:
        log.error(f"Region picker (slurp) failed with code {ret}")
        return None
    try:
        region = dict(json.loads(out))
        log.debug(f"Region picked from game: {region}")
        return region
    except json.JSONDecodeError as exc:
        log.error(f"Region picker returned invalid JSON: {out!r}: {exc}")
        return None


def get_mouse_position():
    ret, out = system_command(["kdotool", "getmouselocation"])
    if ret != 0:
        log.error("kdotool did not return successfully!")
        assert False, "kdotool did not return successfully!"

    matches = re.match(r"x:(\d+) y:(\d+)", out)
    if matches is None:
        log.error(f"kdotool returned unknown output: {out}")
        assert False, f"kdotool returned unknown output {out}"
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


def from_scaled(data):
    """Convert logical position back to physical screen coordinates."""
    scale = get_window_scale()
    if isinstance(data, int):
        result = int(scale * data)
    elif isinstance(data, (tuple, list)):
        result = tuple(int(scale * i) for i in data)
    else:
        log.error(f"Cannot scale {data} (unknown type)!")
        raise ValueError(f"Cannot scale {data}!")
    return result


def to_scaled(data):
    """Convert physical screen coordinates back to logical positions."""
    scale = get_window_scale()
    if isinstance(data, int):
        result = int(data / scale)
    elif isinstance(data, (tuple, list)):
        result = tuple(int(i / scale) for i in data)
    else:
        log.error(f"Cannot scale {data} (unknown type)!")
        raise ValueError(f"Cannot scale {data}!")
    return result


def set_target_process(name):
    """Query ``pgrep`` to check whether the given process pattern is running."""
    global _GAME_PROCESS
    ret, out = system_command(["pgrep", "-f", "-n", name])
    if ret != 0:
        log.debug(f"Process '{name}' not found (pgrep returned {ret})")
        _GAME_PROCESS = None
    else:
        pid = int(out)
        _GAME_PROCESS = pid
        log.debug(f"Found process '{name}' with PID {pid}")


_init_done = False
if not _init_done:
    _DISPLAY_CONFIG = get_display_config()
    _init_done = True

_SCREEN_CAST_THREAD = None


def init_screencast():
    """Start the screencast capture thread (idempotent)."""
    global _SCREEN_CAST_THREAD

    if _SCREEN_CAST_THREAD is not None:
        log.warning("Trying to launch a second screencast instance while one already exists")
        return

    log.debug("Initializing screencast thread")
    is_ready = threading.Event()
    _SCREEN_CAST_THREAD = threading.Thread(
        target=screencast.init,
        args=(is_ready,),
        daemon=True
    )
    _SCREEN_CAST_THREAD.start()
    log.info("ScreenCast thread started")

    log.debug("Waiting for screencast to be ready")
    is_ready.wait(timeout=10)
    if not is_ready.is_set():
        log.error("ScreenCast thread did not signal ready within 10s — proceeding anyway")
    else:
        log.info("ScreenCast is ready")


def stop_screencast():
    """Stop the screencast capture (idempotent)."""
    global _SCREEN_CAST_THREAD

    if _SCREEN_CAST_THREAD is not None:
        log.debug("Stopping screencast thread...")
        screencast.stop()
        _SCREEN_CAST_THREAD = None
        log.debug("ScreenCast thread stopped")


if __name__ == "__main__":
    pass
