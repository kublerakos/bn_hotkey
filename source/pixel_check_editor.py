import sys
from typing import List, Any, Tuple, override
from functools import partial

from PySide6.QtCore import QPersistentModelIndex, Qt, QAbstractTableModel, QModelIndex, Signal
from PySide6.QtGui import QAction, QColor, QBrush
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QGridLayout,
    QMainWindow,
    QSlider,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QTableView,
    QHeaderView,
)

import common
import data_loader
from os_utils import get_pixel_coord, get_region_coord
from log import log, set_debug

# --- Model ---

class PixelCheckModel(QAbstractTableModel):
    def __init__(self, checks=None):
        super().__init__()
        # Data stored as a list of [name, check_object]
        # Using a list of lists instead of tuples because it's mutable
        self.checks = checks if checks is not None else []
        self.headers = ["Name", "Pixel", "Region", "Tolerance", "Min diff", "   Color   ", "Max diff"]

    @override
    def rowCount(self, parent: QModelIndex | QPersistentModelIndex=QModelIndex()):
        return len(self.checks)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex=QModelIndex()):
        return len(self.headers)

    def headerData(self, section, orientation, role=Qt.EditRole): # pyright: ignore[reportAttributeAccessIssue]
        if role == Qt.DisplayRole and orientation == Qt.Horizontal: # pyright: ignore[reportAttributeAccessIssue]
            return self.headers[section]
        return None

    def data(self, index, role=Qt.DisplayRole): # pyright: ignore[reportAttributeAccessIssue]
        if not index.isValid():
            return None

        row = index.row()
        col = index.column()
        name, check = self.checks[row]

        if role == Qt.DisplayRole or role == Qt.EditRole: # pyright: ignore[reportAttributeAccessIssue]
            if col == 0: return name
            if col == 1: return str(check.pixel) if isinstance(check, common.PixelCheck) else ""
            if col == 2: return str(check.rect) if isinstance(check, common.RectCheck) else ""
            if col >= 3: return "" # Handled by widgets/colors


        if role == Qt.BackgroundRole: # pyright: ignore[reportAttributeAccessIssue]
            if col == 4: # Min
                return QBrush(QColor(*(check.color - check.tolerance).as_tuple()))
            if col == 5: # Color
                return QBrush(QColor(*check.color.as_tuple()))
            if col == 6: # Max
                return QBrush(QColor(*(check.color + check.tolerance).as_tuple()))

        return None

    def setData(self, index, value, role=Qt.EditRole): # pyright: ignore[reportAttributeAccessIssue]
        if not index.isValid():
            return False
        if not role == Qt.EditRole: # pyright: ignore[reportAttributeAccessIssue]
            return False
            
        row = index.row()
        col = index.column()
        name, check = self.checks[row]

        if col == 0:
            self.checks[row] = [value, check]
            self.dataChanged.emit(index, index, [Qt.DisplayRole, Qt.EditRole]) # pyright: ignore[reportAttributeAccessIssue]
            return True
        elif col == 5:
            return True

        return False

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags # pyright: ignore[reportAttributeAccessIssue]
        # Make Name editable, others read-only (handled by custom buttons/delegates)
        if index.column() == 0:
            return Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable # pyright: ignore[reportAttributeAccessIssue]
        return Qt.ItemIsEnabled # pyright: ignore[reportAttributeAccessIssue]

    def add_check(self, name, check):
        self.beginInsertRows(QModelIndex(), self.rowCount(), self.rowCount())
        self.checks.append([name, check])
        self.endInsertRows()

    def remove_rows(self, row, count, parent=QModelIndex()):
        self.beginRemoveRows(parent, row, row + count - 1)
        del self.checks[row : row + count]
        self.endRemoveRows()
        return count

    def update_check_data(self, row, new_check):
        self.checks[row][1] = new_check
        # Notify view to refresh the whole row (especially for colors)
        self.dataChanged.emit(self.index(row, 0), self.index(row, 6))

# --- Custom Widget for Tolerance ---

class ToleranceEditor(QWidget):
    valueChanged = Signal(int, int, int) # (row, rgb_index, value)

    def __init__(self, row, tolerance_color, parent=None):
        super().__init__(parent)
        layout = QGridLayout(self)
        layout.setContentsMargins(5, 0, 5, 0)
        
        labels = ["Red", "Green", "Blue"]
        vals = tolerance_color.as_tuple()

        for i in range(3):
            layout.addWidget(QLabel(labels[i]), i, 0)
            slider = QSlider(Qt.Horizontal) # pyright: ignore[reportAttributeAccessIssue]
            slider.setRange(0, 255)
            slider.setValue(vals[i])
            slider.valueChanged.connect(lambda v, r=row, idx=i: self.valueChanged.emit(r, idx, v))
            layout.addWidget(slider, i, 1)
            
            val_label = QLabel(str(vals[i]))
            layout.addWidget(val_label, i, 2)
            # Update label when slider moves
            slider.valueChanged.connect(lambda v, l=val_label: l.setText(str(v)))

# --- Main Window ---

class PixelCheckWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pixel Check Editor")
        self.resize(700, 700)

        # Data Logic
        self.model = PixelCheckModel()

        self.build_ui()
        self.reset_pixel_checks()

    def build_ui(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("File")
        
        action = QAction("New", self)
        action.triggered.connect(self.new)
        file_menu.addAction(action)
        action = QAction("Save", self)
        action.triggered.connect(self.save)
        file_menu.addAction(action)
        action = QAction("Reset", self)
        action.triggered.connect(self.reset_pixel_checks)
        file_menu.addAction(action)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # View Setup
        self.view = QTableView()
        self.view.setModel(self.model)
        
        # Selection behavior
        self.view.setSelectionBehavior(QTableView.SelectRows) # pyright: ignore[reportAttributeAccessIssue]
        self.view.setSelectionMode(QTableView.ExtendedSelection) # pyright: ignore[reportAttributeAccessIssue]
        self.view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents) # pyright: ignore[reportAttributeAccessIssue]
        
        # Important: we need to handle the buttons and sliders after the model is set
        self.view.selectionModel().selectionChanged.connect(self.update_delete_button_state)
        
        # Double clicking a Pixel or Region cell triggers the picker
        self.view.doubleClicked.connect(self.handle_cell_double_click)

        layout.addWidget(self.view)

        row_actions = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.clicked.connect(self.add_region)
        
        self.delete_button = QPushButton("Delete")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.delete_selected)

        row_actions.addWidget(self.add_button)
        row_actions.addWidget(self.delete_button)
        layout.addLayout(row_actions)

        # Initial sync of complex widgets
        self.refresh_cell_widgets()

    def refresh_cell_widgets(self):
        """Sets up buttons and sliders for every row. 
        In a massive table, you'd do this via a Delegate, but for config tables, this is fine."""
        if self.view is None:
            return
        
        for row in range(self.model.rowCount()):
            name, check = self.model.checks[row]
            
            # 1. Pixel Button
            pixel_btn = QPushButton(str(check.pixel) if isinstance(check, common.PixelCheck) else "N/A")
            pixel_btn.clicked.connect(partial(self.edit_pixel, row))
            self.view.setIndexWidget(self.model.index(row, 1), pixel_btn)

            # 2. Region Button
            region_btn = QPushButton(str(check.rect) if isinstance(check, common.RectCheck) else "N/A")
            region_btn.clicked.connect(partial(self.edit_region, row))
            self.view.setIndexWidget(self.model.index(row, 2), region_btn)

            # 3. Tolerance Sliders
            tol_widget = ToleranceEditor(row, check.tolerance)
            tol_widget.valueChanged.connect(self.update_check_tolerances)
            self.view.setIndexWidget(self.model.index(row, 3), tol_widget)

        self.view.setRowHeight(0, 75) # You can loop to set all heights if needed
        for r in range(self.model.rowCount()):
            self.view.setRowHeight(r, 75)

    def handle_cell_double_click(self, index):
        if index.column() == 1:
            self.edit_pixel(index.row())
        elif index.column() == 2:
            self.edit_region(index.row())
        elif index.column() == 5:
            self.edit_color(index.row())

    def add_region(self):
        new_check = common.PixelCheck(common.Position(0,0), common.Color(0,0,0), common.Color(0,0,0))
        self.model.add_check("", new_check)
        self.refresh_cell_widgets()

    def edit_pixel(self, row: int):
        raw_pos, raw_color = get_pixel_coord(color=True)
        pos = common.Position.from_dict(raw_pos)
        color = common.Color(*raw_color)
        
        name, check = self.model.checks[row]
        tolerance = check.tolerance if check else common.Color(5,5,5)
        
        self.model.update_check_data(row, common.PixelCheck(pos, color, tolerance))
        self.refresh_cell_widgets()

    def edit_region(self, row: int):
        raw_rect = get_region_coord()
        rect = common.Rect.from_dict(raw_rect)
        
        name, check = self.model.checks[row]
        color = check.color if check else common.Color(255, 0, 255)
        tolerance = check.tolerance if check else common.Color(5,5,5)
        
        self.model.update_check_data(row, common.RectCheck(rect, color, tolerance))
        self.refresh_cell_widgets()

    def edit_color(self, row: int):
        dialog = QColorDialog()
        dialog.colorSelected.connect(lambda color, row=row: self.update_check_color(row, color))
        dialog.exec()
        
        self.refresh_cell_widgets()

    def update_check_tolerances(self, row: int, rgb: int, value: int):
        name, check = self.model.checks[row]
        
        # Create new tolerance tuple
        current_tol = list(check.tolerance.as_tuple())
        current_tol[rgb] = value 
        new_tolerance = common.Color(*current_tol)

        if isinstance(check, common.PixelCheck):
            new_check = common.PixelCheck(check.pixel, check.color, new_tolerance)
        else:
            new_check = common.RectCheck(check.rect, check.color, new_tolerance)
        
        self.model.update_check_data(row, new_check)

    def update_check_color(self, row: int, color: QColor):
        new_color = color.getRgb()
        assert isinstance(new_color, tuple) and len(new_color) == 4
        new_color = common.Color(*new_color[:3])
        
        name, check = self.model.checks[row]
        if isinstance(check, common.PixelCheck):
            new_check = common.PixelCheck(check.pixel, new_color, check.tolerance)
        else:
            new_check = common.RectCheck(check.rect, new_color, check.tolerance)
    
        self.model.update_check_data(row, new_check)

    def reset_pixel_checks(self):
        # Convert dict to list of [name, check]
        data = [[name, check] for name, check in data_loader.context_checks.items()]
        self.model.checks = data
        self.model.layoutChanged.emit() 
        self.refresh_cell_widgets()

    def update_delete_button_state(self):
        self.delete_button.setEnabled(len(self.view.selectionModel().selectedRows()) >= 1)

    def delete_selected(self):
        indices = self.view.selectionModel().selectedRows()
        # Sort in reverse to avoid index shifting during deletion
        for index in sorted(indices, key=lambda x: x.row(), reverse=True):
            self.model.remove_rows(index.row(), 1)
        self.refresh_cell_widgets()
    
    def new(self):
        self.model.beginResetModel()
        self.model.checks.clear()
        self.model.endResetModel()
        self.refresh_cell_widgets()

    def save(self):
        data_loader.context_checks.clear()
        for name, check in self.model.checks:
            data_loader.context_checks[name] = check
        data_loader.save_pixel_checks()

if __name__ == "__main__":
    set_debug()
    data_loader.load_pixel_checks()
    app = QApplication(sys.argv)
    window = PixelCheckWindow()
    window.show()
    sys.exit(app.exec())