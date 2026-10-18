import logging
from logging import DEBUG, INFO, WARNING, ERROR, CRITICAL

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