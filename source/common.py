import dataclasses
from datetime import timedelta
from typing import Dict, Self
from log import log
from time import time_ns

class UnkownObjectException(Exception):
    pass


class JSONDecoder():
    _type_registry = []

    @classmethod
    def register_type(cls, check_fn, build_fn):
        cls._type_registry.append((check_fn, build_fn))

    @classmethod
    def decode(cls, value):
        if isinstance(value, dict):
            for check, build in cls._type_registry:
                if check(value):
                    return build(value)

            log.debug(f"`{value}` did not match any known dataclass type, defaulting to raw dictionary")
            return {k: cls.decode(v) for k, v in value.items()}

        elif isinstance(value, list):
            return [cls.decode(v) for v in value]

        return value


class JSONEncoder():
    @classmethod
    def encode(cls, value):
        if isinstance(value, dict):
            return {k: cls.encode(v) for k, v in value.items()}

        elif isinstance(value, list):
            return [cls.encode(v) for v in value]

        type_name = value.__class__.__name__ if hasattr(value, "__class__") else type(value).__name__
        log.info(f"Type `{type_name}` of `{value!r}` was not found in registry, trying standard dataclass conversion to dict…")

        if dataclasses.is_dataclass(value):
            log.debug("dataclass conversion succeeded")
            return dataclasses.asdict(value)  # pyright: ignore[reportArgumentType]

        log.warning(f"Type `{type_name}` is not a dataclass — fallback conversion failed.")

        if isinstance(value, (int, float, str, bool)):
            return value

        msg = f"Failed to convert `{value!r}` (type {type_name}) to a dictionary!"
        log.critical(msg)
        raise RuntimeError(msg)


@dataclasses.dataclass(init=True, frozen=True, repr=False)
class Vector2():
    x: int
    y: int

    def as_tuple(self) -> tuple[int, int]:
        return (self.x, self.y)

    @staticmethod
    def is_position(d):
        return set(d.keys()) == {"pixel", "color"}

    @staticmethod
    def from_dict(d):
        return Vector2(
            d["x"],
            d["y"],
        )

    def __add__(self, pos: Vector2) -> Vector2:
        return Vector2(self.x + pos.x, self.y + pos.y)

    def __mul__(self, scalar: int) -> Vector2:
        return Vector2(self.x * scalar, self.y * scalar)

    def __repr__(self) -> str:
        return f"(x: {self.x}, y: {self.y})"


@dataclasses.dataclass(init=False, frozen=True)
class Color():
    r: int
    g: int
    b: int

    def __init__(self, r: int, g: int, b: int) -> None:
        assert 0 <= r <= 255
        assert 0 <= g <= 255
        assert 0 <= b <= 255
        object.__setattr__(self, "r", r)
        object.__setattr__(self, "g", g)
        object.__setattr__(self, "b", b)

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def __repr__(self) -> str:
        return f"RGB({self.r}, {self.g}, {self.b})"

    @staticmethod
    def _clamp_value(value: int):
        """Clamp a color component to the range [0, 255]."""
        if value < 0:
            return 0
        elif value > 255:
            return 255
        return value

    def __add__(self, other: Color) -> Color:
        """Component-wise addition of two colors (clamped to [0, 255])."""
        if not isinstance(other, Color):
            raise TypeError("Operands must be of type Color")
        new_r = self._clamp_value(self.r + other.r)
        new_g = self._clamp_value(self.g + other.g)
        new_b = self._clamp_value(self.b + other.b)
        return Color(new_r, new_g, new_b)

    def __sub__(self, other: Color) -> Color:
        """Component-wise subtraction of two colors (clamped to [0, 255])."""
        if not isinstance(other, Color):
            raise TypeError("Operands must be of type Color")
        new_r = self._clamp_value(self.r - other.r)
        new_g = self._clamp_value(self.g - other.g)
        new_b = self._clamp_value(self.b - other.b)
        return Color(new_r, new_g, new_b)

    def matches(self, other: Color, tolerance: Color):
        """Check whether *self* falls within *tolerance* of *other*.

        Returns ``False`` if any component exceeds its tolerance threshold.
        """
        if not isinstance(other, Color):
            log.debug("Matching against not `Color` is forbidden")
            return False

        self_t = self.as_tuple()
        other_t = other.as_tuple()
        tolerance_t = tolerance.as_tuple()

        for i in range(3):
            diff = abs(self_t[i] - other_t[i])
            if diff > tolerance_t[i]:
                # log.debug(f"Color mismatch at component {i}: |{self_t[i]} - {other_t[i]}| = {diff} > {tolerance_t[i]}")
                return False

        return True

    @staticmethod
    def is_color(d: Dict):
        return set(d.keys()) == {"r", "g", "b"}

    @staticmethod
    def from_dict(d: Dict):
        return Color(d["r"], d["g"], d["b"])


@dataclasses.dataclass(init=True, frozen=True)
class PixelCheck():
    pixel: Vector2
    color: Color
    tolerance: Color

    @staticmethod
    def is_pixel_check(d: Dict):
        return (set(d.keys()) == {"pixel", "color", "tolerance"} and
                set(d["color"].keys()) == {"r", "g", "b"} and
                set(d["tolerance"].keys()) == {"r", "g", "b"})

    @staticmethod
    def from_dict(d: Dict):
        return PixelCheck(
            Vector2(d["pixel"]["x"], d["pixel"]["y"]),
            Color(d["color"]["r"], d["color"]["g"], d["color"]["b"]),
            Color(d["tolerance"]["r"], d["tolerance"]["g"], d["tolerance"]["b"]),
        )


@dataclasses.dataclass(init=True, frozen=True)
class RectCheck():
    rect: Rect
    color: Color
    tolerance: Color

    @staticmethod
    def is_rect_check(d: Dict):
        return (set(d.keys()) == {"rect", "color", "tolerance"} and
                set(d["color"].keys()) == {"r", "g", "b"} and
                set(d["tolerance"].keys()) == {"r", "g", "b"})

    @staticmethod
    def from_dict(d: Dict):
        rect = Rect(
            d["rect"]["x"],
            d["rect"]["y"],
            d["rect"]["w"],
            d["rect"]["h"],
        )
        return RectCheck(
            rect,
            Color(d["color"]["r"], d["color"]["g"], d["color"]["b"]),
            Color(d["tolerance"]["r"], d["tolerance"]["g"], d["tolerance"]["b"]),
        )


@dataclasses.dataclass(init=True, repr=False, frozen=True)
class Rect():
    x: int
    y: int
    w: int
    h: int

    def translate(self, translation: Vector2) -> Rect:
        return Rect(self.x + translation.x, self.y + translation.y, self.w, self.h)

    def center(self) -> tuple[int, int]:
        """Return the center point of this rectangle.

        The x/y values are integer coordinates; w and h are stored but not
        returned here.  Log entry/exit at DEBUG level via :func:`log_func`.
        """
        cx = int(self.x + self.w / 2)
        cy = int(self.y + self.h / 2)
        return cx, cy

    def as_tuple(self):
        return (self.x, self.y, self.w, self.h)

    @staticmethod
    def is_rect(d: Dict):
        return set(d.keys()) == {"x", "y", "w", "h"}

    @staticmethod
    def from_dict(d: Dict):
        return Rect(d["x"], d["y"], d["w"], d["h"])

    def __repr__(self) -> str:
        return f"x: {self.x}, y: {self.y}, w: {self.w}, h: {self.h}"


# Register decoders
JSONDecoder.register_type(Color.is_color, Color.from_dict)
JSONDecoder.register_type(Rect.is_rect, Rect.from_dict)
JSONDecoder.register_type(PixelCheck.is_pixel_check, PixelCheck.from_dict)
JSONDecoder.register_type(RectCheck.is_rect_check, RectCheck.from_dict)
JSONDecoder.register_type(Vector2.is_position, Vector2.from_dict)


def as_time(time: float):
    return str(timedelta(seconds=time))


def time_it(func):
    """Timing decorator — logs function duration in milliseconds at DEBUG level."""
    def time_it_wrap(*args, **kwargs):
        start = time_ns()
        ret = func(*args, **kwargs)
        end = time_ns()
        elapsed_ms = (end - start) / 1_000_000  # nanoseconds → milliseconds
        log.debug(f"{func.__name__} finished in {elapsed_ms:.1f} ms")
        return ret

    return time_it_wrap


Check = PixelCheck | RectCheck