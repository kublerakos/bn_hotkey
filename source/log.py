import logging
import os
from logging import DEBUG, INFO, WARNING, ERROR, CRITICAL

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

# Create a logger instance
log = logging.getLogger("my_logger")

# Set the minimum level of messages to log
log.setLevel(logging.INFO)

# Create a console handler (prints to stdout)
_console_handler = logging.StreamHandler()

# Define a formatter that includes time
formatter = logging.Formatter(
    fmt="### %(asctime)s [%(levelname)s]> [%(filename)s:%(lineno)d:%(funcName)s]> %(message)s",
    datefmt="%H:%M:%S"
)

# Attach formatter to handler
_console_handler.setFormatter(formatter)

# Attach handler to logger
log.addHandler(_console_handler)

# ── File handler ─────────────────────────────────────────────────────
_log_name = _main_name if "_main_name" in dir() else "bn_hotkey" # pyright: ignore[reportPossiblyUnboundVariable]
_log_file = os.path.join(_log_dir, f"{_log_name}.log")

_file_handler = logging.FileHandler(_log_file)
_file_handler.setFormatter(formatter)
log.addHandler(_file_handler)

def set_debug():
    log.setLevel(logging.DEBUG)

def set_info():
    log.setLevel(logging.INFO)

def set_warning():
    log.setLevel(logging.WARNING)

def set_error():
    log.setLevel(logging.ERROR)

def set_critical():
    log.setLevel(logging.CRITICAL)

def log_func(func):
    def wrap_with_log(*args, **kwargs):
        if (len(args) > 0):
            arg_values = str(args[0])
            for arg in args[1:]:
                arg_values += f", {arg}"
            for key, value in kwargs.items():
                arg_values += f", {key}={value}"
        elif (len(kwargs) > 0):
            arg_values = ""
            for key, value in kwargs.items():
                arg_values += f"{key}={value}, "
            arg_values = arg_values[:-2]
        else:
            arg_values = ""
        # log.debug(f"Called {func.__name__}({arg_values})")
        ret = func(*args, **kwargs)
        return ret
    return wrap_with_log