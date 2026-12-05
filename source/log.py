import logging
import os
from logging import DEBUG, INFO, WARNING, ERROR, CRITICAL


# ── Module-scoped log helper ────────────────────────────────────────
# def make_logger(name: str | None = None) -> logging.Logger:
#     """Return a module-level log.  If ``name`` is None, returns the
#     global ``log`` instance used by existing code."""
#     if name is None:
#         return log
#     return logging.getLogger(f"bn_hotkey.{name}")



# ── Derive log file from the main entry-point script name ────────────
if "__main__" in __import__("sys").modules:
    _mf = getattr(__import__("sys").modules["__main__"], "__file__", None)
    if _mf:
        _main_name = os.path.splitext(os.path.basename(_mf))[0]

# Resolve base directory (parent of `source/`)
_script_dir = os.path.dirname(os.path.abspath(__file__))
_base_dir = os.path.dirname(_script_dir)

_log_dir = os.path.join(_base_dir, "logs")
os.makedirs(_log_dir, exist_ok=True)

# Create a log instance
log = logging.getLogger("my_logger")

# Set the minimum level of messages to log
log.setLevel(logging.INFO)

# Define a formatter that includes time
formatter = logging.Formatter(
    fmt="### %(asctime)s [%(levelname)s]> [%(filename)s:%(lineno)d:%(funcName)s]> %(message)s",
    datefmt="%H:%M:%S"
)

# Prevent duplicate console handlers on reimport
if not log.handlers:
    # Create a console handler (prints to stdout)
    _console_handler = logging.StreamHandler()
    _console_handler.addFilter(lambda record: record.levelno >= logging.DEBUG)

    # Attach formatter to handler
    _console_handler.setFormatter(formatter)
    log.addHandler(_console_handler)

# ── File handler ─────────────────────────────────────────────────────
_log_name = _main_name if "_main_name" in dir() else "bn_hotkey"  # pyright: ignore[reportPossiblyUnboundVariable]
_log_file = os.path.join(_log_dir, f"{_log_name}.log")

_file_handler = logging.FileHandler(_log_file, mode="w")
_file_handler.setFormatter(formatter)
log.addHandler(_file_handler)


def set_level(level: str) -> None:
    log.setLevel(level)


def set_debug() -> None:
    log.setLevel(DEBUG)


def set_info() -> None:
    log.setLevel(INFO)


def set_warning() -> None:
    log.setLevel(WARNING)


def set_error() -> None:
    log.setLevel(ERROR)


def set_critical() -> None:
    log.setLevel(CRITICAL)


def log_func(func):
    """Log function entry args and return value at DEBUG level.

    Unlike the previous no-op implementation this version:
      - Logs all positional + keyword argument values on entry.
      - Logs the return value on exit (if not None or not a generator).
    """
    def log_function(*args, **kwargs):
        if args:
            arg_values = str(args[0])
            for arg in args[1:]:
                arg_values += f", {arg}"
            for key, value in kwargs.items():
                arg_values += f", {key}={value}"
        elif kwargs:
            arg_values = ", ".join(f"{k}={v}" for k, v in kwargs.items())
        else:
            arg_values = ""

        log.debug(f"-> {func.__name__}({arg_values})")
        ret = func(*args, **kwargs)
        # Skip logging generators; keep output concise
        if not isinstance(ret, type((x for x in ()))):
            log.debug(f"<- {func.__name__} returned: {ret}")
        return ret

    return log_function

