from abc import ABC, abstractmethod
import time
import sys
from typing import Iterable

from log import log
import game_utils
import os_utils
import common

# ── Qt framework selection (first available) ────────────────────────────

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
)

# ── Helpers ──────────────────────────────────────────────────────────────

def _make_qapp() -> QApplication | QCoreApplication:
    """Return a QApplication (create one if none exists yet)."""
    app = QApplication.instance()  # pyright: ignore[reportPossiblyUnboundVariable]
    if app is None:
        app = QApplication(sys.argv)
    return app


# ── Base dialog ─────────────────────────────────────────────────────────

class FarmDialog(ABC):
    """Base class for farm configuration dialogs.

    Subclasses define fields via ``get_fields()`` and the dialog handles layout,
    validation, result collection, and Qt event-loop management automatically.

    Each call to ``show_dialog()`` creates its own QDialog instance so several
    farms can run in parallel with independent UIs.
    """

    title: str = "Farm Configuration"
    ok_button_text: str = "Start"
    cancel_button_text: str = "Cancel"
    min_width: int = 340
    min_height: int = 180  # dialog minimum height (not window size)

    def __init__(self) -> None:
        pass

    @abstractmethod
    def get_fields(self) -> list[dict]:
        """Return a list of field descriptors.

        Supported keys per descriptor:
            label   (str, required) — displayed name
            field   (str, required) — key used in the returned config dict
            kind    (str, default "spin")  — input widget type
                "spin"  → QSpinBox   (int, min/max via defaults)
                "line"  → QLineEdit  (raw string)
                "check" → QCheckBox  (bool)
                "combo" → QComboBox  (choices via ``choices`` list)
            default: fallback value / hint
            min / max    — for spin only; ``None`` uses Qt's sentinel (no bound)
            choices      — for combo only; list of label/value pairs or just values

        Returns a plain dict mapping field names to their selected values.
        """
        ...

    def _get_field_type(self, desc: dict) -> str:
        return desc.get("kind", "spin")

    def _get_default_value(self, desc: dict):
        return desc["default"]

    def _get_min(self, desc: dict):
        v = desc.get("min")
        if v is not None:
            return int(v)
        return 0

    def _get_max(self, desc: dict):
        v = desc.get("max")
        if v is not None:
            return int(v)
        return 999

    def show_dialog(self) -> dict | None:
        """Display the dialog. Returns the collected config dict or ``None``."""
        class _Dialog(QDialog):  # pyright: ignore[reportPossiblyUnboundVariable]
            def __init__(self, parent_config: FarmDialog) -> None:
                super().__init__()
                self._parent = parent_config
                self._values: dict[str, object] = {}

                # Root layout
                root = QVBoxLayout(self)  # type: ignore[arg-type]
                outer = QWidget()
                form = QFormLayout(outer)  # type: ignore[arg-type]

                fields = parent_config.get_fields()
                self._widgets: list = []

                for field in fields:
                    label = field["label"]
                    key = field["field"]
                    kind = parent_config._get_field_type(field)
                    widget: QWidget | None = None

                    if kind == "spin":  # integer spinner
                        sp = QSpinBox()
                        sp.setRange(
                            parent_config._get_min(field),
                            parent_config._get_max(field),
                        )
                        def _clamped_set(spinbox, val):  # noqa: B023
                            spinbox.setValue(min(spinbox.maximum(), max(spinbox.minimum(), int(val))))
                        spinbox = sp
                        spinbox.valueChanged.connect(  # pyright: ignore[reportUnknownMemberType]
                            lambda v, sb=spinbox: _clamped_set(sb, v)
                        )
                        spinbox.setValue(int(parent_config._get_default_value(field)))
                        widget = spinbox

                    elif kind == "line":  # text input
                        le = QLineEdit()
                        widget = le
                        default = str(parent_config._get_default_value(field))
                        le.setText(default)

                    elif kind == "check":  # boolean checkbox
                        cb = QCheckBox()
                        cb.setChecked(bool(parent_config._get_default_value(field)))
                        widget = cb

                    elif kind == "combo":  # dropdown
                        cb = QComboBox()
                        choices = field.get("choices", [])
                        vals = [c[1] if isinstance(c, tuple) else c for c in choices]
                        labels = [c[0] if isinstance(c, tuple) else str(c) for c in choices]
                        for lbl, val in zip(labels, vals):
                            cb.addItem(lbl, userData=val)  # noqa: B023
                        default_val = parent_config._get_default_value(field)
                        idx = 0
                        if vals:
                            try:
                                idx = vals.index(default_val)
                            except ValueError:
                                idx = 0
                        cb.setCurrentIndex(idx)
                        widget = cb

                    if widget is not None:
                        self._widgets.append(widget)
                        form.addRow(f"{label}: ", widget)

                outer.setLayout(form)
                root.addWidget(outer, stretch=1)

                status_label = QLabel()
                _set_status(status_label, "")
                self._status = status_label
                root.addWidget(status_label)

                btn_hbox = QHBoxLayout()  # pyright: ignore[reportPossiblyUnboundVariable]
                ok_btn = QPushButton(parent_config.ok_button_text)  # pyright: ignore[reportPossiblyUnboundVariable]
                cancel_btn = QPushButton("Cancel")  # pyright: ignore[reportPossiblyUnboundVariable]
                cancel_btn.setObjectName("cancel-button")  # for styling if desired
                ok_btn.clicked.connect(self._on_ok)
                cancel_btn.clicked.connect(self.reject)
                btn_hbox.addStretch()
                btn_hbox.addWidget(ok_btn)
                btn_hbox.addWidget(cancel_btn)
                root.addLayout(btn_hbox)

                f = QFont()
                f.setBold(True)
                status_label.setFont(f)

            def _on_ok(self):  # noqa: B027
                if self._validate():
                    self._values.clear()
                    widgets = self._widgets
                    fields = self._parent.get_fields()
                    for w, desc in zip(widgets, fields):
                        kind = self._parent._get_field_type(desc)
                        key = desc["field"]
                        if kind == "spin":
                            self._values[key] = int(w.value())  # type: ignore[attr-defined,no-untyped-call]
                        elif kind == "line":
                            self._values[key] = w.text() or str(
                                self._parent._get_default_value(desc)
                            )
                        elif kind == "check":
                            self._values[key] = bool(w.isChecked())  # type: ignore[attr-defined,no-untyped-call]
                        elif kind == "combo":
                            # QComboBox.currentData() available in PySide6>=5.14 and PyQt6
                            if hasattr(w, "currentData"):
                                data = w.currentData()  # returns userData or None
                            else:
                                idx = w.currentIndex()
                                choices = desc.get("choices", [])
                                vals2 = [c[1] if isinstance(c, tuple) else c for c in choices]
                                data = vals2[idx] if choices and 0 <= idx < len(vals2) else None
                            self._values[key] = data or self._parent._get_default_value(desc)

                    self.accept()

            def _validate(self) -> bool:
                fields = self._parent.get_fields()
                widgets = self._widgets
                ok = True
                for w, desc in zip(widgets, fields):
                    field_ok = True
                    try:
                        kind = self._parent._get_field_type(desc)
                        if kind == "spin":
                            val = int(w.value())  # type: ignore[attr-defined,no-untyped-call]
                            lo, hi = self._parent._get_min(desc), self._parent._get_max(desc)
                            field_ok = bool(lo <= val <= hi)
                            msg = f"{desc['label']} must be {lo}-{hi}"

                        elif kind == "line":
                            val = w.text()  # type: ignore[attr-defined,no-untyped-call]
                            field_ok = bool(val)  # non-empty string required
                            msg = f"{desc['label']} cannot be empty"

                    except (ValueError, TypeError):
                        field_ok = False
                        msg = f"Invalid value for {desc['label']}"
                    finally:
                        if not field_ok:
                            _set_status(self._status, f"Error: {msg}", "error")  # pyright: ignore[reportPossiblyUnboundVariable]
                            ok = False
                return ok

        app = _make_qapp()
        d = _Dialog(self)
        d.setWindowTitle(self.title)
        d.setMinimumSize(
            self.min_width, self.min_height
        )
        result = d.exec()
        
        if result == QDialog.accepted:  # pyright: ignore[reportPossiblyUnboundVariable]
            return dict(d._values)
        return None

    def get_config(self) -> dict | None:
        """Compat alias - see ``show_dialog``."""
        return self.show_dialog()


def _set_status(
    label: QLabel, text: str, level: str = "info"
):
    """Apply a coloured style-sheet to a QLabel."""
    color_map = {
        "error": "#d32f2f",
        "warning": "#f57c00",
        "success": "#388e3c",
    }
    color = color_map.get(level, "#212121")
    label.setStyleSheet(f"color: {color};")
    label.setText(text)


# ─────────────────────────────────────────────
#  Farm base class — extend with new strategies
# ─────────────────────────────────────────────


class Farm(ABC):
    """Base class for auto-farm strategies.

    Extension points (override in subclasses):
        * ``init_config()``:
            populate instance attributes (unit names, ability slots, etc.)
        * ``inspect_battlefield()``:
            detect enemies / targets on the board
        * ``get_fight_sequence() -> list[str]``:
            ordered list of strategy names (returned values are passed to
            ``do_strategy()``)
        * ``do_strategy(name, **step_kwargs)``:
            execute a single fighting step

    Lifecycle hooks (all default no-op; override if needed):
        * ``before_run()``, ``after_run(counter: int)``
    """

    # ── Public API ───────────────────────────────

    def stop(self) -> None:
        log.info("Stop initiated for after the end of current turn")
        self._stop = True

    def run(self) -> int:
        self._start = time.time()
        log.setLevel("DEBUG")
        log.info(f"Farm started (strategy: {self.__class__.__name__})")
        self.before_run()

        counter = 0
        try:
            while not self._stop:
                self._loop_iteration(counter)
                counter += 1
        except KeyboardInterrupt:
            log.info("Farm stopped by user (keyboard interrupt)")
        except Exception:
            log.warning(f"Farm exited unexpectedly after {counter} iterations")
            raise
        finally:
            self.after_run(counter)
        return counter

    # ── Abstract hooks (must override) ───────────

    def __init__(self, **kwargs) -> None:
        super().__init__()
        self._stop = False
        self.init_config(**kwargs)

    @abstractmethod
    def init_config(self, **kwargs) -> None:
        """Initialize instance attributes from kwargs or defaults."""
        raise NotImplementedError

    @abstractmethod
    def inspect_battlefield(self) -> None:
        """Detect the battlefield state. Store results on ``self`` for later strategies."""
        raise NotImplementedError

    @abstractmethod
    def get_fight_sequence(self) -> Iterable[str]:
        """Return fight step names in execution order.

        Each name should have a matching ``do_turn_<name>()`` method.
        """
        raise NotImplementedError

    # ── Abstract hooks (must override if strategy needs custom logic?) ───

    def do_turn(self, name: str) -> None:
        """Dispatch a named fight step. Default routing calls ``do_turn_<name>(**step_kwargs)``."""
        # We want to fail here if it does not exist
        # It's non-existence means implementation is wrong
        method = getattr(self, f"do_turn_{name}")
        log.debug(f"Executing do_turn_{name}")
        method()

    def collect_and_restart(self) -> None:
        game_utils.skip_battle_end(restart=True)

    # ── Lifecycle hooks (default no-op) ──────────

    def before_run(self) -> None:
        log.debug("Running before_run hook")
        game_utils.get_input_priviliges()
        os_utils.try_front_game()
        os_utils.init_screencast()

    def after_run(self, counter: int) -> None:
        elapsed = time.time() - self._start
        sp = getattr(self, "sp", 0)
        log.info(
            f"Farming finished — stats:\n"
            f">>>> Battles: {counter}\n"
            f">>>> Time: {common.as_time(elapsed)}\n"
            f">>>> SP earned: {counter * sp}"
        )
        os_utils.stop_screencast()

    # ── Internal orchestration (do NOT override) ─

    def _loop_iteration(self, counter: int):
        log.debug(f"Iteration {counter + 1} starting")

        self.inspect_battlefield()
        game_utils.fight()
        game_utils.wait_for_turn()

        sequence = self.get_fight_sequence()
        log.debug(f"Fight sequence: {sequence}")

        for step_name in sequence:
            if self._stop:
                return
            self.do_turn(step_name)
            os_utils.sleep(0.5)
            result = game_utils.wait_for_turn_or_end_screen()

            if result == "END":
                log.debug("Battle end screen detected, fight is over")
                break

        log.debug("Collecting rewards")
        self.collect_and_restart()
        game_utils.wait_for_fight()


    # ── Dialog-based factory (hooked by strategy dialog) ──────────────

    @classmethod
    def from_dialog(cls):
        """Create an instance by showing the strategy's dedicated config dialog.

        The caller should use this instead of ``__init__`` when CLI arguments
        were *not* supplied explicitly (no ``-c``, ``-f``, ``-o`` on the command
        line).  The dialog is displayed, and values returned there are passed to
        ``init_config(**values)``.

        Returns ``None`` when no Qt framework is available or no dialog is
        registered for this strategy class.
        """

        dlg = get_dialog_for_strategy(cls)
        if dlg is None:
            log.warning(
                f"No dialog registered for strategy '{cls.__name__}'. "
                f"Register it in farm_dialog._STRATEGY_DIALOGS."
            )
            return None
        return cls(**dlg.get_config())  # type: ignore[operator]


# ── Strategy → dialog mapping ───────────────────────────────────────────

# Each farm class should register its dialog class here.
_STRATEGY_DIALOGS: dict[str, type[FarmDialog]] = {
    
}


def get_dialog_for_strategy(strategy_class) -> FarmDialog | None:
    """Return a dialog instance for *strategy_class* or ``None``."""
    cls_name = strategy_class.__name__
    dlg_cls = _STRATEGY_DIALOGS.get(cls_name)
    if dlg_cls is not None:
        return dlg_cls()
    return None
