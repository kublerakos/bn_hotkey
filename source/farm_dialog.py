"""Dialog-based configuration for farm instances.

Each Farm subclass may provide a ``dialog_class`` attribute (sub-class of
``FarmDialog``) that opens an independent Qt dialog pre-filled from CLI args.
This lets each farm instance get its own dedicated settings UI while the CLI
entry point stays exactly the same.

Supported frameworks: PySide6 then PyQt6 (auto-detect, no runtime dependency).
"""

from abc import ABC, abstractmethod
import sys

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
                        def _clamp_lines(_le=le):
                            def _(text):  # noqa: B023
                                return (text or "").strip()
                            return text.strip() if text else ""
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


# ── OneShotDialog (example strategy config) ──────────────────────────────

class OneShotDialog(FarmDialog):
    """Configuration dialog for the OneShot farm strategy."""

    title = "OneShot Farm — Configuration"
    min_width = 340

    def get_fields(self) -> list[dict]:
        return [
            {
                "label": "Cleaner slot",
                "field": "cleaner",
                "kind": "spin",
                "min": 1, "max": 3,
                "default": 1,
            },
            {
                "label": "Farmer slot",
                "field": "farmer",
                "kind": "spin",
                "min": 1, "max": 3,
                "default": 1,
            },
            {
                "label": "One-shot slot",
                "field": "oneshot",
                "kind": "spin",
                "min": 1, "max": 3,
                "default": 1,
            },
        ]


# ── Strategy → dialog mapping ───────────────────────────────────────────

# Each farm class should register its dialog class here.
_STRATEGY_DIALOGS: dict[str, type[FarmDialog]] = {
    "OneShot": OneShotDialog,
}


def get_dialog_for_strategy(strategy_class) -> FarmDialog | None:
    """Return a dialog instance for *strategy_class* or ``None``."""
    cls_name = strategy_class.__name__
    dlg_cls = _STRATEGY_DIALOGS.get(cls_name)
    if dlg_cls is not None:
        return dlg_cls()
    return None
