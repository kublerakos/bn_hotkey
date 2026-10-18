from PySide6.QtCore import QPersistentModelIndex, Qt, QAbstractTableModel, QModelIndex
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QPushButton,
    QHBoxLayout,
    QTableView,
    QComboBox,
    QStyledItemDelegate,
)

import sys

import data_loader


AVAILABLE_KEYS = [
    "",
    *list("0123456789"),
    *list("abcdefghijklmnopqrstuvwxyz"),
    "tab",
    "space",
    "esc",
]


def from_binding(bind):
    return [
        "ctrl" in bind,
        "shift" in bind,
        "alt" in bind,
        bind.split("+")[-1].replace("<", "").replace(">", ""),
    ]


def to_binding(ctrl, shift, alt, key):
    if not key:
        return ""

    result = ""

    if ctrl:
        result += "<ctrl>+"
    if shift:
        result += "<shift>+"
    if alt:
        result += "<alt>+"
    if len(key) > 1:
        result += f"<{key}>"
    else:
        result += key

    return result


class KeybindTableModel(QAbstractTableModel):
    HEADERS = [
        "Name",
        "Ctrl",
        "Shift",
        "Alt",
        "Key",
    ]

    def __init__(self):
        super().__init__()
        self.reload()

    def reload(self):
        self.rows = []

        for name, mapping in data_loader.keybinds.items():
            ctrl, shift, alt, key = from_binding(mapping["bind"])
            self.rows.append([name, ctrl, shift, alt, key])

    # ---------- Required ----------

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()):
        return len(self.rows)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()):
        return 5

    def headerData(self, section, orientation, role=Qt.EditRole): # pyright: ignore[reportAttributeAccessIssue]
        if role != Qt.DisplayRole: # pyright: ignore[reportAttributeAccessIssue]
            return None

        if orientation == Qt.Horizontal: # pyright: ignore[reportAttributeAccessIssue]
            return self.HEADERS[section]

        return section + 1

    def data(self, index, role=Qt.DisplayRole): # pyright: ignore[reportAttributeAccessIssue]

        if not index.isValid():
            return None

        row = self.rows[index.row()]
        col = index.column()

        if col == 0:
            if role == Qt.DisplayRole: # pyright: ignore[reportAttributeAccessIssue]
                return row[0]

        elif col in (1, 2, 3):

            if role == Qt.CheckStateRole: # pyright: ignore[reportAttributeAccessIssue]
                return Qt.Checked if row[col] else Qt.Unchecked # pyright: ignore[reportAttributeAccessIssue]

        elif col == 4:

            if role in (Qt.DisplayRole, Qt.EditRole): # pyright: ignore[reportAttributeAccessIssue]
                return row[4]

        return None

    # ---------- Editing ----------

    def flags(self, index):

        if not index.isValid():
            return Qt.NoItemFlags# pyright: ignore[reportAttributeAccessIssue]

        col = index.column()

        if col == 0:
            return Qt.ItemIsEnabled | Qt.ItemIsSelectable # pyright: ignore[reportAttributeAccessIssue]

        if col in (1, 2, 3):
            return (
                Qt.ItemIsEnabled # pyright: ignore[reportAttributeAccessIssue]
                | Qt.ItemIsSelectable # pyright: ignore[reportAttributeAccessIssue]
                | Qt.ItemIsUserCheckable # pyright: ignore[reportAttributeAccessIssue]
            )

        if col == 4:
            return (
                Qt.ItemIsEnabled # pyright: ignore[reportAttributeAccessIssue]
                | Qt.ItemIsSelectable # pyright: ignore[reportAttributeAccessIssue]
                | Qt.ItemIsEditable # pyright: ignore[reportAttributeAccessIssue]
            )

        return Qt.ItemIsEnabled # pyright: ignore[reportAttributeAccessIssue]

    def setData(self, index, value, role=Qt.EditRole): # pyright: ignore[reportAttributeAccessIssue]

        row = self.rows[index.row()]
        col = index.column()

        if col in (1, 2, 3):

            if role == Qt.CheckStateRole: # pyright: ignore[reportAttributeAccessIssue]
                row[col] = value == Qt.Checked # pyright: ignore[reportAttributeAccessIssue]

        elif col == 4:

            if role == Qt.EditRole: # pyright: ignore[reportAttributeAccessIssue]
                row[4] = value

        else:
            return False

        self._update_binding(index.row())

        self.dataChanged.emit(index, index)

        return True

    def _update_binding(self, row):

        name, ctrl, shift, alt, key = self.rows[row]

        data_loader.keybinds[name]["bind"] = to_binding(
            ctrl,
            shift,
            alt,
            key,
        )


class KeyDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):

        combo = QComboBox(parent)
        combo.addItems(AVAILABLE_KEYS)
        return combo

    def setEditorData(self, editor, index):

        value = index.data(Qt.EditRole) # pyright: ignore[reportAttributeAccessIssue]
        editor.setCurrentText(value)

    def setModelData(self, editor, model, index):
        model.setData(
            index,
            editor.currentText(),
            Qt.EditRole, # pyright: ignore[reportAttributeAccessIssue]
        )


class Window(QWidget):

    def __init__(self):
        super().__init__()

        data_loader.load_keybinds()

        self.model = KeybindTableModel()

        self.table = QTableView()
        self.table.setModel(self.model)

        self.table.setItemDelegateForColumn(4, KeyDelegate())

        save = QPushButton("Save")
        reset = QPushButton("Reset")

        save.clicked.connect(self.save)
        reset.clicked.connect(self.reset)

        buttons = QHBoxLayout()
        buttons.addWidget(save)
        buttons.addWidget(reset)

        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(buttons)

        self.table.resizeColumnsToContents()

        self.adjustSize()
        self.setWindowTitle("Keybind Editor")

    def save(self):
        data_loader.save_keybinds()

    def reset(self):
        data_loader.load_keybinds()
        self.model.reload()
        self.model.layoutChanged.emit()


def main():

    app = QApplication(sys.argv)

    window = Window()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()